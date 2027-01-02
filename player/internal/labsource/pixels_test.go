package labsource

import (
	"bytes"
	"context"
	"crypto/sha256"
	"fmt"
	"math/rand"
	"strings"
	"testing"
)

// Pixel-major oracle. No scanline bins, clipping, edge helpers or Newton root.
func oracle(p *Plan, n int) []byte {
	out := make([]byte, p.w*p.h*3)
	for y := 0; y < p.h; y++ {
		for x := 0; x < p.w; x++ {
			var total [3]int
			for _, oy := range []int64{64, 192} {
				for _, ox := range []int64{64, 192} {
					c := p.paper
					for i := 1; i < len(p.sky); i++ {
						a, b := p.sky[i-1], p.sky[i]
						if y > b.row {
							continue
						}
						for k := range 3 {
							channel := func(v stop) int {
								if v.tint != nil {
									return int(v.tint[n]>>(16-8*k)) & 255
								}
								return int(v.col[k])
							}
							h := b.row - a.row
							c[k] = byte((2*((b.row-y)*channel(a)+(y-a.row)*channel(b)) + h) / (2 * h))
						}
						break
					}
					last := 0
					for _, d := range p.list {
						if last == d.line {
							continue
						}
						if d.tint != nil {
							for k := range 3 {
								d.col[k] = byte(d.tint[n] >> (16 - 8*k))
							}
						}
						alpha := int64(d.alpha)
						if d.opacity != nil {
							alpha = int64(d.opacity[n])
						}
						u, v := int64(x)*256-d.shift.x, int64(y)*256-d.shift.y
						if d.tx != nil {
							u -= int64(d.tx[n])
						}
						if d.ty != nil {
							v -= int64(d.ty[n])
						}
						X, Y := u+ox, v+oy
						dx, dy := X-d.a.x, Y-d.a.y
						var inside bool
						switch d.k {
						case "halo":
							a, b := u+128-d.a.x, v+128-d.a.y
							r := d.b.x
							dist := a*a + b*b
							if dist >= r*r {
								continue
							}
							low, high := int64(0), r
							for high-low > 1 {
								mid := (low + high) / 2
								if mid*mid <= dist {
									low = mid
								} else {
									high = mid
								}
							}
							for i, k := range d.col {
								add := (2*(r-low)*int64(k) + r) / (2 * r)
								add = (add*alpha*2 + 255) / 510
								c[i] = byte(min(int64(c[i])+add, 255))
							}
						case "disc":
							inside = dx*dx <= d.b.x*d.b.x-dy*dy
						case "rect":
							inside = X >= d.a.x && Y >= d.a.y && X < d.a.x+d.b.x && Y < d.a.y+d.b.y
						case "triangle":
							// Test infinitesimally right and then down to disambiguate boundary ownership.
							side := func(a, b point) bool {
								s := (a.x-X)*(b.y-Y) - (a.y-Y)*(b.x-X)
								if s == 0 {
									s = a.y - b.y
								}
								if s == 0 {
									s = b.x - a.x
								}
								return s > 0
							}
							z := side(d.a, d.b)
							inside = z == side(d.b, d.c) && z == side(d.c, d.a)
						}
						if inside {
							last = d.line
							for k := range c {
								c[k] = byte((2*(alpha*int64(d.col[k])+(255-alpha)*int64(c[k])) + 255) / 510)
							}
						}
					}
					for i, k := range c {
						total[i] += int(k)
					}
				}
			}
			for i, k := range total {
				out[(y*p.w+x)*3+i] = byte((k + 2) / 4)
			}
		}
	}
	return out
}

func render(t *testing.T, p *Plan, n int) []byte {
	t.Helper()
	rgba := make([]byte, p.w*p.h*4)
	e := p.Paint(ctx, n, rgba)
	b := make([]byte, 0, p.w*p.h*3)
	for i := 0; i < len(rgba); i += 4 {
		if rgba[i+3] != 255 {
			t.Fatal("alpha")
		}
		b = append(b, rgba[i:i+3]...)
	}
	if e != nil {
		t.Fatal(e)
	}
	return b
}

func sample(b []byte, x, y int) string { i := 3 * (160*y + x); return fmt.Sprintf("%X", b[i:i+3]) }

func TestPixels(t *testing.T) {
	s := source()
	p := must(t, s)
	checks := []struct {
		n, x, y int
		want    string
	}{{0, 80, 70, "101820"}, {0, 86, 30, "182840"}, {12, 0, 0, "182840"}, {24, 86, 50, "FFE4A0"}, {48, 80, 30, "101820"}, {48, 86, 30, "FFE4A0"}, {48, 100, 30, "383848"}, {48, 110, 30, "182840"}, {72, 86, 50, "FFE4A0"}}
	hashes := [96][32]byte{}
	for n := range 96 {
		// Independent closed form for the frozen trajectory.
		j := min(n, 96-n)
		num := 18048*110592 - 10240*j*j*(144-2*j)
		if int(p.list[0].ty[n]) != (num+55296)/110592 {
			t.Fatal("trajectory", n)
		}
		b := render(t, p, n)
		if !bytes.Equal(b, oracle(p, n)) {
			t.Fatal("reference", n)
		}
		hashes[n] = sha256.Sum256(b)
		for _, a := range checks {
			if a.n == n && sample(b, a.x, a.y) != a.want {
				t.Fatal(a, sample(b, a.x, a.y))
			}
		}
	}
	if hashes[24] != hashes[72] || hashes[0] != sha256.Sum256(render(t, p, 96)) {
		t.Fatal("return")
	}
	for _, n := range rand.New(rand.NewSource(42)).Perm(96) {
		if sha256.Sum256(render(t, p, n)) != hashes[n] {
			t.Fatal(n)
		}
	}
	i, j, k := strings.Index(s, "layer sky"), strings.Index(s, "layer ridge"), strings.Index(s, "follow")
	rev := must(t, s[:i]+s[j:k]+s[i:j]+s[k:])
	b := render(t, rev, 48)
	if sample(b, 80, 30) != "FFE4A0" || !bytes.Equal(b, oracle(rev, 48)) {
		t.Fatal("order")
	}
	c, cancel := context.WithCancel(ctx)
	cancel()
	if e := p.Paint(c, 0, make([]byte, p.w*p.h*4)); e == nil {
		t.Fatal("cancel")
	}
	t.Log("96 sequential brute-force matches, 96 shuffled matches, 9 hand pixels, reordered sky, wrap and cancellation passed")
}

func TestEdges(t *testing.T) {
	for _, body := range []string{"triangle 0 0 8 0 8 8 #FFFFFF\ntriangle 0 0 0 8 8 8 #FF0000\n", "rect -4096 0 4096 1 #FFFFFF\nrect 0.25 0.75 6 4 #001102\nhalo 4 4 4096 #FF0000\nhalo 3 3 2 #FFAA00\ndisc 1.25 1.25 1 #FFFFFF\n"} {
		p := must(t, scene(body))
		if !bytes.Equal(render(t, p, 0), oracle(p, 0)) {
			t.Fatal(body)
		}
	}
}
