package main

import (
	"archive/zip"
	"encoding/base64"
	"encoding/binary"
	"encoding/json"
	"image"
	"io/fs"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"golang.org/x/image/font"
	"golang.org/x/image/font/opentype"
)

// TestRepositoryPackages loads every .rwl and .rwl2 in the repository (and in RWL_DIR,
// when set) with the player's own loader.
func TestRepositoryPackages(t *testing.T) {
	roots := []string{".."}
	if extra := os.Getenv("RWL_DIR"); extra != "" {
		roots = append(roots, extra)
	}
	found := 0
	for _, root := range roots {
		err := filepath.WalkDir(root, func(path string, d fs.DirEntry, err error) error {
			if err != nil {
				return err
			}
			if d.IsDir() && d.Name() == ".git" {
				return filepath.SkipDir
			}
			if !d.IsDir() && (strings.EqualFold(filepath.Ext(path), ".rwl") || isRaster(path)) {
				found++
				if _, e := readPackage(path); e != nil {
					t.Errorf("%s: %v", path, e)
				}
			}
			return nil
		})
		if err != nil {
			t.Fatal(err)
		}
	}
	if found == 0 {
		t.Fatal("no packages found")
	}
}

func writeTestRWL(t *testing.T, m manifest, frames []byte, extra map[string][]byte) string {
	t.Helper()
	path := filepath.Join(t.TempDir(), "test.rwl")
	f, err := os.Create(path)
	if err != nil {
		t.Fatal(err)
	}
	z := zip.NewWriter(f)
	add := func(name string, data []byte) {
		w, e := z.Create(name)
		if e != nil {
			t.Fatal(e)
		}
		if _, e := w.Write(data); e != nil {
			t.Fatal(e)
		}
	}
	mb, err := json.Marshal(m)
	if err != nil {
		t.Fatal(err)
	}
	add("manifest.json", mb)
	add("frames.bin", frames)
	for name, data := range extra {
		add(name, data)
	}
	if err := z.Close(); err != nil {
		t.Fatal(err)
	}
	if err := f.Close(); err != nil {
		t.Fatal(err)
	}
	return path
}

func blankFrames(cols, rows, count int, ch rune) []byte {
	cell := [5]byte{byte(ch), byte(ch >> 8), 220, 200, 140}
	n := cols * rows * count
	out := make([]byte, n*5)
	for i := 0; i < n; i++ {
		copy(out[i*5:], cell[:])
	}
	return out
}

func TestV04LimitsAndParity(t *testing.T) {
	// Vertical HD grids with landscape cell-budget parity (cols*rows <= 9600)
	// and 1,800-frame duration (60 s at 30 fps) must load cleanly.
	okCases := []struct {
		name               string
		cols, rows, frames int
		wantTall           bool
	}{
		{"hd-portrait-90x80", 90, 80, 2, true},
		{"hd-portrait-100x89", 100, 89, 1, true},
		{"max-landscape-160x60", 160, 60, 1, false},
		{"sixty-seconds-1800", 2, 2, 1800, true},
	}
	for _, tc := range okCases {
		t.Run(tc.name, func(t *testing.T) {
			m := manifest{
				Version: 1, Title: tc.name, Cols: tc.cols, Rows: tc.rows,
				FPS: 30, Frames: tc.frames, Background: "#080b14",
			}
			p := writeTestRWL(t, m, blankFrames(tc.cols, tc.rows, tc.frames, ' '), nil)
			got, err := readPackage(p)
			if err != nil {
				t.Fatalf("expected valid package, got error: %v", err)
			}
			if got.piece.tall() != tc.wantTall {
				t.Fatalf("tall() = %v, want %v", got.piece.tall(), tc.wantTall)
			}
		})
	}

	// Verify 90x80 exports at exact 1080x1920 with zero letterboxing.
	w, h, step, box := exportSize(piece{w: 90, h: 80}, 0, 0)
	if w != 1080 || h != 1920 || step != 2 || box != image.Rect(0, 0, 1080, 1920) {
		t.Fatalf("exportSize(90x80) = (%d,%d, step=%d, box=%v), want 1080x1920 step 2 exact box", w, h, step, box)
	}

	// Oversized grids and frame counts must be rejected.
	badCases := []struct {
		name               string
		cols, rows, frames int
	}{
		{"rows-over-120", 10, 121, 1},
		{"cells-over-9600", 100, 97, 1},
		{"frames-over-1800", 1, 1, 1801},
		{"decoded-over-64MiB", 100, 89, 1600}, // 100*89*1600*5 = 71.2 MB > 64 MiB
	}
	for _, tc := range badCases {
		t.Run(tc.name, func(t *testing.T) {
			m := manifest{
				Version: 1, Title: tc.name, Cols: tc.cols, Rows: tc.rows,
				FPS: 30, Frames: tc.frames, Background: "#080b14",
			}
			p := writeTestRWL(t, m, blankFrames(1, 1, 1, ' '), nil)
			if _, err := readPackage(p); err == nil {
				t.Fatalf("expected rejection for %s, got nil error", tc.name)
			}
		})
	}
}

