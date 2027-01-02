package labsource

import "strings"

func pack(c rgb) int32   { return int32(c[0])<<16 | int32(c[1])<<8 | int32(c[2]) }
func unpack(v int32) rgb { return rgb{byte(v >> 16), byte(v >> 8), byte(v)} }
func mix(a, b rgb, p, q int64) rgb {
	for i, v := range a {
		a[i] = byte(round((q-p)*int64(v)+p*int64(b[i]), q))
	}
	return a
}
func (r *parser) value(kind, s string) int64 {
	switch kind {
	case "scale", "deg":
		return r.numeric(s, kind)
	case "rgb":
		return int64(pack(r.color(s)))
	case "alpha":
		v := r.u(s)
		r.check(v <= 255, "alpha range")
		return int64(v)
	default:
		return r.num(s)
	}
}
func (r *parser) ref(s, kind string) []int32 {
	r.check(r.kinds[s[1:]] == kind, "expected earlier "+kind+" track")
	return r.tracks[s[1:]]
}
func (r *parser) paint(s string) (rgb, []int32) {
	if r.second && strings.HasPrefix(s, "@") {
		return rgb{}, r.ref(s, "rgb")
	}
	return r.color(s), nil
}

type stop struct {
	row  int
	col  rgb
	tint []int32
}

func (r *parser) readSky(p *Plan) {
	r.arity(2)
	r.check(r.t[1] == "{" && p.h >= 2, "sky needs two rows")
	r.next()
	last := -1
	for !r.is("}") {
		r.arity(2)
		y := r.u(r.t[0])
		r.check(y > last && y < p.h && len(p.sky) < 4 && (last >= 0 || y == 0), "sky rows must increase from zero, up to four stops")
		c, t := r.paint(r.t[1])
		p.sky = append(p.sky, stop{y, c, t})
		last = y
		r.next()
	}
	r.arity(1)
	r.check(last == p.h-1, "sky must reach last row")
	r.next()
}
func (p *Plan) background(n, y int) rgb {
	if len(p.sky) == 0 {
		return p.paper
	}
	a := p.sky[0]
	for _, b := range p.sky[1:] {
		if y <= b.row {
			if a.tint != nil {
				a.col = unpack(a.tint[n])
			}
			if b.tint != nil {
				b.col = unpack(b.tint[n])
			}
			return mix(a.col, b.col, int64(y-a.row), int64(b.row-a.row))
		}
		a = b
	}
	return a.col
}
