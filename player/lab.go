package main

import (
	"bytes"
	"context"
	"encoding/binary"
	"fmt"
	"hash/crc32"
	"io"
	"os"
	"path/filepath"
	"strings"

	"github.com/Rari-One/rariware-lab/player/internal/labsource"
)

const (
	sourceLimit = 256 << 10
	soundHeader = 32
	soundMagic  = "LABSOUND"
	soundPCM    = 1
	soundVorbis = 2
)

func isText(path string) bool { return strings.HasSuffix(strings.ToLower(path), ".lab.txt") }
func isLab(path string) bool  { return isText(path) || strings.EqualFold(filepath.Ext(path), ".labp") }

// Read exactly one declared section. Neither the parser nor the painter opens files.
func section(ctx context.Context, f *os.File, n int) ([]byte, error) {
	b := make([]byte, n)
	for i := 0; i < n; i += 32768 {
		if ctx.Err() != nil {
			return nil, ctx.Err()
		}
		if _, err := io.ReadFull(f, b[i:min(n, i+32768)]); err != nil {
			return nil, err
		}
	}
	return b, nil
}
func exactEnd(f *os.File) error {
	var extra [1]byte
	if n, err := f.Read(extra[:]); n != 0 || err != io.EOF {
		return fmt.Errorf("unexpected data after final section")
	}
	return nil
}

func labPiece(path string, h labsource.Header) piece {
	return piece{name: h.Title, path: path, w: h.Width, h: h.Height, fps: h.FPS, count: h.Frames, bg: h.Paper, lab: true}
}

// A sound envelope is header, original source and exactly one recording.
func inspectLab(ctx context.Context, path string, f *os.File, size int64, packed, full bool) (loaded, error) {
	var out loaded
	var kind byte
	var sourceCRC, audioCRC uint32
	textLen, audioLen := int(size), 0
	if packed {
		h, err := section(ctx, f, soundHeader)
		if err != nil {
			return out, fmt.Errorf("incomplete LABSOUND header: %w", err)
		}
		le := binary.LittleEndian
		kind = h[9]
		if string(h[:8]) != soundMagic || h[8] != 1 || kind != soundPCM && kind != soundVorbis || le.Uint16(h[10:]) != 0 || crc32.ChecksumIEEE(h[:28]) != le.Uint32(h[28:]) {
			return out, fmt.Errorf("invalid LABSOUND signature, version, audio type, flags or header CRC")
		}
		t, a := le.Uint32(h[12:]), le.Uint32(h[16:])
		if t == 0 || t > sourceLimit || a == 0 || a > maxAudioBytes || int64(t)+int64(a)+soundHeader != size {
			return out, fmt.Errorf("invalid source or audio length")
		}
		textLen, audioLen = int(t), int(a)
		sourceCRC, audioCRC = le.Uint32(h[20:]), le.Uint32(h[24:])
	}
	if textLen <= 0 || textLen > sourceLimit {
		return out, fmt.Errorf("expected 1 to 262144 source bytes")
	}
	if !full {
		b, err := section(ctx, f, min(textLen, 4096))
		if err != nil {
			return out, err
		}
		// The prefix may end inside a long opening comment. Defer validation.
		h, err := labsource.Probe(ctx, string(b))
		if err != nil {
			if ctx.Err() != nil {
				return out, ctx.Err()
			}
			h = labsource.Header{Title: filepath.Base(path), Width: 1, Height: 1, Frames: 1, FPS: 1}
		}
		out.piece = labPiece(path, h)
		return out, nil
	}
	text, err := section(ctx, f, textLen)
	if err != nil {
		return out, err
	}
	if packed && crc32.ChecksumIEEE(text) != sourceCRC {
		return out, fmt.Errorf("source CRC mismatch")
	}
	src := string(text)
	plan, err := labsource.Parse(ctx, src)
	if err != nil {
		return out, err
	}
	h := plan.Header()
	var pcm []byte
	if packed {
		samples := 48000 * h.Frames
		if samples%h.FPS != 0 || samples/h.FPS > maxAudioBytes/4 {
			return out, fmt.Errorf("loop must fit 16 MiB and contain whole stereo samples")
		}
		samples /= h.FPS
		if kind == soundPCM && audioLen != 4*samples {
			return out, fmt.Errorf("expected exactly %d raw PCM bytes", 4*samples)
		}
		data, err := section(ctx, f, audioLen)
		if err != nil {
			return out, err
		}
		if crc32.ChecksumIEEE(data) != audioCRC {
			return out, fmt.Errorf("audio CRC mismatch")
		}
		if kind == soundVorbis {
			pcm, err = decodeOggContext(ctx, data, samples)
			if err != nil {
				return out, fmt.Errorf("expected one 48 kHz stereo Vorbis loop of %d samples: %w", samples, err)
			}
		} else {
			if bytes.HasPrefix(data, []byte("OggS")) || bytes.HasPrefix(data, []byte("RIFF")) {
				return out, fmt.Errorf("expected headerless PCM, found a container signature")
			}
			pcm = data
		}
	}
	if err := exactEnd(f); err != nil {
		return out, err
	}
	first := make([]byte, h.Width*h.Height*4)
	if err := plan.Paint(ctx, 0, first); err != nil {
		return out, err
	}
	out = loaded{piece: labPiece(path, h), plan: plan, first: first, pcm: pcm}
	label := filepath.Base(path)
	if packed {
		label += " (embedded)"
	}
	out.sources = []string{label}
	out.lines = [][]string{strings.Split(strings.TrimSuffix(strings.ReplaceAll(src, "\r\n", "\n"), "\n"), "\n")}
	plan.Cues(func(frame, start, end int) bool {
		out.markers = append(out.markers, marker{frame, start, end, out.sources[0]})
		return true
	})
	return out, nil
}