// testOgg48kStereo3Frames is a deterministic 48 kHz stereo Ogg Vorbis stream
// with exactly 4,800 stereo samples (0.1 s = 3 frames at 30 fps).
const testOgg48kStereo3Frames = "" +
	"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" +
	"PNEDAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" +
	"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" +
	"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" +
	"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" +
	"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" +
	"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" +
	"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" +
	"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" +
	"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" +
	"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" +
	"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQAAAQ4AAAEGAh" +
	"FBqyIgCIEwBwSBIkCZIEzQNIlgVNg6bBNAGSZUHToGkwTQAAAAAAAAAAAAAkTYOmQdMgigBJ06Bp" +
	"0DSIIgAAAAAAAAAAAACSpkHToGkQRYCkadA0aBpEEQAAAAAAAAAAAADPNCGKEEWYJsAzTYgiRBGm" +
	"CQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAIAAAYcAAACDChDBQasiIAiBMAcDiKZQEAgOM4lgUAAI7j" +
	"WBYAAFiWJYoAAGBZmigCAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" +
	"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" +
	"Gw=="

func TestOggAudioLoadAndExport(t *testing.T) {
	ogg, err := base64.StdEncoding.DecodeString(testOgg48kStereo3Frames)
	if err != nil {
		t.Fatal(err)
	}
	m := manifest{
		Version: 1, Title: "Ogg Test", Cols: 6, Rows: 4,
		FPS: 30, Frames: 3, Background: "#080b14", Audio: "audio.ogg",
	}
	p := writeTestRWL(t, m, blankFrames(6, 4, 3, '✦'), map[string][]byte{"audio.ogg": ogg})
	got, err := readPackage(p)
	if err != nil {
		t.Fatalf("readPackage(audio.ogg) failed: %v", err)
	}
	wantBytes := 4800 * 4
	if len(got.pcm) != wantBytes {
		t.Fatalf("decoded PCM length = %d, want %d", len(got.pcm), wantBytes)
	}
	var peak int16
	for i := 0; i < len(got.pcm); i += 2 {
		v := int16(binary.LittleEndian.Uint16(got.pcm[i:]))
		if v < 0 {
			v = -v
		}
		if v > peak {
			peak = v
		}
	}
	if peak < 8000 {
		t.Fatalf("decoded Ogg PCM unexpectedly quiet: peak=%d", peak)
	}

	// Headless export must write frames + WAV of exact loop length.
	f, err := opentype.Parse(mono)
	if err != nil {
		t.Fatal(err)
	}
	face, err := opentype.NewFace(f, &opentype.FaceOptions{Size: 15, DPI: 72, Hinting: font.HintingFull})
	if err != nil {
		t.Fatal(err)
	}
	outDir := filepath.Join(t.TempDir(), "out")
	report, err := exportWork(face, p, outDir, 360, 480)
	if err != nil {
		t.Fatalf("exportWork(audio.ogg) failed: %v", err)
	}
	if !strings.Contains(report, "audio.wav") {
		t.Fatalf("export report missing audio.wav: %q", report)
	}
	wavInfo, err := os.Stat(filepath.Join(outDir, "audio.wav"))
	if err != nil || wavInfo.Size() != int64(44+wantBytes) {
		t.Fatalf("audio.wav size = %v (err=%v), want %d", wavInfo, err, 44+wantBytes)
	}

	// Loop length mismatch (4 frames wants 6,400 samples, fixture has 4,800) must fail.
	badLen := m
	badLen.Frames = 4
	pBadLen := writeTestRWL(t, badLen, blankFrames(6, 4, 4, ' '), map[string][]byte{"audio.ogg": ogg})
	if _, err := readPackage(pBadLen); err == nil {
		t.Fatal("expected error when audio.ogg length does not match loop")
	}

	// Corrupt Ogg payload must fail.
	pCorrupt := writeTestRWL(t, m, blankFrames(6, 4, 3, ' '), map[string][]byte{"audio.ogg": []byte("not ogg")})
	if _, err := readPackage(pCorrupt); err == nil {
		t.Fatal("expected error for corrupt audio.ogg")
	}

	// Unsupported audio extension must fail.
	badAudio := m
	badAudio.Audio = "audio.mp3"
	pBadAudio := writeTestRWL(t, badAudio, blankFrames(6, 4, 3, ' '), map[string][]byte{"audio.mp3": ogg})
	if _, err := readPackage(pBadAudio); err == nil {
		t.Fatal("expected error for unsupported audio.mp3")
	}
}

