package main

import (
	"bytes"
	"compress/zlib"
	"context"
	"encoding/binary"
	"errors"
	"hash/crc32"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"strings"
	"unicode"
	"unicode/utf8"

	e "github.com/hajimehoshi/ebiten/v2"
)

// Experimental flat, independently seekable RGB frames. No paths in the
// package are ever opened. See RASTER.md for the byte layout.
const (
	rasterMagic = "RWL2RGB\n"
	rasterLimit = 512 << 20
	maxPixels   = 1920 * 1080
	maxTotalRGB = 2 << 30
)

var badRaster = errors.New("invalid or unsupported RGB package")

func isRaster(path string) bool { return strings.EqualFold(filepath.Ext(path), ".rwl2") }

type frameBlock struct{ Offset, Length, CRC, Method uint32 }
type rasterReader struct {
	pending      chan error
	file         *os.File
	size         int64
	index        []frameBlock
	encoded, rgb []byte
}

func (r *rasterReader) close() {
	if r != nil && r.file != nil {
		r.join()
		r.file.Close()
		r.file = nil
	}
}

// One encoded and one decoded buffer, reused for arbitrary seeks. Don't
// touch the presentation buffer until all integrity checks have passed.
func (r *rasterReader) decode(n int) error {
	if n < 0 || n >= len(r.index) || r.file == nil {
		return badRaster
	}
	st, err := r.file.Stat()
	if err != nil || st.Size() != r.size {
		return badRaster
	}
	block := r.index[n]
	data := r.rgb
	if block.Method == 1 {
		data = r.encoded[:block.Length]
	}
	if _, err := r.file.ReadAt(data, int64(block.Offset)); err != nil {
		return err
	}
	if block.Method == 1 {
		// Preset dictionaries are not part of this format.
		if len(data) < 2 || data[1]&0x20 != 0 {
			return badRaster
		}
		src := bytes.NewReader(data)
		zr, err := zlib.NewReader(src)
		if err != nil {
			return err
		}
		defer zr.Close()
		if _, err = io.ReadFull(zr, r.rgb); err != nil {
			return err
		}
		var extra [1]byte
		if count, end := zr.Read(extra[:]); count != 0 || end != io.EOF || src.Len() != 0 {
			return badRaster
		}
	}
	if crc32.ChecksumIEEE(r.rgb) != block.CRC {
		return badRaster
	}
	return nil
}

func (r *rasterReader) rgba(dst []byte) {
	for i, j := 0, 0; i < len(r.rgb); i, j = i+3, j+4 {
		dst[j], dst[j+1], dst[j+2], dst[j+3] = r.rgb[i], r.rgb[i+1], r.rgb[i+2], 255
	}
}

