package main

import (
	"bytes"
	"compress/zlib"
	"context"
	"encoding/base64"
	"encoding/binary"
	"fmt"
	"hash/crc32"
	"image/png"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// Original deterministic test card. Never execute the listing.
func testPixels(n int) []byte {
	data := make([]byte, 16*32*3)
	for y := range 32 {
		for x := range 16 {
			i := (y*16 + x) * 3
			data[i], data[i+1], data[i+2] = byte(y*7), byte(n*90), byte(x%3)
			if x == 2*n+y%8 {
				data[i] = 255
			}
		}
	}
	return data
}

const testIndex = 48 + 4 + 6 + 15 + 8
const testPayload = testIndex + 3*16

func sealTest(b []byte) {
	c := crc32.NewIEEE()
	c.Write(b[:44])
	c.Write(b[48:testPayload])
	binary.LittleEndian.PutUint32(b[44:], c.Sum32())
}
func testRaster(t *testing.T, kind uint16) []byte {
	t.Helper()
	source := []byte("inert\nline two")
	var audio []byte
	switch kind {
	case 1:
		audio = make([]byte, 4800*4)
	case 2:
		var err error
		audio, err = base64.StdEncoding.DecodeString(testOgg48kStereo3Frames)
		if err != nil {
			t.Fatal(err)
		}
	}
	var b bytes.Buffer
	put := func(v any) {
		if err := binary.Write(&b, binary.LittleEndian, v); err != nil {
			t.Fatal(err)
		}
	}
	b.WriteString("RWL2RGB\n")
	put([]uint16{16, 32, 30, 3, 4, 1, 1, kind})
	put([]uint32{0x030201, uint32(len(source)), uint32(len(audio)), crc32.ChecksumIEEE(source), crc32.ChecksumIEEE(audio), 0})
	b.WriteString("Card")
	put(uint16(15))
	put(uint32(len(source)))
	b.WriteString("source/test.txt")
	put([]uint16{1, 0, 2, 2})
	var payload bytes.Buffer
	payload.Write(source)
	payload.Write(audio)
	for n := range 3 {
		pixels := testPixels(n)
		data := pixels
		method := uint32(0)
		if n != 0 {
			method = 1
			var z bytes.Buffer
			w := zlib.NewWriter(&z)
			if _, err := w.Write(data); err != nil {
				t.Fatal(err)
			}
			if err := w.Close(); err != nil {
				t.Fatal(err)
			}
			data = z.Bytes()
		}
		put([]uint32{uint32(testPayload + payload.Len()), uint32(len(data)), crc32.ChecksumIEEE(pixels), method})
		payload.Write(data)
	}
	b.Write(payload.Bytes())
	sealTest(b.Bytes())
	return b.Bytes()
}

func TestRasterInvalid(t *testing.T) {
	path := filepath.Join(t.TempDir(), "bad.rwl2")
	le := binary.LittleEndian
	for name, mutate := range map[string]func([]byte) []byte{
		"short":  func(b []byte) []byte { return b[:len(b)-1] },
		"suffix": func(b []byte) []byte { return append(b, 0) },
		"compressed suffix": func(b []byte) []byte {
			p := b[testIndex+36:]
			le.PutUint32(p, le.Uint32(p)+1)
			sealTest(b)
			return append(b, 0)
		},
		"index checksum":    func(b []byte) []byte { b[44] ^= 1; return b },
		"text checksum":     func(b []byte) []byte { b[testPayload] ^= 1; return b },
		"malformed zlib":    func(b []byte) []byte { b[le.Uint32(b[testIndex+16:])] = 0; return b },
		"wrong first pixel": func(b []byte) []byte { b[le.Uint32(b[testIndex:])] ^= 1; return b },
		"sound checksum":    func(b []byte) []byte { b[testPayload+14] ^= 1; return b },
	} {
		t.Run(name, func(t *testing.T) {
			putPackage(t, path, mutate(testRaster(t, 1)))
			if _, e := readPackage(path); e == nil {
				t.Fatal("accepted")
			}
		})
	}
	for name, x := range map[string]struct {
		offset int
		v      uint32
	}{
		"geometry":      {8, 0xffffffff},
		"total":         {8, 1920 | 1080<<16},
		"time":          {12, 0xffffffff},
		"flags":         {24, 1 << 24},
		"audio codec":   {20, 3<<16 | 1},
		"audio size":    {32, 0xffffffff},
		"text size":     {28, 0xffffffff},
		"offset":        {testIndex, 0xffffffff},
		"overlap":       {testIndex + 16, testPayload},
		"length":        {testIndex + 4, 0xffffffff},
		"codec":         {testIndex + 12, 2},
		"cue":           {testIndex - 4, 3},
		"source escape": {58, 0x2f2e2e2f},
		"last crc":      {testIndex + 40, 1},
	} {
		t.Run(name, func(t *testing.T) {
			b := testRaster(t, 1)
			le.PutUint32(b[x.offset:], x.v)
			if name == "total" {
				le.PutUint16(b[14:], 1800)
			}
			sealTest(b)
			putPackage(t, path, b)
			if _, e := readPackage(path); e == nil {
				t.Fatal("accepted")
			}
		})
	}
}

func TestRasterTransportAndExport(t *testing.T) {
	withLibrary(t)
	path := filepath.Join(t.TempDir(), "card.rwl2")
	for kind := range uint16(3) {
		putPackage(t, path, testRaster(t, kind))
		work, err := readPackage(path)
		if err != nil {
			t.Fatal(err)
		}
		if !work.tall() || len(work.lines) != 1 || kind == 0 && len(work.pcm) != 0 || kind != 0 && len(work.pcm) != 19200 {
			t.Fatal("metadata or sound")
		}
		dir := t.TempDir()
		if _, err = exportWork(nil, path, dir, 0, 0); err != nil {
			t.Fatal(err)
		}
		for i := range 3 {
			data, err := os.ReadFile(filepath.Join(dir, fmt.Sprintf("frame-%04d.png", i)))
			if err != nil {
				t.Fatal(err)
			}
			img, e := png.Decode(bytes.NewReader(data))
			if e != nil || img.Bounds().Dx() != 16 || img.Bounds().Dy() != 32 {
				t.Fatal("native size", e)
			}
			pixels := testPixels(i)
			for j := range 512 {
				r, g, b, a := img.At(j%16, j/16).RGBA()
				if a != 65535 || r != 257*uint32(pixels[3*j]) || g != 257*uint32(pixels[3*j+1]) || b != 257*uint32(pixels[3*j+2]) {
					t.Fatal("PNG mismatch", i, j)
				}
			}
		}
		wav, e := os.ReadFile(filepath.Join(dir, "audio.wav"))
		if kind == 0 && !os.IsNotExist(e) || kind != 0 && !bytes.Equal(wav, wavFile(work.pcm)) {
			t.Fatal("WAV mismatch")
		}
	}
	g := player{}
	defer g.closeLibrary()
	defer g.stopTrack()
	g.openPath(path)
	waitForLoad(t, &g)
	if g.stream == nil || g.sound == nil || !g.follow || g.frame() != 0 {
		t.Fatal(g.status)
	}
	defer g.tex.Deallocate()
	g.togglePause()
	for _, n := range []int{0, 2, 1, 2, 0} {
		if err := g.seekFrame(n); err != nil {
			t.Fatal(err)
		}
		if g.frame() != n || g.clockFrame() != n || !g.paused || g.since != (time.Duration(n)*time.Second+29)/30 {
			t.Fatal("seek", n, g.frame(), g.since)
		}
		if n == 1 && (g.activeMarker() == nil || g.activeMarker().Line != 2) {
			t.Fatal("cue")
		}
		pixels := testPixels(n)
		for i := range 512 {
			if !bytes.Equal(g.pixels[i*4:i*4+3], pixels[i*3:i*3+3]) || g.pixels[i*4+3] != 255 {
				t.Fatal("presentation mismatch")
			}
		}
	}
	g.since = time.Second / 10
	if g.clockFrame() != 0 {
		t.Fatal("loop")
	}
}

func TestRasterDamageAndRetry(t *testing.T) {
	withLibrary(t)
	dir := t.TempDir()
	path := filepath.Join(dir, "late.rwl2")
	b := testRaster(t, 1)
	b[len(b)-1] ^= 1
	putPackage(t, path, b)
	if _, err := readPackage(path); err == nil {
		t.Fatal("verifier missed damaged last block")
	}
	g := player{}
	defer g.closeLibrary()
	defer g.stopTrack()
	g.openPath(path)
	waitForLoad(t, &g)
	if g.stream == nil || g.sound == nil {
		t.Fatal("failed to stage", g.status)
	}
	if !g.showRaster(1) {
		t.Fatal("second frame")
	}
	last := bytes.Clone(g.pixels)
	old := g.stream
	g.showRaster(2)
	g.togglePause()
	if !g.paused || g.sound != nil || !g.damaged || g.frame() != 1 || old.file != nil || !bytes.Equal(last, g.pixels) || !strings.Contains(g.status, "retry") {
		t.Fatal("late error escaped")
	}
	putPackage(t, path, testRaster(t, 1))
	g.selectPiece(0)
	waitForLoad(t, &g)
	if g.damaged || g.failed[0] || g.stream == nil || g.sound == nil {
		t.Fatal("retry")
	}
	defer g.tex.Deallocate()
	g.togglePause()
	sound, tex, since := g.sound, g.tex, g.since
	bad := filepath.Join(dir, "early.rwl2")
	putPackage(t, bad, b[:testPayload])
	g.openPath(bad)
	waitForLoad(t, &g)
	if g.sound != sound || g.tex != tex || g.since != since || !g.paused || len(pieces) != 1 {
		t.Fatal("failed switch")
	}
}

func TestRasterMixedCatalog(t *testing.T) {
	withLibrary(t)
	dir := t.TempDir()
	path := filepath.Join(dir, "a.rwl2")
	putPackage(t, path, testRaster(t, 0))
	old, err := os.ReadFile(writeTestRWL(t, manifest{Version: 1, Title: "Square", Cols: 2, Rows: 1, FPS: 1, Frames: 1, Background: "#000000"}, blankFrames(2, 1, 1, 'A'), nil))
	if err != nil {
		t.Fatal(err)
	}
	putPackage(t, filepath.Join(dir, "z.rwl"), old)
	g := player{}
	defer g.closeLibrary()
	g.libraryDir = dir
	g.beginScan(nil)
	waitForLoad(t, &g)
	if len(pieces) != 2 || g.id != 1 || g.stream != nil {
		t.Fatal("stable grouping")
	}
	g.moveWork(1)
	waitForLoad(t, &g)
	r := g.stream
	if r == nil || g.id != 0 {
		t.Fatal("mixed navigation")
	}
	g.selectPiece(0)
	stale := <-g.ready
	g.ready <- stale
	g.selectPiece(1)
	waitForLoad(t, &g)
	if stale.work.stream.file != nil || r.file != nil || g.stream != nil || g.id != 1 {
		t.Fatal("stale stream")
	}
	g.tex.Deallocate()
	for i := range 127 {
		putPackage(t, filepath.Join(dir, fmt.Sprintf("%d.rwl", i)), old)
	}
	items, skipped, err := scanLibrary(context.Background(), dir, false, nil)
	if err != nil || skipped != 1 || len(items) != 128 || items[0].raster {
		t.Fatal("reserved slots")
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if _, e := inspectPackage(ctx, path, true); e == nil {
		t.Fatal("ignored cancellation")
	}
}

func TestRasterExactInflation(t *testing.T) {
	path := filepath.Join(t.TempDir(), "size.rwl2")
	for _, delta := range []int{-1, 1} {
		b := testRaster(t, 0)
		last := b[testIndex+32:]
		off := binary.LittleEndian.Uint32(last)
		var z bytes.Buffer
		w := zlib.NewWriter(&z)
		raw := append(testPixels(2), 0)
		if _, err := w.Write(raw[:len(raw)-1+delta]); err != nil {
			t.Fatal(err)
		}
		if err := w.Close(); err != nil {
			t.Fatal(err)
		}
		binary.LittleEndian.PutUint32(last[4:], uint32(z.Len()))
		sealTest(b)
		putPackage(t, path, append(b[:off], z.Bytes()...))
		if _, e := readPackage(path); e == nil {
			t.Fatalf("accepted decoded length delta %d", delta)
		}
	}
}

func TestRasterExportPreflight(t *testing.T) {
	path := filepath.Join(t.TempDir(), "broken.rwl2")
	b := testRaster(t, 0)
	b[len(b)-1] ^= 1
	putPackage(t, path, b)
	out := t.TempDir()
	prior := filepath.Join(out, "export.txt")
	putPackage(t, prior, []byte("previous"))
	if _, err := exportWork(nil, path, out, 0, 0); err == nil {
		t.Fatal("damaged export succeeded")
	}
	if data, err := os.ReadFile(prior); err != nil || string(data) != "previous" {
		t.Fatal("cleared output before verification")
	}
}

func TestRasterShutdownAndSeeks(t *testing.T) {
	withLibrary(t)
	path := filepath.Join(t.TempDir(), "demo.rwl2")
	putPackage(t, path, testRaster(t, 0))
	g := player{}
	g.openPath(path)
	pending := <-g.ready
	if pending.err != nil {
		t.Fatal(pending.err)
	}
	g.ready <- pending
	g.closeLibrary()
	if pending.work.stream.file != nil {
		t.Fatal("pending handle left open")
	}
	g = player{}
	g.openPath(path)
	waitForLoad(t, &g)
	defer g.closeLibrary()
	if g.stream == nil {
		t.Fatal(g.status)
	}
	defer g.tex.Deallocate()
	g.togglePause()
	if err := g.seekFrame(2); err != nil {
		t.Fatal(err)
	}
	if !g.upload || g.frame() != 2 {
		t.Fatal("latest frame not queued")
	}
	g.since = 100 * time.Millisecond
	if !g.showRaster(g.clockFrame()) || g.frame() != 0 || !bytes.Equal(g.pixels[:3], testPixels(0)[:3]) {
		t.Fatal("loop did not present first frame")
	}
}