func TestProceduralCelestialGlyphs(t *testing.T) {
	f, err := opentype.Parse(mono)
	if err != nil {
		t.Fatal(err)
	}
	face, err := opentype.NewFace(f, &opentype.FaceOptions{Size: 15, DPI: 72, Hinting: font.HintingFull})
	if err != nil {
		t.Fatal(err)
	}
	g := player{face: face, masks: map[rune]*image.Alpha{}}
	glyphs := []rune{'✦', '✧', '✴', '❖', '★', '☆'}
	seen := map[string]rune{}
	for _, ch := range glyphs {
		m := g.mask(ch)
		if m.Bounds().Dx() != 9 || m.Bounds().Dy() != 18 {
			t.Fatalf("glyph %q mask bounds = %v, want 9x18", ch, m.Bounds())
		}
		lit := 0
		for y := 0; y < 18; y++ {
			for x := 0; x < 9; x++ {
				a := m.AlphaAt(x, y).A
				if a > 0 {
					lit++
				}
				if a != m.AlphaAt(8-x, y).A {
					t.Errorf("glyph %q not horizontally symmetric at (%d,%d)", ch, x, y)
				}
			}
		}
		if lit == 0 {
			t.Errorf("glyph %q rendered empty mask", ch)
		}
		key := string(m.Pix)
		if prev, dup := seen[key]; dup {
			t.Errorf("glyph %q duplicated mask of %q", ch, prev)
		}
		seen[key] = ch
	}
}

func makeOggPage(headerType byte, granule int64, serial, seq uint32, packets [][]byte) []byte {
	var segs []byte
	var body []byte
	for _, pkt := range packets {
		rem := pkt
		for len(rem) >= 255 {
			segs = append(segs, 255)
			body = append(body, rem[:255]...)
			rem = rem[255:]
		}
		segs = append(segs, byte(len(rem)))
		body = append(body, rem...)
	}
	page := make([]byte, 27+len(segs)+len(body))
	copy(page[0:4], "OggS")
	page[4] = 0
	page[5] = headerType
	binary.LittleEndian.PutUint64(page[6:14], uint64(granule))
	binary.LittleEndian.PutUint32(page[14:18], serial)
	binary.LittleEndian.PutUint32(page[18:22], seq)
	page[26] = byte(len(segs))
	copy(page[27:], segs)
	copy(page[27+len(segs):], body)
	binary.LittleEndian.PutUint32(page[22:26], oggPageCRC(page))
	return page
}

func validVorbisIdentPacket() []byte {
	p := make([]byte, 30)
	copy(p[0:7], "\x01vorbis")
	binary.LittleEndian.PutUint32(p[7:11], 0)     // version
	p[11] = 2                                     // stereo
	binary.LittleEndian.PutUint32(p[12:16], 48000) // 48 kHz
	p[28] = (11 << 4) | 8                         // blocksize0=256, blocksize1=2048
	p[29] = 1                                     // framing
	return p
}

func validVorbisCommentPacket() []byte {
	p := make([]byte, 7+4+4+1)
	copy(p[0:7], "\x03vorbis")
	// vendor_len=0, num_comments=0, framing=1
	p[15] = 1
	return p
}

