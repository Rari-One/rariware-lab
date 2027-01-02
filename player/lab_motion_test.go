package main

import (
	"bytes"
	"context"
	"path/filepath"
	"testing"
	"time"
)

func TestMotionSwitch(t *testing.T) {
	withLibrary(t)
	_, ogg := recordings(t)
	dir := t.TempDir()
	src, track, dst := filepath.Join(dir, "h.lab.txt"), filepath.Join(dir, "a.ogg"), filepath.Join(dir, "h.labp")
	putPackage(t, track, ogg)
	text := `lab 2
title "Turning"
canvas 960 540
time 3 frames at 30 fps
paper #000000
track spin deg {
0 0
3 360 linear
}
shape bar {
rect 0 -2 90 4
}
layer a {
stamp bar 120 200 #FFFFFF turn @spin copies 3 step 120 0
}
follow 0 a
`
	putPackage(t, src, []byte(text))
	if err := packSource(src, track, dst); err != nil {
		t.Fatal(err)
	}
	g := player{}
	defer func() {
		g.closeLibrary()
		g.stopTrack()
		if g.tex != nil {
			g.tex.Deallocate()
		}
	}()
	g.openPath(dst)
	waitForLoad(t, &g)
	if g.plan == nil || g.sound == nil {
		t.Fatal(g.status)
	}
	g.presentLab(0)
	old, tex := g.sound, g.tex
	putPackage(t, src, bytes.Replace([]byte(text), []byte("120 0\n}"), []byte("4096 0\n}"), 1))
	g.openPath(src)
	waitForLoad(t, &g)
	if g.sound != old || tex != g.tex {
		t.Fatal("invalid transform replaced active work")
	}
	g.togglePause()
	for _, n := range []int{2, 0, 1, 0} {
		if err := g.seekFrame(n); err != nil || g.frame() != n || int(g.since*48000/time.Second) != 1600*n {
			t.Fatal(n, err)
		}
		g.presentLab(n)
		want := make([]byte, len(g.pixels))
		if g.plan.Paint(context.Background(), n, want) != nil || !bytes.Equal(want, g.pixels) || g.activeMarker() == nil {
			t.Fatal(n)
		}
	}
	g.togglePause()
	g.presentLab(0)
	g.openPath("examples/harbor.lab.txt")
	g.openPath(dst)
	waitForLoad(t, &g)
	if g.sound == nil || g.sound == old || g.last != 0 || g.done != nil {
		t.Fatal("stale work", g.status)
	}
}