func readRaster(ctx context.Context, path string, full bool) (loaded, error) {
	var out loaded
	if ctx.Err() != nil {
		return out, ctx.Err()
	}
	if strings.HasPrefix(strings.ReplaceAll(path, "\\", "/"), "//") || strings.Contains(strings.TrimPrefix(path, filepath.VolumeName(path)), ":") {
		return out, badRaster
	}
	st, e := os.Lstat(path)
	if e != nil || !st.Mode().IsRegular() || st.Size() < 48 || st.Size() > rasterLimit {
		return out, badRaster
	}
	f, e := os.Open(path)
	if e != nil {
		return out, e
	}
	keep := false
	defer func() {
		if !keep {
			f.Close()
		}
	}()
	opened, e := f.Stat()
	if e != nil || !opened.Mode().IsRegular() || !os.SameFile(opened, st) || opened.Size() != st.Size() {
		return out, badRaster
	}
	var h [48]byte
	if _, e = io.ReadFull(f, h[:]); e != nil || string(h[:8]) != rasterMagic || h[27] != 0 {
		return out, badRaster
	}
	le := binary.LittleEndian
	field := func(i int) int { return int(le.Uint16(h[i:])) }
	w, height, fps, count := field(8), field(10), field(12), field(14)
	titleLen, ns, nm, audio := field(16), field(18), field(20), field(22)
	textSize, soundSize := le.Uint32(h[28:]), le.Uint32(h[32:])
	if w < 1 || w > 1920 || height < 1 || height > 1920 || w*height > maxPixels || fps < 1 || fps > 30 || count < 1 || count > maxFrames || int64(w*height*3)*int64(count) > maxTotalRGB ||
		titleLen < 1 || titleLen > 80 || ns > 8 || nm > 1024 || audio > 2 || textSize > 8*256<<10 || soundSize > maxAudioBytes {
		return out, badRaster
	}
	samples := 48000 * count / fps
	if audio == 0 && soundSize != 0 || audio == 1 && int(soundSize) != samples*4 {
		return out, badRaster
	}
	if audio != 0 && (soundSize == 0 || 48000*count%fps != 0 || samples*4 > maxAudioBytes) {
		return out, badRaster
	}
	// The bounds above cap all variable metadata before any payload allocation.
	sum := crc32.NewIEEE()
	sum.Write(h[:44])
	meta := io.TeeReader(f, sum)
	readText := func(n int) (string, error) {
		b := make([]byte, n)
		if _, err := io.ReadFull(meta, b); err != nil || !utf8.Valid(b) {
			return "", badRaster
		}
		return string(b), nil
	}
	title, e := readText(titleLen)
	if e != nil || strings.TrimSpace(title) == "" || strings.IndexFunc(title, unicode.IsControl) >= 0 {
		return out, badRaster
	}
	out.piece = piece{name: title, path: path, w: w, h: height, fps: fps, count: count, bg: [3]byte{h[24], h[25], h[26]}, raster: true}
	var sizes []int
	total := 0
	seen := map[string]bool{}
	for range ns {
		var entry [6]byte
		if _, e = io.ReadFull(meta, entry[:]); e != nil {
			return out, badRaster
		}
		length, size := le.Uint16(entry[:]), le.Uint32(entry[2:])
		if length > 160 || size > 256<<10 {
			return out, badRaster
		}
		name, err := readText(int(length))
		if err != nil || seen[name] || !strings.HasPrefix(name, "source/") || !fs.ValidPath(name) || strings.ContainsAny(name, "\\:") || strings.IndexFunc(name, unicode.IsControl) >= 0 {
			return out, badRaster
		}
		seen[name] = true
		out.sources = append(out.sources, name)
		sizes = append(sizes, int(size))
		total += int(size)
	}
	if total != int(textSize) {
		return out, badRaster
	}
	previous := -1
	for range nm {
		var cue [4]uint16
		if binary.Read(meta, le, &cue) != nil {
			return out, badRaster
		}
		frame, file, line, end := int(cue[0]), int(cue[1]), int(cue[2]), int(cue[3])
		if frame <= previous || frame >= count || file >= ns || line < 1 || line > 12000 || end > 12000 || end != 0 && end < line {
			return out, badRaster
		}
		previous = frame
		out.markers = append(out.markers, marker{frame, line, end, out.sources[file]})
	}
	if ctx.Err() != nil {
		return out, ctx.Err()
	}
	index := make([]frameBlock, count)
	if binary.Read(meta, le, index) != nil || sum.Sum32() != le.Uint32(h[44:]) {
		return out, badRaster
	}
	pos, err := f.Seek(0, io.SeekCurrent)
	if err != nil {
		return out, err
	}
	pos += int64(textSize) + int64(soundSize)
	stride := w * height * 3
	largest := 0
	for _, b := range index {
		if int64(b.Offset) != pos || b.Method > 1 || b.Length == 0 || b.Method == 0 && b.Length != uint32(stride) || b.Method == 1 && b.Length >= uint32(stride) {
			return out, badRaster
		}
		pos += int64(b.Length)
		if pos > st.Size() {
			return out, badRaster
		}
		if b.Method == 1 {
			largest = max(largest, int(b.Length))
		}
	}
	if pos != st.Size() || ctx.Err() != nil {
		return out, badRaster
	}
	if !full {
		out.sources = nil
		out.markers = nil
		return out, nil
	}
	text := make([]byte, textSize)
	if _, err = io.ReadFull(f, text); err != nil || crc32.ChecksumIEEE(text) != le.Uint32(h[36:]) {
		return out, badRaster
	}
	lines := map[string]int{}
	for i, n := range sizes {
		b := text[:n]
		text = text[n:]
		if !utf8.Valid(b) || bytes.IndexByte(b, 0) >= 0 || bytes.Count(b, []byte{'\n'}) >= 12000 {
			return out, badRaster
		}
		listing := strings.Split(strings.ReplaceAll(string(b), "\r\n", "\n"), "\n")
		out.lines = append(out.lines, listing)
		lines[out.sources[i]] = len(listing)
	}
	for _, mk := range out.markers {
		if max(mk.Line, mk.EndLine) > lines[mk.File] {
			return out, badRaster
		}
	}
	sound := make([]byte, soundSize)
	if _, err = io.ReadFull(f, sound); err != nil || crc32.ChecksumIEEE(sound) != le.Uint32(h[40:]) || ctx.Err() != nil {
		return out, badRaster
	}
	if audio == 2 {
		sound, err = decodeOggContext(ctx, sound, samples)
		if err != nil {
			return out, err
		}
	}
	out.pcm = sound
	r := &rasterReader{file: f, size: st.Size(), index: index, encoded: make([]byte, largest), rgb: make([]byte, stride)}
	if err = r.decode(0); err != nil {
		return out, err
	}
	out.stream = r
	keep = true
	return out, nil
}

// Full verification is separate from staging a playable first frame.
func (w loaded) verify(ctx context.Context) error {
	if w.stream == nil {
		return nil
	}
	for n := 1; n < w.count; n++ {
		if err := ctx.Err(); err != nil {
			return err
		}
		if err := w.stream.decode(n); err != nil {
			return err
		}
	}
	return nil
}

// Decode at most one adjacent frame ahead. The game thread joins it
// before a random seek, reuse of the scratch buffer, or file closure.
func (r *rasterReader) join() error {
	if r.pending == nil {
		return nil
	}
	err := <-r.pending
	r.pending = nil
	return err
}

func (g *player) prefetch() {
	r := g.stream
	if len(r.index) < 2 {
		return
	}
	n := (g.last + 1) % len(r.index)
	done := make(chan error, 1)
	r.pending = done
	go func() { done <- r.decode(n) }()
}

func (g *player) showRaster(n int) bool {
	if n == g.last {
		return true
	}
	r := g.stream
	err := r.join()
	if err == nil && n != (g.last+1)%len(r.index) {
		err = r.decode(n)
	}
	if err != nil {
		g.stopTrack()
		r.close()
		g.stream = nil
		g.damaged = true
		g.paused = true
		g.scrubbing = false
		g.resumeAfterScrub = false
		if g.capture {
			e.SetFullscreen(false)
			e.SetCursorMode(e.CursorModeVisible)
		}
		g.capture = false
		g.full = false
		g.help = false
		if g.failed == nil {
			g.failed = make(map[int]bool)
		}
		g.failed[g.id] = true
		g.cardWidth = 0
		g.showError("Frame data damaged or unavailable. Select the title to retry.")
		return false
	}
	r.rgba(g.pixels)
	g.upload = true
	g.last = n
	g.prefetch()
	return true
}