func makeCraftedOgg(ident, comment, setup []byte, granule int64) []byte {
	var out []byte
	out = append(out, makeOggPage(0x02, 0, 1, 0, [][]byte{ident})...)
	out = append(out, makeOggPage(0x00, 0, 1, 1, [][]byte{comment, setup})...)
	out = append(out, makeOggPage(0x04, granule, 1, 2, [][]byte{{0x00}})...)
	return out
}

func makeOversizedCommentOgg(commentSize int, granule int64) []byte {
	comment := make([]byte, commentSize)
	copy(comment[0:7], "\x03vorbis")
	binary.LittleEndian.PutUint32(comment[7:11], uint32(commentSize-16))
	comment[commentSize-1] = 1
	setup := append([]byte("\x05vorbis"), make([]byte, 8)...)

	var out []byte
	out = append(out, makeOggPage(0x02, 0, 1, 0, [][]byte{validVorbisIdentPacket()})...)
	// Split the oversized comment across valid-CRC Ogg pages using continuation lacing.
	const maxPagePayload = 255 * 250
	seq := uint32(1)
	for off := 0; off < len(comment); {
		end := off + maxPagePayload
		continued := byte(0)
		if off > 0 {
			continued = 0x01
		}
		if end < len(comment) {
			chunk := comment[off:end]
			segs := make([]byte, 250)
			for i := range segs {
				segs[i] = 255
			}
			page := make([]byte, 27+len(segs)+len(chunk))
			copy(page[0:4], "OggS")
			page[5] = continued
			binary.LittleEndian.PutUint32(page[14:18], 1)
			binary.LittleEndian.PutUint32(page[18:22], seq)
			page[26] = byte(len(segs))
			copy(page[27:], segs)
			copy(page[27+len(segs):], chunk)
			binary.LittleEndian.PutUint32(page[22:26], oggPageCRC(page))
			out = append(out, page...)
		} else {
			out = append(out, makeOggPage(continued, 0, 1, seq, [][]byte{comment[off:], setup})...)
		}
		off = end
		seq++
	}
	out = append(out, makeOggPage(0x04, granule, 1, seq, [][]byte{{0x00}})...)
	return out
}

func TestOggMalformedHeadersAndMetadata(t *testing.T) {
	validOgg, err := base64.StdEncoding.DecodeString(testOgg48kStereo3Frames)
	if err != nil {
		t.Fatal(err)
	}

	// 1. Corrupted Ogg page CRC checksum (single-bit flip in payload).
	badCRC := append([]byte(nil), validOgg...)
	badCRC[len(badCRC)-1] ^= 0x01

	// 2. Oversized comment count bomb (0x7fffffff would allocate ~34 GiB if unchecked).
	commentCountBomb := make([]byte, 16)
	copy(commentCountBomb[0:7], "\x03vorbis")
	binary.LittleEndian.PutUint32(commentCountBomb[11:15], 0x7fffffff)
	commentCountBomb[15] = 1
	setupStub := append([]byte("\x05vorbis"), make([]byte, 8)...)

	// 3. Oversized vendor length exceeding packet bounds.
	vendorLenBomb := make([]byte, 16)
	copy(vendorLenBomb[0:7], "\x03vorbis")
	binary.LittleEndian.PutUint32(vendorLenBomb[7:11], 0x7fffffff)
	vendorLenBomb[15] = 1

	// 4. Oversized comment packet (> 64 KiB across multiple pages).
	oversizedCommentOgg := makeOversizedCommentOgg(maxVorbisHeaderBytes+1024, 4800)

	// 5. Invalid Vorbis identification header (blocksize0 > blocksize1).
	badBlockIdent := validVorbisIdentPacket()
	badBlockIdent[28] = (7 << 4) | 11 // bs0=11 > bs1=7

	// 6. Codebook setup bomb: numEntries=0 (uint32 wrap 0*2-2 in decoder).
	zeroEntrySetup := []byte{'\x05', 'v', 'o', 'r', 'b', 'i', 's', 0x00, 0x42, 0x43, 0x56, 0x02, 0x00, 0x00, 0x00, 0x00, 0x00}

	// 7. Codebook setup bomb: huge numEntries (1,000,000) * dimensions (256).
	hugeCodebookSetup := []byte{'\x05', 'v', 'o', 'r', 'b', 'i', 's', 0x00, 0x42, 0x43, 0x56, 0x00, 0x01, 0x40, 0x42, 0x0f, 0x00}

	// 8. Chained Ogg stream (two concatenated valid streams).
	chainedOgg := append(append([]byte(nil), validOgg...), validOgg...)

	cases := []struct {
		name string
		data []byte
	}{
		{"bad-crc", badCRC},
		{"comment-count-bomb", makeCraftedOgg(validVorbisIdentPacket(), commentCountBomb, setupStub, 4800)},
		{"vendor-length-bomb", makeCraftedOgg(validVorbisIdentPacket(), vendorLenBomb, setupStub, 4800)},
		{"oversized-comment-packet", oversizedCommentOgg},
		{"invalid-ident-blocksize", makeCraftedOgg(badBlockIdent, validVorbisCommentPacket(), setupStub, 4800)},
		{"codebook-zero-entries", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), zeroEntrySetup, 4800)},
		{"codebook-huge-entries", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), hugeCodebookSetup, 4800)},
		{"chained-stream", chainedOgg},
	}

	m := manifest{
		Version: 1, Title: "Bad Ogg", Cols: 4, Rows: 4,
		FPS: 30, Frames: 3, Background: "#080b14", Audio: "audio.ogg",
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			p := writeTestRWL(t, m, blankFrames(4, 4, 3, ' '), map[string][]byte{"audio.ogg": tc.data})
			if _, err := readPackage(p); err == nil {
				t.Fatalf("expected error for %s, got nil", tc.name)
			}
		})
	}
}

