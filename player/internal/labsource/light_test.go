package labsource

import (
	"bytes"
	"strings"
	"testing"
)

const lit = `lab 2
title "Eclipse"
canvas 48 36
time 12 frames at 24 fps
paper #000011
track tint rgb cycle 6 {
0 #FF0080
3 #007F00 linear
6 #FF0080 smooth
}
track veil alpha {
0 0
4 255 linear
8 128 hold
12 0 smooth
}
track pos px cycle 4 {
0 -2
2 23.75 smooth
4 -2 linear
}
sky {
0 @tint
13 #102050
35 #112233
}
shape mist {
disc 0 0 3
rect -2 -1 6 4
triangle 2 3 1 -4 -4 0
}
layer air {
halo @pos+3 8 5 @tint alpha @veil
stamp mist @pos-0.5 8 #FFFFFF alpha @veil
stamp mist @pos+1 8 @tint alpha 99
triangle 4 3 8 10 8 2 #FF0000 alpha 67
disc 3 8 1 #010203
}
`

func TestLight(t *testing.T) {
	p := must(t, lit)
	for _, n := range []int{11, 2, 1, 6, 3, 4, 0, 8, 7, 5, 9, 10, 12} {
		if !bytes.Equal(render(t, p, n), oracle(p, n%12)) {
			t.Fatal("sample mismatch", n)
		}
	}
	if p.background(1, 0) != (rgb{170, 42, 85}) || p.background(6, 0) != (rgb{255, 0, 128}) || p.list[0].opacity[8] != 128 || p.list[0].tx[1] != 2784 {
		t.Fatal("track rounding")
	}
}
func TestUnion(t *testing.T) {
	s := `lab 2
title "Cloud"
canvas 16 16
time 1 frames at 1 fps
paper #000000
shape pair {
rect 0 0 2 2
disc 1 1 1
}
layer art {
stamp pair 0 0 #FFFFFF alpha 128
stamp pair 1 0 #FFFFFF alpha 128
}
`
	p := must(t, s)
	b := render(t, p, 0)
	if b[0] != 128 || b[3] != 192 || b[6] != 128 || b[9] != 0 {
		t.Fatal(b[:12])
	}
	// Four 2x2 boxes, two rows each and four primitive charges.
	if p.peak != 8*256+4*(64+16+4*20) {
		t.Fatal(p.peak)
	}
}
func TestLightReject(t *testing.T) {
	for _, pair := range [][2]string{
		{"lab 2", "lab 1"}, {"lab 2", "lab 3"}, {"cycle 6", "cycle 0"}, {"cycle 6", "cycle 5"}, {"cycle 6", "cycle 12"}, {"cycle 6", "cycle 6 cycle 6"},
		{"@tint", "@pos"}, {"@veil", "@tint"}, {"@pos+3", "@veil+3"}, {"@pos+3", "@pos+4096"}, {"@pos+3", "@pos-4096"}, {"@pos+3", "@pos+0.001"}, {"@pos+3", "@pos+1-2"}, {"@pos+3", "@pos--2"}, {"@pos+3", "@pos+@pos"}, {"@pos+3", "@pos +3"}, {"@pos+3", "@pos+01"},
		{"0 @tint", "1 @tint"}, {"13 #", "0 #"}, {"35 #", "34 #"}, {"13 #", "1 #000000\n2 #111111\n13 #"}, {"alpha 99", "alpha 256"}, {"alpha 99", "alpha 1 alpha 1"}, {"255 linear", "-1 linear"}, {"@pos-0.5", "@pos+4096"}, {"5 @tint", "@pos @tint"}, {"layer air", "layer sky"},
	} {
		s := strings.Replace(lit, pair[0], pair[1], 1)
		if _, err := Parse(ctx, s); err == nil || s == lit {
			t.Fatal(pair)
		}
	}
	// Version one keeps its namespace and refuses suffixes.
	must(t, source())
	if _, err := Parse(ctx, strings.Replace(source(), "@rise", "@rise+1", 1)); err == nil {
		t.Fatal("legacy suffix")
	}
}

func TestLightBoundaries(t *testing.T) {
	// Varying sky stops, a fractional negative offset, and a
	// partly clipped stamp exercise the same paths as a wider scene.
	for _, change := range [][2]string{{"@pos+3", "@pos-1.125"}, {"@pos-0.5", "@pos-4094"}, {"@pos+3", "@pos+4072.25"}, {"13 #102050", "1 #FFFFFF\n13 #102050"}, {"alpha @veil", "alpha 0"}} {
		p := must(t, strings.ReplaceAll(lit, change[0], change[1]))
		for n := range p.n {
			if !bytes.Equal(render(t, p, n), oracle(p, n)) {
				t.Fatal(change, n)
			}
		}
	}
	for _, x := range []string{"@pos+4072.254", "@pos-4094.004"} {
		if _, err := Parse(ctx, strings.Replace(lit, "@pos+3", x, 1)); err == nil {
			t.Fatal(x)
		}
	}
	for _, part := range []string{"rect 4096 0 4096 1", "disc 4096 0 4096"} {
		s := strings.Replace(lit, "disc 0 0 3", part, 1)
		s = strings.Replace(s, "@pos-0.5", "4096", 1)
		if _, err := Parse(ctx, s); err == nil || !strings.Contains(err.Error(), "transformed bounds") {
			t.Fatal(part, err)
		}
	}
	p := must(t, lit)
	if e := p.Paint(&deadline{ctx, 6}, 1, make([]byte, p.w*p.h*4)); e == nil {
		t.Fatal("cancellation")
	}
}
