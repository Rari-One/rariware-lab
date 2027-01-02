package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestLabPlayback(t *testing.T) {
	withLibrary(t)
	g := player{}
	defer g.closeLibrary()
	g.openPath("examples/pine.lab.txt")
	waitForLoad(t, &g)
	if g.plan == nil || len(g.pixels) != 160*90*4 || !g.upload || !g.follow {
		t.Fatal(g.status)
	}
	defer func() { g.tex.Deallocate() }()
	g.presentLab(0)
	if g.done == nil || g.next != 1 {
		t.Fatal("missing lookahead")
	}
	g.togglePause()
	for _, n := range []int{1, 48, 95, 0, 36, 59, 60, 24} {
		if err := g.seekFrame(n); err != nil || g.frame() != n {
			t.Fatal(n, err)
		}
		g.presentLab(g.frame())
		m := g.activeMarker()
		if m == nil || n >= 36 && n < 60 && (m.Line != 24 || m.EndLine != 29) || (n < 36 || n >= 60) && (m.Line != 19 || m.EndLine != 22) {
			t.Fatal(n, m)
		}
		if n == 48 {
			b := make([]byte, 0, 160*90*3)
			for i := 0; i < len(g.pixels); i += 4 {
				b = append(b, g.pixels[i:i+3]...)
			}
			if fmt.Sprintf("%x", sha256.Sum256(b)) != "182cd857e1d1bc6e1da6d5c067041aaaeea2d8754564a98c31842bf864238330" {
				t.Fatal("frame 48")
			}
		}
	}
	if g.done != nil {
		t.Fatal("paused work scheduled")
	}
	g.togglePause()
	g.presentLab(g.last)
	g.openPath("examples/pulse.lab.txt")
	old := <-g.ready
	g.ready <- old
	g.openPath("examples/pine.lab.txt")
	g.pollLoading(false)
	if g.id != 0 || len(pieces) != 1 {
		t.Fatal("obsolete activation")
	}
	waitForLoad(t, &g)
	if g.done != nil || g.last != 0 || g.plan == nil {
		t.Fatal("stale worker")
	}
	g.presentLab(0)
	g.closeLibrary()
	if g.done != nil || g.ready != nil {
		t.Fatal("shutdown")
	}
}

func TestLabMixedAudio(t *testing.T) {
	withLibrary(t)
	_, ogg := recordings(t)
	g := player{}
	defer func() {
		g.closeLibrary()
		g.stopTrack()
		if g.tex != nil {
			g.tex.Deallocate()
		}
	}()
	g.openPath(v1Sound(t, "ogg", ogg))
	waitForLoad(t, &g)
	if g.sound == nil || g.plan != nil || len(g.raw) != 15 {
		t.Fatal("v1 Ogg", g.status)
	}
	old, tex, start := g.sound, g.tex, g.start
	dir := t.TempDir()
	track := filepath.Join(dir, "a.ogg")
	path := filepath.Join(dir, "b.labp")
	putPackage(t, track, ogg)
	bad := filepath.Join(dir, "bad.lab.txt")
	putPackage(t, bad, []byte(labFixture(t)+"\ninvalid"))
	g.openPath(bad)
	waitForLoad(t, &g)
	if g.sound != old || g.tex != tex || g.start != start || g.paused || g.id != 0 {
		t.Fatal("damaged candidate replaced active track")
	}
	if err := packSource("examples/pulse.lab.txt", track, path); err != nil {
		t.Fatal(err)
	}
	g.openPath(path)
	waitForLoad(t, &g)
	if g.plan == nil || g.sound == nil || g.sound == old || g.id != 1 || g.raw != nil {
		t.Fatal(g.status)
	}
	// Input is closed after selection. Damage on disk cannot alter a staged plan.
	if err := os.Remove(path); err != nil {
		t.Fatal(err)
	}
	g.togglePause()
	for _, n := range []int{2, 0, 1} {
		if err := g.seekFrame(n); err != nil || g.frame() != n {
			t.Fatal(err)
		}
		g.presentLab(n)
	}
	picture := bytes.Clone(g.pixels)
	g.back = nil // Inject a render error without corrupting the immutable plan.
	g.presentLab(2)
	if g.sound != nil || !g.damaged || !g.paused || !g.failed[1] || g.last != 1 || !bytes.Equal(g.pixels, picture) {
		t.Fatal("did not retain good frame")
	}
	g.togglePause()
	if !g.paused {
		t.Fatal("resumed after damage")
	}
	g.moveWork(-1)
	waitForLoad(t, &g)
	if g.plan != nil || g.damaged || g.id != 0 || g.sound == nil {
		t.Fatal("return to v1", g.status)
	}
}

func TestLabDiscoveryAndTiming(t *testing.T) {
	withLibrary(t)
	dir := t.TempDir()
	path := filepath.Join(dir, "000.lab.txt")
	putPackage(t, path, []byte(strings.Repeat("// padding\n", 500)+strings.Replace(labFixture(t), "64 48", "48 64", 1)))
	p, err := inspectPackage(context.Background(), path, false)
	if err != nil || p.plan != nil || p.name != "000.lab.txt" {
		t.Fatal("long prefix", err)
	}
	b := tinyPackage(t, 'x')
	for i := 0; i < 128; i++ {
		putPackage(t, filepath.Join(dir, fmt.Sprintf("z%03d.rwl", i)), b)
	}
	list, skip, err := scanLibrary(context.Background(), dir, false, nil)
	if err != nil || skip != 1 || len(list) != 128 || list[0].lab {
		t.Fatal("legacy seats")
	}
	pieces = list
	g := player{}
	defer g.closeLibrary()
	g.openPath(path)
	waitForLoad(t, &g)
	if g.id != 128 || g.plan == nil || !pieces[g.id].tall() {
		t.Fatal(g.status)
	}
	defer g.tex.Deallocate()
	g.w, g.h = 1180, 860
	if !g.sideBySide() {
		t.Fatal("portrait")
	}
	g.full = true
	if g.sideBySide() {
		t.Fatal("fullscreen")
	}
	g.full = false
	g.togglePause()
	path2 := filepath.Join(t.TempDir(), "seek.lab.txt")
	putPackage(t, path2, []byte("lab 1\ntitle \"Seek\"\ncanvas 40 40\ntime 11 frames at 11 fps\npaper #000000\nlayer a {\ndisc 1 1 1 #FFFFFF\n}\n"))
	q, err := readPackage(path2)
	if err != nil {
		t.Fatal(err)
	}
	pieces[g.id] = q.piece
	for n := range 11 {
		if err := g.seekFrame(n); err != nil || g.frame() != n {
			t.Fatal(n, err)
		}
		sample := (n*48000 + 10) / 11
		if int(g.since*48000/time.Second) != sample || n == 1 && g.since != 90916667 {
			t.Fatal(n, g.since)
		}
	}
}
