package main

import (
	"bytes"
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestLightClockAndLayout(t *testing.T) {
	for _, vertical := range []bool{false, true} {
		t.Run(map[bool]string{false: "landscape", true: "portrait"}[vertical], func(t *testing.T) {
			withLibrary(t)
			dir := t.TempDir()
			src, track, dst := filepath.Join(dir, "study.lab.txt"), filepath.Join(dir, "study.pcm"), filepath.Join(dir, "study.labp")
			b, err := os.ReadFile("examples/saltglass.lab.txt")
			if err != nil {
				t.Fatal(err)
			}
			w, h := 960, 540
			if vertical {
				w, h = h, w
				b = []byte(strings.NewReplacer("canvas 960 540", "canvas 540 960", "539 #", "959 #").Replace(string(b)))
			}
			putPackage(t, src, b)
			putPackage(t, track, make([]byte, 192000*4))
			if err = packSource(src, track, dst); err != nil {
				t.Fatal(err)
			}
			meta, err := inspectPackage(context.Background(), dst, false)
			if err != nil || meta.tall() != vertical || meta.plan != nil || meta.pcm != nil || meta.first != nil {
				t.Fatal("metadata", err)
			}
			g := player{w: 1280, h: 900}
			defer func() {
				g.closeLibrary()
				g.stopTrack()
				if g.tex != nil {
					g.tex.Deallocate()
				}
			}()
			g.openPath(dst)
			waitForLoad(t, &g)
			if g.plan == nil || g.sound == nil || g.sideBySide() != vertical {
				t.Fatal(g.status)
			}
			g.togglePause()
			first := bytes.Clone(g.pixels)
			for _, n := range []int{0, 48, 24, 95, 72, 0} {
				if err = g.seekFrame(n); err != nil || g.frame() != n || int(g.since*48000/time.Second) != 2000*n {
					t.Fatal(n, err, g.since)
				}
				g.presentLab(n)
				m := g.activeMarker()
				if m == nil || m.Frame != n/24*24 {
					t.Fatal(n, m)
				}
				for range 3 {
					g.cycleLayout()
					x, y := pieces[g.id].native()
					if x != w || y != h || pieces[g.id].tall() != vertical || g.frame() != n {
						t.Fatal("layout changed content")
					}
				}
			}
			g.since = 4 * time.Second
			g.presentLab(g.frame())
			if g.frame() != 0 || !bytes.Equal(first, g.pixels) || g.activeMarker().Frame != 0 {
				t.Fatal("wrap")
			}
			g.togglePause()
			if g.paused {
				t.Fatal("resume")
			}
		})
	}
}

func TestLightOggSwitch(t *testing.T) {
	withLibrary(t)
	_, ogg := recordings(t)
	dir := t.TempDir()
	g := player{}
	defer func() {
		g.closeLibrary()
		g.stopTrack()
		if g.tex != nil {
			g.tex.Deallocate()
		}
	}()
	legacy := v1Sound(t, "ogg", ogg)
	g.openPath(legacy)
	waitForLoad(t, &g)
	old, tex, start := g.sound, g.tex, g.start
	src, track, dst := filepath.Join(dir, "study.lab.txt"), filepath.Join(dir, "study.ogg"), filepath.Join(dir, "study.labp")
	putPackage(t, track, ogg)
	text := "lab 2\ntitle \"Bell\"\ncanvas 960 540\ntime 3 frames at 30 fps\npaper #000000\ntrack lamp alpha {\n0 0\n1 255 hold\n3 0 hold\n}\nlayer light {\n"
	putPackage(t, src, []byte(text+strings.Repeat("rect 0 0 960 540 #FFFFFF alpha @lamp\n", 3)+"}\n"))
	g.openPath(src)
	waitForLoad(t, &g)
	if old == nil || g.sound != old || g.tex != tex || g.start != start || g.paused {
		t.Fatal("budget rejection interrupted playback")
	}
	putPackage(t, src, []byte(text+"disc 480 270 8 #FFFFFF alpha @lamp\n}\nfollow 0 light\n"))
	if err := packSource(src, track, dst); err != nil {
		t.Fatal(err)
	}
	g.openPath(dst)
	waitForLoad(t, &g)
	if g.plan == nil || g.sound == nil || g.sound == old {
		t.Fatal(g.status)
	}
	g.togglePause()
	for _, n := range []int{0, 1, 2, 0} {
		if err := g.seekFrame(n); err != nil || g.frame() != n || int(g.since*48000/time.Second) != 1600*n {
			t.Fatal(n, err)
		}
		g.presentLab(n)
		if (g.pixels[(270*960+480)*4] == 255) != (n > 0) {
			t.Fatal("key", n)
		}
	}
}