func TestDiscoverRejectsMalformedOgg(t *testing.T) {
	validOgg, err := base64.StdEncoding.DecodeString(testOgg48kStereo3Frames)
	if err != nil {
		t.Fatal(err)
	}
	badCRC := append([]byte(nil), validOgg...)
	badCRC[len(badCRC)-1] ^= 0x01

	commentBomb := make([]byte, 16)
	copy(commentBomb[0:7], "\x03vorbis")
	binary.LittleEndian.PutUint32(commentBomb[11:15], 0x7fffffff)
	commentBomb[15] = 1
	setupStub := append([]byte("\x05vorbis"), make([]byte, 8)...)
	zeroEntrySetup := []byte{'\x05', 'v', 'o', 'r', 'b', 'i', 's', 0x00, 0x42, 0x43, 0x56, 0x02, 0x00, 0x00, 0x00, 0x00, 0x00}

	dir := t.TempDir()
	writeInto := func(filename, title string, oggData []byte) {
		m := manifest{
			Version: 1, Title: title, Cols: 4, Rows: 4,
			FPS: 30, Frames: 3, Background: "#080b14", Audio: "audio.ogg",
		}
		src := writeTestRWL(t, m, blankFrames(4, 4, 3, ' '), map[string][]byte{"audio.ogg": oggData})
		data, e := os.ReadFile(src)
		if e != nil {
			t.Fatal(e)
		}
		if e := os.WriteFile(filepath.Join(dir, filename), data, 0o600); e != nil {
			t.Fatal(e)
		}
	}

	writeInto("01-valid.rwl", "Valid Ogg", validOgg)
	writeInto("02-bad-crc.rwl", "Bad CRC", badCRC)
	writeInto("03-comment-bomb.rwl", "Comment Bomb", makeCraftedOgg(validVorbisIdentPacket(), commentBomb, setupStub, 4800))
	writeInto("04-codebook-bomb.rwl", "Codebook Bomb", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), zeroEntrySetup, 4800))
	writeInto("05-bad-huffman.rwl", "Bad Huffman", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeSetupWithUndersubscribedHuffman(), 4800))
	writeInto("06-residue-order.rwl", "Bad Residue", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeMinimalValidSetup(func(cfg *setupSpec) { cfg.resBegin, cfg.resEnd = 200, 100 }), 4800))
	writeInto("07-truncated-pkt.rwl", "Truncated Packet", makeValidHeadersWithAudioPackets(t, validOgg, [][]byte{{0x00}, {0x00}}, 4800))

	saved := pieces
	pieces = nil
	t.Cleanup(func() { pieces = saved })

	skipped, err := discover(dir)
	if err != nil {
		t.Fatalf("discover failed: %v", err)
	}
	if skipped != 6 || len(pieces) != 1 || pieces[0].name != "Valid Ogg" {
		t.Fatalf("discover got skipped=%d pieces=%d (%+v), want skipped=6 and 1 valid piece", skipped, len(pieces), pieces)
	}
}

