package main

import (
	"archive/zip"
	"bytes"
	"context"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"hash/crc32"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"unicode"
	"unicode/utf8"
)

const (
	maxArchiveBytes = 24 << 20
	maxEntries      = 12
	maxManifestSize = 65536
	maxCols         = 160
	maxRows         = 120
	maxCells        = 9600
	maxFPS          = 60
	maxFrames       = 1800
	maxFramesBytes  = 64 << 20
	maxAudioBytes   = 16 << 20
)

type marker struct {
	Frame, Line, EndLine int
	File                 string
}
type manifest struct {
	Version, Cols, Rows, FPS, Frames int
	Title, Background, Audio         string
	Sources                          []string
	Markers                          []marker
}
type piece struct {
	raster           bool
	name, path       string
	w, h, fps, count int
	bg               [3]byte
	sources          []string
	markers          []marker
}
type loaded struct {
	stream *rasterReader
	piece
	raw, pcm []byte
	lines    [][]string
}

var pieces []piece

func readPackage(path string) (loaded, error) {
	ctx := context.Background()
	w, err := inspectPackage(ctx, path, true)
	if err == nil && w.stream != nil {
		err = w.verify(ctx)
		w.stream.close()
		w.stream = nil
	}
	return w, err
}

// A probe reads metadata only. With full=true the caller owns any
// returned stream. Playback stages frame zero and verifies the rest on demand.
func inspectPackage(ctx context.Context, path string, full bool) (loaded, error) {
	if isRaster(path) {
		return readRaster(ctx, path, full)
	}
	var out loaded
	bad := fmt.Errorf("invalid or oversized package")
	st, err := os.Lstat(path)
	if err != nil || !st.Mode().IsRegular() || st.Size() > maxArchiveBytes {
		return out, bad
	}
	file, err := os.Open(path)
	if err != nil {
		return out, err
	}
	defer file.Close()
	opened, err := file.Stat()
	if err != nil || !opened.Mode().IsRegular() || !os.SameFile(st, opened) || opened.Size() != st.Size() {
		return out, bad
	}
	z, err := openArchive(ctx, file, opened.Size())
	if err != nil {
		return out, err
	}
	if len(z.File) > maxEntries {
		return out, bad
	}
	files := map[string]*zip.File{}
	for _, f := range z.File {
		if !fs.ValidPath(f.Name) || strings.ContainsAny(f.Name, "\\:") || files[f.Name] != nil || !f.Mode().IsRegular() {
			return out, bad
		}
		files[f.Name] = f
	}
	valid := func(name string, limit int) bool {
		f := files[name]
		return f != nil && f.Flags&1 == 0 && (f.Method == zip.Store || f.Method == zip.Deflate) && f.UncompressedSize64 <= uint64(limit) && f.CompressedSize64 <= uint64(st.Size())
	}
	read := func(name string, limit int) ([]byte, error) {
		f := files[name]
		if !valid(name, limit) || ctx.Err() != nil {
			return nil, bad
		}
		r, e := f.Open()
		if e != nil {
			return nil, e
		}
		defer r.Close()
		b := make([]byte, int(f.UncompressedSize64))
		// ReadFull alone can hide a checksum error returned with the last byte.
		if _, e = io.ReadFull(r, b); e != nil {
			return nil, e
		}
		var extra [1]byte
		if n, end := r.Read(extra[:]); n != 0 || end != io.EOF || crc32.ChecksumIEEE(b) != f.CRC32 {
			return nil, bad
		}
		return b, nil
	}
	b, err := read("manifest.json", maxManifestSize)
	var m manifest
	if err != nil || json.Unmarshal(b, &m) != nil || m.Version != 1 || len(m.Title) > 80 || strings.TrimSpace(m.Title) == "" || strings.IndexFunc(m.Title, unicode.IsControl) >= 0 || m.Cols < 1 || m.Cols > maxCols || m.Rows < 1 || m.Rows > maxRows || m.Cols*m.Rows > maxCells || m.FPS < 1 || m.FPS > maxFPS || m.Frames < 1 || m.Frames > maxFrames || len(m.Sources) > 8 || len(m.Markers) > 1024 {
		return out, bad
	}
	bg, e := hex.DecodeString(strings.TrimPrefix(m.Background, "#"))
	if e != nil || len(bg) != 3 {
		return out, bad
	}
	out.piece = piece{false, m.Title, path, m.Cols, m.Rows, m.FPS, m.Frames, [3]byte(bg), m.Sources, m.Markers}
	size := m.Cols * m.Rows * m.Frames * 5
	if size > maxFramesBytes {
		return out, bad
	}
	if !valid("frames.bin", size) || files["frames.bin"].UncompressedSize64 != uint64(size) {
		return out, bad
	}
	var expectedSamples, length int
	if m.Audio != "" {
		if m.Audio != "audio.pcm" && m.Audio != "audio.ogg" {
			return out, fmt.Errorf("unsupported audio member %q", m.Audio)
		}
		samples := 48000 * m.Frames
		if samples%m.FPS != 0 {
			return out, fmt.Errorf("audio length cannot match loop at %d fps", m.FPS)
		}
		expectedSamples = samples / m.FPS
		length = expectedSamples * 4
		if length > maxAudioBytes {
			return out, fmt.Errorf("decoded audio exceeds %d MiB limit", maxAudioBytes>>20)
		}
		if !valid(m.Audio, maxAudioBytes) || (m.Audio == "audio.pcm" && files[m.Audio].UncompressedSize64 != uint64(length)) {
			return out, bad
		}
	}
	counts := map[string]int{}
	for _, name := range m.Sources {
		if !valid(name, 256<<10) || !strings.HasPrefix(name, "source/") || counts[name] != 0 || len(name) > 160 || strings.IndexFunc(name, unicode.IsControl) >= 0 {
			return out, bad
		}
		counts[name] = -1
	}
	if !full {
		out.sources = nil
		out.markers = nil
		return out, nil
	}
	out.raw, err = read("frames.bin", size)
	if err != nil || len(out.raw) != size {
		return out, bad
	}
	for i := 0; i < size; i += 5 {
		if i%(5*65536) == 0 && ctx.Err() != nil {
			return out, ctx.Err()
		}
		v := rune(binary.LittleEndian.Uint16(out.raw[i:]))
		if unicode.IsControl(v) || !utf8.ValidRune(v) {
			return out, bad
		}
	}
	if m.Audio != "" {
		if m.Audio == "audio.pcm" {
			out.pcm, err = read(m.Audio, length)
			if err != nil || len(out.pcm) != length {
				return out, fmt.Errorf("audio.pcm length mismatch")
			}
		} else {
			oggData, oggErr := read(m.Audio, maxAudioBytes)
			if oggErr != nil {
				return out, fmt.Errorf("audio.ogg missing or oversized")
			}
			out.pcm, err = decodeOggContext(ctx, oggData, expectedSamples)
			if err != nil {
				return out, err
			}
		}
	}
	for _, s := range m.Sources {
		b, e := read(s, 256<<10)
		if e != nil || !utf8.Valid(b) || bytes.ContainsRune(b, 0) {
			return out, bad
		}
		lines := strings.Split(strings.ReplaceAll(string(b), "\r\n", "\n"), "\n")
		if len(lines) > 12000 {
			return out, bad
		}
		out.lines = append(out.lines, lines)
		counts[s] = len(lines)
	}
	for i, mk := range m.Markers {
		if mk.Frame < 0 || mk.Frame >= m.Frames || mk.Line < 1 || mk.Line > counts[mk.File] || (mk.EndLine != 0 && (mk.EndLine < mk.Line || mk.EndLine > counts[mk.File])) || (i > 0 && mk.Frame <= m.Markers[i-1].Frame) {
			return out, bad
		}
	}
	return out, nil
}

