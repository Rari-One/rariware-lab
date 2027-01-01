package main

import (
	"archive/zip"
	"bytes"
	"context"
	"encoding/binary"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/hajimehoshi/ebiten/v2/audio"
)

// Strict discovery checks complete fixture libraries independently of the UI.
func discover(dir string) (int, error) {
	items, skipped, err := scanLibrary(context.Background(), dir, true, nil)
	pieces = append(pieces, items...)
	return skipped, err
}

func tinyPackage(t *testing.T, ch rune) []byte {
	t.Helper()
	path := writeTestRWL(t, manifest{Version: 1, Title: "Test", Cols: 1, Rows: 1, FPS: 1, Frames: 1, Background: "#123456"}, blankFrames(1, 1, 1, ch), nil)
	b, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func putPackage(t *testing.T, path string, b []byte) {
	t.Helper()
	if err := os.WriteFile(path, b, 0600); err != nil {
		t.Fatal(err)
	}
}

func TestProvisionalCardsAndStartupBudget(t *testing.T) {
	withLibrary(t)
	dir := t.TempDir()
	bad, good := tinyPackage(t, 0), tinyPackage(t, 'x')
	for i := 0; i < 128; i++ {
		b := bad
		if i == 3 {
			b = good
		}
		putPackage(t, filepath.Join(dir, fmt.Sprintf("%03d.rwl", i)), b)
	}
	g := player{}
	g.libraryDir = dir
	g.beginScan(nil)
	waitForLoad(t, &g)
	if len(pieces) != 128 || g.attempts != 3 || len(g.failed) != 3 || g.tex != nil {
		t.Fatal(g.attempts, g.failed, len(pieces))
	}
	g.moveWork(1)
	waitForLoad(t, &g)
	if g.tex == nil || g.id != 3 {
		t.Fatal("could not navigate past failed works")
	}
	g.togglePause()
	tex, start := g.tex, g.start
	g.selectPiece(0)
	waitForLoad(t, &g)
	if g.tex != tex || g.start != start || !g.paused || g.id != 3 {
		t.Fatal("failure interrupted playback")
	}
	putPackage(t, pieces[0].path, good)
	g.selectPiece(0)
	waitForLoad(t, &g)
	if g.id != 0 || g.failed[0] {
		t.Fatal("retry failed")
	}
	g.layoutCards()
	if title := strings.Join(g.cards[0].lines, " "); title != "Test" {
		t.Fatalf("repaired card title = %q, want Test", title)
	}
	g.tex.Deallocate()
}

func TestStartupFallbackAndGeneration(t *testing.T) {
	withLibrary(t)
	dir := t.TempDir()
	b := tinyPackage(t, 'a')
	for _, name := range []string{"a.rwl", "b.rwl", "c.rwl"} {
		putPackage(t, filepath.Join(dir, name), b)
	}
	g := player{}
	g.libraryDir = dir
	g.beginScan([]string{filepath.Join(dir, "missing.rwl")})
	waitForLoad(t, &g)
	if g.tex == nil || g.id != 0 || !strings.Contains(g.status, "missing.rwl") {
		t.Fatal(g.status)
	}
	original := g.tex
	g.selectPiece(1)
	// Supersede even a successful result already waiting for the UI.
	first := <-g.ready
	g.ready <- first
	g.moveWork(1)
	g.pollLoading(false)
	if g.tex != original || g.id != 0 {
		t.Fatal("stale activation")
	}
	waitForLoad(t, &g)
	if g.id != 2 || g.tex == original {
		t.Fatal("latest intent lost")
	}
	tex, start := g.tex, g.start
	err := g.activate(1, first.work, func([]byte) (*audio.Player, error) { return nil, errors.New("unavailable") })
	if err == nil || g.id != 2 || g.tex != tex || g.start != start {
		t.Fatal("audio failure changed active work")
	}
	g.autoUntil = time.Now().Add(-time.Second)
	g.tryNext()
	if g.ready != nil {
		t.Fatal("late automatic attempt")
	}
	g.tex.Deallocate()
}

func TestCatalogLimitAndCancellation(t *testing.T) {
	dir := t.TempDir()
	b := tinyPackage(t, 'a')
	for i := 128; i >= 0; i-- {
		putPackage(t, filepath.Join(dir, fmt.Sprintf("%03d.RWL", i)), b)
	}
	list, skip, err := scanLibrary(context.Background(), dir, false, nil)
	if err != nil || skip != 1 || len(list) != 128 || filepath.Base(list[127].path) != "127.RWL" {
		t.Fatal(err, skip, len(list))
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if _, _, err := scanLibrary(ctx, dir, false, nil); err == nil {
		t.Fatal("ignored cancellation")
	}
}

func TestArchiveBoundsAndCRC(t *testing.T) {
	b := tinyPackage(t, 'x')
	path := filepath.Join(t.TempDir(), "work.rwl")
	i := bytes.LastIndex(b, []byte("PK\x01\x02"))
	b[i+16] ^= 1
	putPackage(t, path, b)
	if w, e := inspectPackage(context.Background(), path, false); e != nil || w.raw != nil {
		t.Fatal("probe decoded payload", e)
	}
	if _, e := readPackage(path); e == nil {
		t.Fatal("bad CRC")
	}
	b[i+16] ^= 1
	// A dishonest compressed length must not allow a truncated stream.
	saved := binary.LittleEndian.Uint32(b[i+20:])
	binary.LittleEndian.PutUint32(b[i+20:], saved-1)
	putPackage(t, path, b)
	if _, e := readPackage(path); e == nil {
		t.Fatal("short stream")
	}
	binary.LittleEndian.PutUint32(b[i+20:], saved)
	end := directoryEnd(b)
	binary.LittleEndian.PutUint16(b[end+10:], 1)
	putPackage(t, path, b)
	if _, e := readPackage(path); e == nil {
		t.Fatal("false record count")
	}
	var buf bytes.Buffer
	z := zip.NewWriter(&buf)
	if err := z.SetComment(strings.Repeat("a", 5000)); err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{"manifest.json", "frames.bin"} {
		w, e := z.CreateHeader(&zip.FileHeader{Name: name, Method: zip.Store})
		if e != nil {
			t.Fatal(e)
		}
		if name == "frames.bin" {
			_, e = w.Write(blankFrames(1, 1, 1, 'a'))
		} else {
			_, e = w.Write([]byte("{\"title\":\"old\",\"version\":1,\"cols\":1,\"rows\":1,\"frames\":1,\"fps\":1,\"background\":\"000000\",\"extra\":true}"))
		}
		if e != nil {
			t.Fatal(e)
		}
	}
	if e := z.Close(); e != nil {
		t.Fatal(e)
	}
	putPackage(t, path, buf.Bytes())
	if _, e := readPackage(path); e != nil {
		t.Fatal(e)
	}
}

func TestInvalidDropSupersedesRead(t *testing.T) {
	withLibrary(t)
	g := player{}
	g.openPath(filepath.Join("artworks", "00-carbon-paper.rwl"))
	g.openPath("wrong.txt")
	waitForLoad(t, &g)
	if g.tex != nil || len(pieces) != 0 || !strings.Contains(g.status, "wrong.txt") {
		t.Fatal("obsolete work activated")
	}
}