type vorbisBitWriter struct {
	buf    []byte
	bitPos uint
}

func (w *vorbisBitWriter) write(val uint32, n uint) {
	for i := uint(0); i < n; i++ {
		byteIdx := w.bitPos >> 3
		for int(byteIdx) >= len(w.buf) {
			w.buf = append(w.buf, 0)
		}
		if (val>>i)&1 != 0 {
			w.buf[byteIdx] |= 1 << (w.bitPos & 7)
		}
		w.bitPos++
	}
}

func (w *vorbisBitWriter) writeCodebook(dims, entries uint32, lengths []uint8, lookupType uint32) {
	w.write(0x564342, 24)
	w.write(dims, 16)
	w.write(entries, 24)
	w.write(0, 1) // unordered
	w.write(0, 1) // not sparse
	for _, l := range lengths {
		w.write(uint32(l-1), 5)
	}
	w.write(lookupType, 4)
	if lookupType == 1 || lookupType == 2 {
		w.write(0, 32) // min
		w.write(0, 32) // delta
		w.write(0, 4)  // valueBits = 1
		w.write(0, 1)  // sequenceP = false
		count := entries * dims
		if lookupType == 1 {
			count = 1
			for p := uint32(1); ; p++ {
				v := uint64(1)
				for d := uint32(0); d < dims; d++ {
					v *= uint64(p)
				}
				if v > uint64(entries) {
					count = p - 1
					break
				}
			}
		}
		for i := uint32(0); i < count; i++ {
			w.write(0, 1)
		}
	}
}

type setupSpec struct {
	cbDims           uint32
	floor1MasterBook uint32
	floor1DupX       bool
	resBegin, resEnd uint32
	resClassbook     uint32
	resVecBook       uint32
	mapFloor         uint32
	mapResidue       uint32
	modeMapping      uint32
}

// makeMinimalValidSetup builds a syntactically complete Vorbis setup packet
// with two codebooks (book 0: scalar complete tree, book 1: vector complete
// tree) and applies mutate to inject one targeted structural fault.
func makeMinimalValidSetup(mutate func(*setupSpec)) []byte {
	cfg := setupSpec{
		cbDims:           2,
		floor1MasterBook: 0,
		resBegin:         0,
		resEnd:           64,
		resClassbook:     0,
		resVecBook:       1,
		mapFloor:         0,
		mapResidue:       0,
		modeMapping:      0,
	}
	if mutate != nil {
		mutate(&cfg)
	}
	var w vorbisBitWriter
	w.write(1, 8)                                          // 2 codebooks (0 and 1)
	w.writeCodebook(cfg.cbDims, 2, []uint8{1, 1}, 0)       // book 0: scalar complete tree
	w.writeCodebook(2, 2, []uint8{1, 1}, 2)                // book 1: vector complete tree
	w.write(0, 6)                                          // 1 time transform
	w.write(0, 16)                                         // transform 0 = 0
	w.write(0, 6)                                          // 1 floor
	w.write(1, 16)                                         // floor1
	w.write(1, 5)                                          // 1 partition
	w.write(0, 4)                                          // partition 0 uses class 0
	w.write(1, 3)                                          // class 0 dim = 2
	w.write(1, 2)                                          // class 0 subclass = 1
	w.write(cfg.floor1MasterBook, 8)                       // masterbook
	w.write(1, 8)                                          // subclass book 0 -> book 0
	w.write(1, 8)                                          // subclass book 1 -> book 0
	w.write(0, 2)                                          // multiplier = 1
	w.write(7, 4)                                          // rangebits = 7 (limit 128)
	w.write(32, 7)                                         // xList[2]
	if cfg.floor1DupX {
		w.write(32, 7) // duplicate xList[3] == xList[2]
	} else {
		w.write(64, 7)
	}
	w.write(0, 6)                  // 1 residue
	w.write(0, 16)                 // residue type 0
	w.write(cfg.resBegin, 24)      // begin
	w.write(cfg.resEnd, 24)        // end
	w.write(15, 24)                // partitionSize = 16
	w.write(0, 6)                  // 1 classification
	w.write(cfg.resClassbook, 8)   // classbook
	w.write(1, 3)                  // cascade low = 1 (pass 0 active)
	w.write(0, 1)                  // no high bits
	w.write(cfg.resVecBook, 8)     // pass 0 book
	w.write(0, 6)                  // 1 mapping
	w.write(0, 16)                 // mapping type 0
	w.write(0, 1)                  // 1 submap
	w.write(0, 1)                  // no coupling
	w.write(0, 2)                  // reserved = 0
	w.write(0, 8)                  // submap 0 time
	w.write(cfg.mapFloor, 8)       // submap 0 floor
	w.write(cfg.mapResidue, 8)     // submap 0 residue
	w.write(0, 6)                  // 1 mode
	w.write(0, 1)                  // blockflag = 0
	w.write(0, 16)                 // windowType = 0
	w.write(0, 16)                 // transformType = 0
	w.write(cfg.modeMapping, 8)    // mapping index
	w.write(1, 1)                  // framing bit
	return append([]byte("\x05vorbis"), w.buf...)
}