// Reserve the first 128 seats for legacy names. New files fill spare
// seats, then both kinds share filename ordering and orientation groups.
func scanLibrary(ctx context.Context, dir string, full bool, more func() bool) (items []piece, skipped int, err error) {
	d, err := os.Open(dir)
	if err != nil {
		return nil, 0, err
	}
	defer d.Close()
	st, err := d.Stat()
	if err != nil || !st.IsDir() {
		return nil, 0, fmt.Errorf("%s is not a directory", dir)
	}
	names := make([]string, 0, 129)
	seen := 0
	for {
		if ctx.Err() != nil {
			return nil, 0, ctx.Err()
		}
		batch, e := d.ReadDir(128)
		for _, f := range batch {
			name := f.Name()
			if !strings.EqualFold(filepath.Ext(name), ".rwl") && !isRaster(name) {
				continue
			}
			at := sort.Search(len(names), func(i int) bool {
				if isRaster(names[i]) != isRaster(name) {
					return isRaster(names[i])
				}
				return names[i] >= name
			})
			names = append(names, "")
			copy(names[at+1:], names[at:])
			names[at] = name
			if len(names) > 128 {
				names = names[:128]
				skipped++
			}
		}
		if e == io.EOF {
			break
		}
		if e != nil {
			return nil, 0, e
		}
		seen += len(batch)
		if seen >= 4096 && more != nil {
			if !more() {
				return nil, 0, context.Canceled
			}
			seen = 0
		}
	}
	sort.Strings(names)
	for _, name := range names {
		if ctx.Err() != nil {
			return nil, 0, ctx.Err()
		}
		p, e := inspectPackage(ctx, filepath.Join(dir, name), full)
		if p.stream != nil {
			e = p.verify(ctx)
			p.stream.close()
		}
		if e != nil {
			skipped++
			continue
		}
		items = append(items, p.piece)
	}
	return
}
