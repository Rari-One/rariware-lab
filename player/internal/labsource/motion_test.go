package labsource

import (
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"fmt"
	"math"
	"os"
	"strings"
	"testing"
)

const boat = `lab 2
title "Swing"
canvas 64 48
time 16 frames at 24 fps
paper #000000
track rotate deg {
0 0
16 360 linear
}
track zoom scale cycle 8 {
0 0.5
4 1.5 smooth
8 0.5 smooth
}
shape hull {
rect -5 -2 12 4
triangle 0 -2 0 -9 6 -2
disc -4 0 2
}
layer ships {
stamp hull 32 24 #FFFFFF alpha 128
}
`

func option(s string) string { return strings.Replace(boat, "alpha 128", "alpha 128 "+s, 1) }

func TestTurnTable(t *testing.T) {
	h := sha256.New()
	for _, v := range quarter {
		binary.Write(h, binary.LittleEndian, v)
	}
	if fmt.Sprintf("%x", h.Sum(nil)) != "7fe98d247609f54a9ccca8544a0094e986cc1e9ce029757e334ba5be98c2bc8a" {
		t.Fatal("table hash")
	}
	for i := range 4096 {
		if sine(i) != int64(math.Round(math.Sin(float64(i)*math.Pi/2048)*(1<<20))) {
			t.Fatal(i)
		}
	}
}

// Build a flat reference frame separately with floating point on small
// inputs, then sample every pixel without scanline clipping or masks.
func motionReference(p *Plan, n int) []byte {
	ref := *p
	ref.list = append([]draw(nil), p.list...)
	for i := range ref.list {
		d := &ref.list[i]
		m := d.motion
		k := math.Round(float64(m.turn.at(n)) * 4096 / 360000)
		s, c := math.Sincos(k * math.Pi / 2048)
		s, c = math.Round(s*1048576)/1048576, math.Round(c*1048576)/1048576
		scale := float64(m.scale.at(n)) / 4096
		move := func(a point) point {
			x, y := float64(a.x), float64(a.y)
			return point{int64(math.Round((x*c - y*s) * scale)), int64(math.Round((x*s + y*c) * scale))}
		}
		d.a = move(d.a)
		if d.k == "disc" {
			d.b.x = int64(math.Round(float64(d.b.x) * scale))
		} else {
			d.b = move(d.b)
			d.c = move(d.c)
		}
		d.shift.x += int64(d.copyIndex) * m.step.x
		d.shift.y += int64(d.copyIndex) * m.step.y
		d.line += 12001 * d.copyIndex
	}
	return oracle(&ref, n)
}

func TestMotion(t *testing.T) {
	base := must(t, boat)
	for _, opt := range []string{"turn 360", "turn -360", "scale 1 turn 0 copies 1 step 1 1"} {
		p := must(t, option(opt))
		if p.peak != base.peak || !bytes.Equal(render(t, base, 0), render(t, p, 0)) {
			t.Fatal(opt)
		}
	}
	p := must(t, option("turn @rotate"))
	for i, pt := range []point{{-5, -2}, {2, -5}, {5, 2}, {-2, 5}} {
		g, _ := p.list[0].at(i*4, &matrix{})
		if g.a != (point{(pt.x + 32) * 256, (pt.y + 24) * 256}) {
			t.Fatal(i, g.a)
		}
	}
	for _, opt := range []string{"turn @rotate", "turn -4", "turn 4", "scale @zoom turn @rotate copies 3 step -5 1"} {
		p := must(t, option(opt))
		for n := range p.n {
			if !bytes.Equal(render(t, p, n), motionReference(p, n)) {
				t.Fatal(opt, n)
			}
		}
	}
	if !bytes.Equal(render(t, p, 0), render(t, base, 0)) {
		t.Fatal("identity seam")
	}
	for _, step := range []int{-7, 0, 9} {
		line := "stamp hull 32 24 #FFFFFF alpha 128"
		expanded := ""
		for i := range 3 {
			expanded += fmt.Sprintf("stamp hull %d 24 #FFFFFF alpha 128 turn 17\n", 32+i*step)
		}
		a := must(t, option(fmt.Sprintf("turn 17 copies 3 step %d 0", step)))
		b := must(t, strings.Replace(boat, line, expanded, 1))
		if a.peak != b.peak || !bytes.Equal(render(t, a, 0), render(t, b, 0)) {
			t.Fatal(step)
		}
		if step == 0 && render(t, a, 0)[(24*64+32)*3] != 224 {
			t.Fatal("overlapping copies")
		}
	}
}