func makeSetupWithUndersubscribedHuffman() []byte {
	var w vorbisBitWriter
	w.write(0, 8) // 1 codebook
	// 2 entries of length 2 -> Kraft sum = 0.5 < 1.0 (leaves empty slots!)
	w.writeCodebook(2, 2, []uint8{2, 2}, 0)
	return append([]byte("\x05vorbis"), w.buf...)
}

func makeSetupWithOversubscribedHuffman() []byte {
	var w vorbisBitWriter
	w.write(0, 8) // 1 codebook
	// 3 entries of length 1 -> Kraft sum = 1.5 > 1.0
	w.writeCodebook(2, 3, []uint8{1, 1, 1}, 0)
	return append([]byte("\x05vorbis"), w.buf...)
}

func makeSetupWithAggregateEntryBomb() []byte {
	var w vorbisBitWriter
	// 128 codebooks * 1024 entries each = 131,072 entries > 65,536 aggregate cap.
	// Use ordered lengths so the packet stays tiny (< 2 KiB).
	w.write(127, 8) // 128 codebooks
	for i := 0; i < 128; i++ {
		w.write(0x564342, 24)
		w.write(1, 16)    // dims = 1
		w.write(1024, 24) // entries = 1024
		w.write(1, 1)     // ordered
		w.write(9, 5)     // curLen = 10 (2^10 = 1024 -> exact Kraft sum)
		w.write(1024, 11) // all 1024 entries at length 10
		w.write(0, 4)     // lookupType = 0
	}
	return append([]byte("\x05vorbis"), w.buf...)
}

// extractFirstThreeOggPackets pulls the valid Vorbis header packets from a real
// Ogg fixture so packet-level tests reuse genuine libvorbis setup tables.
func extractFirstThreeOggPackets(t *testing.T, data []byte) [][]byte {
	t.Helper()
	var headers [][]byte
	var cur []byte
	for off := 0; off < len(data) && len(headers) < 3; {
		nseg := int(data[off+26])
		segs := data[off+27 : off+27+nseg]
		p := off + 27 + nseg
		for _, seg := range segs {
			cur = append(cur, data[p:p+int(seg)]...)
			p += int(seg)
			if seg < 255 {
				headers = append(headers, cur)
				cur = nil
				if len(headers) == 3 {
					break
				}
			}
		}
		off = p
	}
	if len(headers) != 3 {
		t.Fatalf("failed to extract 3 Vorbis headers from fixture")
	}
	return headers
}

func makeValidHeadersWithAudioPackets(t *testing.T, validOgg []byte, audioPkts [][]byte, granule int64) []byte {
	t.Helper()
	hdrs := extractFirstThreeOggPackets(t, validOgg)
	var out []byte
	out = append(out, makeOggPage(0x02, 0, 1, 0, [][]byte{hdrs[0]})...)
	out = append(out, makeOggPage(0x00, 0, 1, 1, [][]byte{hdrs[1], hdrs[2]})...)
	out = append(out, makeOggPage(0x04, granule, 1, 2, audioPkts)...)
	return out
}

