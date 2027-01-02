package labsource

type box struct{ x, y, u, v int64 }

func (d draw) at(n int) (prim, box) {
	p := d.prim
	dx, dy := d.shift.x, d.shift.y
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

func (p *Plan) validate(r *parser) {
	_, limit := p.Budget()
	area := int64(p.w * p.h)
	for n := 0; n < p.n; n++ {
		cost, rows := 8*area, int64(0)
		for i, d := range p.list {
			r.ln = d.line
			if i%64 == 0 {
				r.check(r.ctx.Err() == nil, "cancelled")
			}
			_, b := d.at(n)
			r.check(min(b.x, b.y) >= -8192*256 && max(b.u, b.v) <= 8192*256, "transformed bounds")
			b = b.clip(p)
			if b.u <= b.x || b.v <= b.y {
				continue
			}
			w := int64(4)
			if d.k == "halo" {
				w = 16
			}
			rows += b.v - b.y
			cost += w * (b.u - b.x) * (b.v - b.y)
			r.check(rows <= 1000000 && cost <= limit, "paint budget")
		}
		p.peak = max(p.peak, cost)
	}
}