func TestMotionLimits(t *testing.T) {
	for _, s := range []string{"turn 1 scale 1", "scale 0.124", "scale 4.001", "scale -1", "scale @rotate", "turn @zoom", "turn 360.001", "turn -361", "turn 0 turn 0", "turn 1+2", "copies 0 step 0 0", "copies 33 step 0 0", "copies 2 step @zoom 0", "copies 2 step 0", "copies 2", "copies 2 step 0 0 turn 1", "copies 32 step 264 0", "copies 32 step -4096 0", "turn", "scale 9999999999999"} {
		if _, err := Parse(ctx, option(s)); err == nil || !strings.Contains(err.Error(), "line 21 ") {
			t.Fatal(s, err)
		}
	}
	must(t, option("copies 32 step 263 0"))
	for _, part := range []string{"disc 4096 0 4096", "disc 0 0 0.004", "rect 0 0 0.004 1", "triangle 0 0 0.004 0 0 1"} {
		scale := "0.125"
		if strings.Contains(part, "4096") {
			scale = "4"
		}
		s := strings.Replace(option("scale "+scale+" turn -45"), "rect -5 -2 12 4", part, 1)
		s = strings.Replace(s, "alpha 128", "alpha 0", 1)
		if _, err := Parse(ctx, s); err == nil {
			t.Fatal(part)
		}
	}
	for _, n := range []int{1, 32} {
		s := strings.Replace(boat, "rect -5 -2 12 4\ntriangle 0 -2 0 -9 6 -2\ndisc -4 0 2", strings.Repeat("rect 0 0 1 1\n", n), 1)
		s = strings.Replace(s, "stamp hull 32 24 #FFFFFF alpha 128", strings.Repeat("stamp hull -100 -100 #FFFFFF turn 10 copies 32 step 0 0\n", 65), 1)
		if _, err := Parse(ctx, s); err == nil || !strings.Contains(err.Error(), map[int]string{1: "mark count", 32: "expansion"}[n]) {
			t.Fatal(n, err)
		}
	}
	if _, err := Parse(ctx, strings.Replace(scene("stamp s 1 1 #FFFFFF turn 0\n"), "layer art", "shape s {\ndisc 0 0 1\n}\nlayer art", 1)); err == nil {
		t.Fatal("lab 1 accepted a turn")
	}
}
func TestTransformBudget(t *testing.T) {
	// A half-grid tie must round away from zero on both sides.
	m := matrix{scale: 2048, c: 1 << 20}
	if v := m.mapPoint(point{-1, 1}); v != (point{-1, 1}) {
		t.Fatal(v)
	}
	s := strings.Replace(option("turn 90 copies 32 step 0 0"), "rect -5 -2 12 4", "rect -10 -10 20 20", 1)
	if _, err := Parse(ctx, s); err == nil || !strings.Contains(err.Error(), "line 21 stamp x32") {
		t.Fatal(err)
	}
	s = strings.Replace(option("turn 90 copies 32 step 0 0"), "rect -5 -2 12 4", strings.Repeat("rect 0 0 1 1\n", 30), 1)
	s = strings.Replace(s, "time 16", "time 1600", 1)
	s = strings.Replace(s, "16 360", "1600 360", 1)
	if _, err := Parse(ctx, s); err == nil || !strings.Contains(err.Error(), "loop visits") {
		t.Fatal(err)
	}
	// A triangle tip reaches the right limit exactly, then exceeds it
	// by one fixed unit. All samples are offscreen.
	s = strings.Replace(option("copies 2 step 4096 0"), "32 24 #FFFFFF alpha 128", "4089 24 #FFFFFF alpha 0", 1)
	must(t, s)
	if _, err := Parse(ctx, strings.Replace(s, "4089 ", "4089.004 ", 1)); err == nil || !strings.Contains(err.Error(), "transformed bounds") {
		t.Fatal(err)
	}
}

func TestSailAndTower(t *testing.T) {
	b, err := os.ReadFile("../../examples/harbor.lab.txt")
	if err != nil {
		t.Fatal(err)
	}
	p := must(t, string(b))
	for _, n := range []int{0, 48, 96, 144, 192} {
		frame := render(t, p, n)
		i := (190*960 + 229) * 3
		if !bytes.Equal(frame[i:i+3], []byte{24, 35, 56}) {
			t.Fatal("beam through tower", n)
		}
	}
	// At three quarters of a turn only the upward beam covers this sky sample.
	for _, n := range []int{0, 48, 96, 144} {
		frame := render(t, p, n)
		i := (60*960 + 236) * 3
		if bytes.Equal(frame[i:i+3], render(t, p, 0)[i:i+3]) == (n == 144) {
			t.Fatal("unexpected beam", n)
		}
	}
}
