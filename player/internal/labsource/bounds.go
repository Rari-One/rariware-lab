package labsource

import "fmt"

type box struct{ x, y, u, v int64 }

func (d draw) at(n int, m *matrix) (prim, box) {
	p := d.prim
	dx, dy := d.shift.x, d.shift.y
	if d.motion != nil {
		x, y := m.apply(d, n, &p)
		dx += x
		dy += y
	}
	if d.tx != nil {
		dx += int64(d.tx[n])
	}
	if d.ty != nil {
		dy += int64(d.ty[n])
	}
	p.a.x += dx
	p.a.y += dy
	x, y := p.a.x, p.a.y
	switch p.k {
	case "rect":
		return p, box{x, y, x + p.b.x, y + p.b.y}
	case "triangle":
		p.b.x += dx
		p.b.y += dy
		p.c.x += dx
		p.c.y += dy
		return p, box{min(x, p.b.x, p.c.x), min(y, p.b.y, p.c.y), max(x, p.b.x, p.c.x), max(y, p.b.y, p.c.y)}
	default:
		r := p.b.x
		return p, box{x - r, y - r, x + r, y + r}
	}
}

func (b box) clip(p *Plan) box {
	return box{max(0, b.x>>8), max(0, b.y>>8), min(int64(p.w), (b.u+255)>>8), min(int64(p.h), (b.v+255)>>8)}
}

// Budget returns peak charged work and the tighter of the frame and rate limits.
func (p *Plan) Budget() (peak, limit int64) {
	return p.peak, min(40*int64(p.w*p.h), 40*2073600*24/int64(p.f))
}

const rateLimit = 1990656000
const rowLimit = 1000000

type contribution struct {
	line   int
	kind   string
	amount int64
}
type ranking [2]contribution

// Source order breaks ties. All parts of a stamp share its call line.
func (a *ranking) add(c contribution) {
	if c.amount > a[0].amount {
		a[1], a[0] = a[0], c
	} else if c.amount > a[1].amount {
		a[1] = c
	}
}
func (a ranking) String() string {
	s := ""
	for _, c := range a {
		if c.amount > 0 {
			s += fmt.Sprintf(" [line %d %s %d]", c.line, c.kind, c.amount)
		}
	}
	return s
}

type frameCost struct {
	fixed, work, rows int64
	largest, tallest  ranking
}

func (c frameCost) check(n int, area, fps int64) {
	w := c.fixed + c.work
	if w <= 40*area && w*fps <= rateLimit && c.rows <= rowLimit {
		return
	}
	msg := fmt.Sprintf("paint budget frame %d (cumulative)", n)
	if w > 40*area {
		msg += fmt.Sprintf(" frame work %d/%d units", w, 40*area)
	}
	if w*fps > rateLimit {
		msg += fmt.Sprintf(" rate %d/%d units/s (max %d/frame)", w*fps, int64(rateLimit), rateLimit/fps)
	}
	if w > 40*area || w*fps > rateLimit {
		msg += fmt.Sprintf(" fixed %d, largest work%s", c.fixed, c.largest)
	}
	if c.rows > rowLimit {
		msg += fmt.Sprintf(" rows %d/%d visits, largest rows%s", c.rows, rowLimit, c.tallest)
	}
	panic(fault{msg: msg})
}

func (p *Plan) validate(r *parser) {
	area := int64(p.w * p.h)
	for n := 0; n < p.n; n++ {
		var mat matrix
		c := frameCost{fixed: 8 * area}
		if len(p.sky) > 0 {
			c.fixed += 24 * int64(p.h)
		}
		for i := 0; i < len(p.list); {
			start := i
			line := p.list[i].line
			r.ln = line
			var work, rows int64
			for i < len(p.list) && p.list[i].line == line {
				d := p.list[i]
				if i%64 == 0 {
					r.check(r.ctx.Err() == nil, "cancelled")
				}
				i++
				if p.second {
					// Both offset and track are at most 2^20 fixed units.
					if d.tx != nil {
						v := d.shift.x + int64(d.tx[n])
						r.check(v >= -4096*256 && v <= 4096*256, "x offset range")
					}
					if d.ty != nil {
						v := d.shift.y + int64(d.ty[n])
						r.check(v >= -4096*256 && v <= 4096*256, "y offset range")
					}
					work += 64
				}
				g, b := d.at(n, &mat)
				r.check(min(b.x, b.y) >= -8192*256 && max(b.u, b.v) <= 8192*256, "transformed bounds")
				if d.motion != nil {
					if g.k == "disc" {
						r.check(g.b.x > 0, "collapsed disc")
					}
					if g.k == "triangle" {
						before, after := cross(d.a, d.b, d.c), cross(g.a, g.b, g.c)
						r.check(after != 0 && (after > 0) == (before > 0), "collapsed or inverted triangle")
					}
				}
				b = b.clip(p)
				if b.u <= b.x || b.v <= b.y {
					continue
				}
				w := int64(4)
				if d.k == "halo" {
					w = 16
				}
				if p.second {
					work += 8 * (b.v - b.y)
					if d.opacity != nil || d.alpha < 255 {
						w = 12
						if d.stamp || d.k == "halo" {
							w = 20
						}
					}
				}
				rows += b.v - b.y
				work += w * (b.u - b.x) * (b.v - b.y)
			}
			kind := p.list[start].k
			if p.list[start].stamp {
				kind = "stamp"
				if m := p.list[start].motion; m != nil && m.copies > 1 {
					kind = m.label
				}
			}
			c.work += work
			c.rows += rows
			c.largest.add(contribution{line, kind, work})
			c.tallest.add(contribution{line, kind, rows})
		}
		c.check(n, area, int64(p.f))
		p.peak = max(p.peak, c.fixed+c.work)
	}
}
