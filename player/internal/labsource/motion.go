package labsource

import (
	"strconv"
	"strings"
)

// Scale uses Q12, angle uses millidegrees. Both interpolate before binning.
type parameter struct {
	value int64
	track []int32
}

func (p parameter) at(n int) int64 {
	if p.track != nil {
		return int64(p.track[n])
	}
	return p.value
}
func (r *parser) parameter(kind, s string) parameter {
	if strings.HasPrefix(s, "@") {
		return parameter{track: r.ref(s, kind)}
	}
	return parameter{value: r.value(kind, s)}
}

type motion struct {
	label       string
	scale, turn parameter
	step        point
	copies      int
}

// The suffix belongs only to lab 2 stamps. Keywords are positional so
// existing authors can keep using names such as "turn" for a track.
func (r *parser) options(i int) *motion {
	if i == len(r.t) {
		return nil
	}
	m := motion{scale: parameter{value: 4096}, copies: 1}
	take := func(k string) bool {
		if i == len(r.t) || r.t[i] != k {
			return false
		}
		i++
		r.check(i < len(r.t), "missing "+k+" value")
		return true
	}
	if take("scale") {
		m.scale = r.parameter("scale", r.t[i])
		i++
	}
	if take("turn") {
		m.turn = r.parameter("deg", r.t[i])
		i++
	}
	if take("copies") {
		r.arity(i + 4)
		m.copies = r.u(r.t[i])
		r.check(m.copies >= 1 && m.copies <= 32 && r.t[i+1] == "step", "expected copies 1..32 step dx dy")
		m.label = "stamp x" + strconv.Itoa(m.copies)
		m.step = point{r.num(r.t[i+2]), r.num(r.t[i+3])}
		i += 4
	}
	r.arity(i)
	if m.copies == 1 && !m.transforms() {
		return nil
	}
	return &m
}
func (m *motion) transforms() bool {
	return m != nil && (m.scale.track != nil || m.turn.track != nil || m.scale.value != 4096 || m.turn.value%360000 != 0)
}

func (r *parser) expand(pl *Plan, d draw, parts []prim) {
	count := 1
	if d.motion != nil {
		count = d.motion.copies
	}
	r.marks += count - 1
	r.check(r.marks <= 2048, "expanded mark count")
	split := d.motion.transforms()
	size := len(parts)
	if split {
		for _, g := range parts {
			if g.k == "rect" {
				size++
			}
		}
	}
	// At most 64 lowered parts and 32 copies. Reserve against both
	// visit limits before appending even if the entire stamp is hidden.
	total := len(pl.list) + count*size
	r.check(total <= 4096 && total*pl.n <= 2000000, "stamp expansion or loop visits")
	col := d.col
	emit := func(g prim) { d.prim = g; d.col = col; pl.list = append(pl.list, d) }
	for i := range count {
		d.copyIndex = i
		for _, g := range parts {
			if !split || g.k != "rect" {
				emit(g)
				continue
			}
			a := g.a
			c := point{a.x + g.b.x, a.y + g.b.y}
			emit(prim{k: "triangle", a: a, b: point{c.x, a.y}, c: c})
			emit(prim{k: "triangle", a: a, b: c, c: point{a.x, c.y}})
		}
	}
}

func sine(i int) int64 {
	i &= 4095
	j := i & 1023
	if i&1024 != 0 {
		j = 1024 - j
	}
	v := int64(quarter[j])
	if i&2048 != 0 {
		return -v
	}
	return v
}

// Frame-local. All contiguous copies share one quantized transform.
type matrix struct {
	source      *motion
	scale, c, s int64
}

func (m *matrix) apply(d draw, n int, p *prim) (int64, int64) {
	a := d.motion
	if m.source != a {
		m.source = a
		j := int(round(a.turn.at(n)*4096, 360000))
		m.c, m.s, m.scale = sine(j+1024), sine(j), a.scale.at(n)
	}
	if m.c != 1<<20 || m.scale != 4096 {
		p.a = m.mapPoint(p.a)
		if p.k == "disc" {
			p.b.x = round(p.b.x*m.scale, 4096)
		} else {
			p.b = m.mapPoint(p.b)
			p.c = m.mapPoint(p.c)
		}
	}
	// Step is literal and applied in world axes after rotation. Its
	// magnitude per axis is bounded by 31 * 4096 * 256.
	return int64(d.copyIndex) * a.step.x, int64(d.copyIndex) * a.step.y
}

func (m *matrix) mapPoint(v point) point {
	// Parser limits imply |local| <= 2^21 including rectangle corners,
	// Q20 coefficients <= 2^20 and scale <= 2^14. Numerators fit in
	// 2^56 including both terms. Round once, ties away from zero.
	return point{round((m.c*v.x-m.s*v.y)*m.scale, 1<<32), round((m.s*v.x+m.c*v.y)*m.scale, 1<<32)}
}