func packInput(path string, limit int) ([]byte, error) {
	st, err := os.Lstat(path)
	if err != nil || !st.Mode().IsRegular() || st.Size() < 1 || st.Size() > int64(limit) {
		return nil, fmt.Errorf("expected a regular file of 1..%d bytes: %s", limit, filepath.Base(path))
	}
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	opened, err := f.Stat()
	if err != nil || !opened.Mode().IsRegular() || !os.SameFile(st, opened) || st.Size() != opened.Size() {
		return nil, fmt.Errorf("input changed while opening")
	}
	b, err := section(context.Background(), f, int(st.Size()))
	if err != nil {
		return nil, err
	}
	return b, exactEnd(f)
}

func packSource(path, recording, dst string) error {
	if !isText(path) || !strings.EqualFold(filepath.Ext(dst), ".labp") {
		return fmt.Errorf("use .lab.txt input and a new .labp output")
	}
	var kind byte
	switch strings.ToLower(filepath.Ext(recording)) {
	case ".pcm":
		kind = soundPCM
	case ".ogg":
		kind = soundVorbis
	default:
		return fmt.Errorf("use an .ogg or .pcm recording")
	}
	text, err := packInput(path, sourceLimit)
	if err != nil {
		return err
	}
	audio, err := packInput(recording, maxAudioBytes)
	if err != nil {
		return err
	}
	h := make([]byte, soundHeader)
	copy(h, soundMagic)
	h[8] = 1
	h[9] = kind
	le := binary.LittleEndian
	le.PutUint32(h[12:], uint32(len(text)))
	le.PutUint32(h[16:], uint32(len(audio)))
	le.PutUint32(h[20:], crc32.ChecksumIEEE(text))
	le.PutUint32(h[24:], crc32.ChecksumIEEE(audio))
	le.PutUint32(h[28:], crc32.ChecksumIEEE(h[:28]))
	// Verify the written bytes through the same open handle. Publish atomically
	// without replacing any file, even if another writer created it meanwhile.
	f, err := os.CreateTemp(filepath.Dir(dst), ".labpack-*")
	if err != nil {
		return err
	}
	defer os.Remove(f.Name())
	defer f.Close()
	for _, part := range [][]byte{h, text, audio} {
		if _, err = f.Write(part); err != nil {
			return err
		}
	}
	if _, err = f.Seek(0, io.SeekStart); err != nil {
		return err
	}
	if _, err = inspectLab(context.Background(), dst, f, int64(len(h)+len(text)+len(audio)), true, true); err != nil {
		return err
	}
	if err = f.Close(); err != nil {
		return err
	}
	if err = os.Link(f.Name(), dst); err != nil {
		return fmt.Errorf("choose a new output name on a volume supporting hard links: %w", err)
	}
	return nil
}

func labCommand(args []string) int {
	var err error
	switch {
	case len(args) == 2 && args[0] == "-verify":
		if !isLab(args[1]) && !strings.EqualFold(filepath.Ext(args[1]), ".rwl") {
			err = fmt.Errorf("expected .rwl, .lab.txt or .labp")
		} else {
			var w loaded
			w, err = readPackage(args[1])
			if err == nil {
				width, height := w.native()
				fmt.Printf("Verified %dx%d, %d frames at %d fps\n", width, height, w.count, w.fps)
				if w.lab {
					peak, limit := w.plan.Budget()
					fmt.Printf("Peak paint cost %d of %d units (%d remaining)\n", peak, limit, limit-peak)
				}
			}
		}
	case len(args) == 4 && args[0] == "-frame":
		err = previewFrame(args[1], args[2], args[3])
	case len(args) == 4 && args[0] == "-pack-source":
		err = packSource(args[1], args[2], args[3])
	default:
		fmt.Fprintln(os.Stderr, usage)
		return 2
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	return 0
}