func TestOggMalformedSetupAndPackets(t *testing.T) {
	if _, err := validateVorbisSetup(makeMinimalValidSetup(nil), 2048); err != nil {
		t.Fatalf("baseline makeMinimalValidSetup(nil) failed validation: %v", err)
	}
	validOgg, err := base64.StdEncoding.DecodeString(testOgg48kStereo3Frames)
	if err != nil {
		t.Fatal(err)
	}

	// Build an excessive-packet-count stream (valid headers + 300 tiny packets > 4800/32+64=214).
	manyPackets := make([][]byte, 300)
	for i := range manyPackets {
		manyPackets[i] = []byte{0x00}
	}
	hdrs := extractFirstThreeOggPackets(t, validOgg)
	var excessivePktsOgg []byte
	excessivePktsOgg = append(excessivePktsOgg, makeOggPage(0x02, 0, 1, 0, [][]byte{hdrs[0]})...)
	excessivePktsOgg = append(excessivePktsOgg, makeOggPage(0x00, 0, 1, 1, [][]byte{hdrs[1], hdrs[2]})...)
	excessivePktsOgg = append(excessivePktsOgg, makeOggPage(0x00, 0, 1, 2, manyPackets[:150])...)
	excessivePktsOgg = append(excessivePktsOgg, makeOggPage(0x04, 4800, 1, 3, manyPackets[150:])...)

	cases := []struct {
		name string
		data []byte
	}{
		{"codebook-zero-dims", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeMinimalValidSetup(func(c *setupSpec) { c.cbDims = 0 }), 4800)},
		{"codebook-aggregate-entry-bomb", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeSetupWithAggregateEntryBomb(), 4800)},
		{"huffman-undersubscribed", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeSetupWithUndersubscribedHuffman(), 4800)},
		{"huffman-oversubscribed", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeSetupWithOversubscribedHuffman(), 4800)},
		{"residue-begin-gt-end", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeMinimalValidSetup(func(c *setupSpec) { c.resBegin, c.resEnd = 128, 64 }), 4800)},
		{"residue-bad-classbook", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeMinimalValidSetup(func(c *setupSpec) { c.resClassbook = 9 }), 4800)},
		{"residue-scalar-vector-book", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeMinimalValidSetup(func(c *setupSpec) { c.resVecBook = 0 }), 4800)},
		{"floor1-bad-masterbook", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeMinimalValidSetup(func(c *setupSpec) { c.floor1MasterBook = 9 }), 4800)},
		{"floor1-duplicate-x", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeMinimalValidSetup(func(c *setupSpec) { c.floor1DupX = true }), 4800)},
		{"mapping-bad-floor", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeMinimalValidSetup(func(c *setupSpec) { c.mapFloor = 9 }), 4800)},
		{"mapping-bad-residue", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeMinimalValidSetup(func(c *setupSpec) { c.mapResidue = 9 }), 4800)},
		{"mode-bad-mapping", makeCraftedOgg(validVorbisIdentPacket(), validVorbisCommentPacket(), makeMinimalValidSetup(func(c *setupSpec) { c.modeMapping = 9 }), 4800)},
		{"truncated-audio-packets", makeValidHeadersWithAudioPackets(t, validOgg, [][]byte{{0x00}, {0x00}}, 4800)},
		{"empty-audio-packet", makeValidHeadersWithAudioPackets(t, validOgg, [][]byte{{}, {0x00}}, 4800)},
		{"non-audio-packet-after-headers", makeValidHeadersWithAudioPackets(t, validOgg, [][]byte{{0x01}, {0x00}}, 4800)},
		{"single-overlap-only-packet", makeValidHeadersWithAudioPackets(t, validOgg, [][]byte{{0x00}}, 4800)},
		{"excessive-audio-packets", excessivePktsOgg},
	}

	m := manifest{
		Version: 1, Title: "Malformed Setup", Cols: 4, Rows: 4,
		FPS: 30, Frames: 3, Background: "#080b14", Audio: "audio.ogg",
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			p := writeTestRWL(t, m, blankFrames(4, 4, 3, ' '), map[string][]byte{"audio.ogg": tc.data})
			if _, err := readPackage(p); err == nil {
				t.Fatalf("expected error for %s, got nil", tc.name)
			}
		})
	}
}



