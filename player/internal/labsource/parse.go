// Package labsource parses and paints the experimental declarative Lab language.
package labsource

import (
	"context"
	"fmt"
	"regexp"
	"strconv"
	"strings"
	"unicode"
	"unicode/utf8"
)

type rgb [3]byte
type span struct{ lo, hi int }

type cue struct {
	n int
	span
}

type point struct{ x, y int64 }

type prim struct {
	k       string
	a, b, c point
	col     rgb
}

type draw struct {
	motion        *motion
	copyIndex     int
	tint, opacity []int32
	alpha         byte
	stamp         bool
	prim
	tx, ty []int32
	shift  point
	line   int
}

// Plan holds immutable geometry and prevalidated, frame-indexed coordinates.
type Plan struct {
	second     bool
	sky        []stop
	w, h, n, f int
	title      string
	paper      rgb
	list       []draw
	cues       []cue
	peak       int64
}

type fault struct {
	line, col int
	msg       string
}

func (e fault) Error() string {
	if e.line == 0 {
		return e.msg
	}
	return fmt.Sprintf("line %d byte %d: %s", e.line, e.col, e.msg)
}

type parser struct {
	marks             int
	second            bool
	kinds             map[string]string
	ctx               context.Context
	rest              string
	ln, start, tokens int
	t                 []string
	raw               string
	tracks            map[string][]int32
	shapes            map[string][]prim
	layers            map[string]span
	names             map[string]bool
}

// Only a syntax fault is recovered by compile. Unexpected panics propagate.
func (r *parser) check(b bool, msg string) {
	if !b {
		panic(fault{max(1, r.ln), max(1, r.start), msg})
	}
}

func (r *parser) next() {
	r.t = nil
	for r.rest != "" {
		r.ln++
		r.start = 1
		if err := r.ctx.Err(); err != nil {
			panic(fault{r.ln, 1, err.Error()})
		}
		line, tail, nl := strings.Cut(r.rest, "\n")
		r.rest = tail
		if nl {
			line = strings.TrimSuffix(line, "\r")
		}
		r.check(r.ln <= 12000 && len(line) <= 512 && utf8.ValidString(line), "line count, length or UTF-8")
		for _, c := range line {
			r.check(!unicode.IsControl(c) && !unicode.Is(unicode.Cf, c), "control or format character")
		}
		r.start = 1 + len(line) - len(strings.TrimLeft(line, " "))
		r.raw = strings.Trim(line, " ")
		if r.raw == "" || strings.HasPrefix(r.raw, "//") {
			continue
		}
		if strings.HasPrefix(r.raw, "title ") {
			r.t = []string{"title", strings.TrimLeft(r.raw[6:], " ")}
		} else {
			for _, c := range r.raw {
				r.check(c < 128, "non-ASCII token")
			}
			r.t = strings.Fields(r.raw)
		}
		r.tokens += len(r.t)
		r.check(r.tokens <= 65536, "token budget")
		return
	}
}

func (r *parser) is(s string) bool { return len(r.t) > 0 && r.t[0] == s }

// Stop at one fault. Only quote a short prefix of an untrusted token.
func (r *parser) unexpected(i int, reason string) {
	rest := r.raw
	for _, word := range r.t[:i] {
		rest = strings.TrimLeft(rest[len(word):], " ")
	}
	token := r.t[i]
	if len(token) > 24 {
		token = token[:24] + "..."
	}
	panic(fault{r.ln, r.start + len(r.raw) - len(rest), fmt.Sprintf("%s at token %d (%q)", reason, i+1, token)})
}
func (r *parser) arity(n int) {
	if len(r.t) > n {
		r.unexpected(n, "unexpected input")
	}
	if len(r.t) < n {
		r.check(false, fmt.Sprintf("expected %d tokens, got %d", n, len(r.t)))
	}
}

func (r *parser) u(s string) int {
	r.check(len(s) > 0 && len(s) <= 5 && (len(s) == 1 || s[0] != '0'), "unsigned integer")
	v := 0
	for _, b := range s {
		r.check(b >= '0' && b <= '9', "decimal digits")
		v = v*10 + int(b-'0')
	}
	return v
}

func round(a, b int64) int64 {
	if a < 0 {
		return -((-a + b/2) / b)
	}
	return (a + b/2) / b
}

func (r *parser) num(s string) int64 { return r.numeric(s, "px") }
func (r *parser) numeric(s, kind string) int64 {
	neg := strings.HasPrefix(s, "-")
	a, b, ok := strings.Cut(strings.TrimPrefix(s, "-"), ".")
	v, d := int64(r.u(a)), int64(1)
	if ok {
		r.check(len(b) > 0 && len(b) <= 3, "fraction")
		for _, c := range b {
			r.check(c >= '0' && c <= '9', "fraction digits")
			v = v*10 + int64(c-'0')
			d *= 10
		}
	}
	r.check(v <= 4096*d && (!neg || v > 0), "coordinate range or negative zero")
	if neg {
		v = -v
	}
	switch kind {
	case "scale":
		r.check(v*8 >= d && v <= 4*d, "scale range 0.125 to 4")
		return round(v*4096, d)
	case "deg":
		r.check(v >= -360*d && v <= 360*d, "turn range -360 to 360")
		return v * 1000 / d
	}
	return round(v*256, d)
}

func (r *parser) color(s string) rgb {
	r.check(len(s) == 7 && s[0] == '#', "RGB literal")
	for _, c := range s[1:] {
		r.check(strings.ContainsRune("0123456789ABCDEF", c), "uppercase RGB")
	}
	v, _ := strconv.ParseUint(s[1:], 16, 24)
	return rgb{byte(v >> 16), byte(v >> 8), byte(v)}
}

var idRE = regexp.MustCompile("^[a-z][a-z0-9_]{0,30}$")

func (r *parser) decl() string {
	n := r.t[1]
	if r.second {
		r.check(!strings.Contains(" rgb alpha cycle sky ", " "+n+" "), "reserved name")
	}
	r.check(idRE.MatchString(n) && !strings.Contains(" lab title canvas time frames at fps paper track px hold linear smooth shape layer follow rect disc triangle halo stamp ", " "+n+" ") && !r.names[n] && r.t[len(r.t)-1] == "{", "invalid declaration or duplicate")
	r.names[n] = true
	return n
}

func (r *parser) coord(s string) (int64, []int32) {
	if strings.HasPrefix(s, "@") {
		name := s[1:]
		var offset int64
		if i := strings.IndexAny(name, "+-"); r.second && i >= 0 {
			offset = r.num(name[i+1:])
			r.check(offset > 0, "positive offset magnitude")
			if name[i] == '-' {
				offset = -offset
			}
			name = name[:i]
		}
		r.check(r.kinds[name] == "px", "expected earlier px track")
		return offset, r.tracks[name]
	}
	return r.num(s), nil
}

func (r *parser) track(n, period int, kind string) []int32 {
	out := make([]int32, n)
	r.next()
	r.arity(2)
	r.check(r.t[0] == "0", "initial key")
	a, A := 0, r.value(kind, r.t[1])
	r.next()
	for count := 1; !r.is("}"); count++ {
		r.arity(3)
		b, B := r.u(r.t[0]), r.value(kind, r.t[1])
		r.check(count < 64 && b > a && b <= period, "key range or order")
		h := int64(b - a)
		// h <= 1800, |A|,|B| <= 2^20. Scalar weighted sum < 2^53. RGB is mixed per byte.
		for j := a; j < b; j++ {
			d := int64(j - a)
			p, q := d, h
			switch r.t[2] {
			case "hold":
				p = 0
			case "linear":
			case "smooth":
				p = d * d * (3*h - 2*d)
				q = h * h * h
			default:
				r.check(false, "key mode")
			}
			if kind == "rgb" {
				out[j] = pack(mix(unpack(int32(A)), unpack(int32(B)), p, q))
			} else {
				out[j] = int32(round((q-p)*A+p*B, q))
			}
		}
		a, A = b, B
		r.next()
	}
	r.arity(1)
	if !r.second {
		r.check(a == period, "last key must equal frame count")
	} else {
		r.check(a == period, "last key must equal period or frame count")
	}
	for j := period; j < n; j++ {
		out[j] = out[j-period]
	}
	return out
}

func cross(a, b, c point) int64 { return (b.x-a.x)*(c.y-a.y) - (b.y-a.y)*(c.x-a.x) }

func (r *parser) mark(local bool, pl *Plan) prim {
	t := r.t
	r.check(len(t) > 0, "missing mark")
	k := t[0]
	size := map[string]int{"disc": 4, "halo": 4, "triangle": 7, "rect": 5, "stamp": 4}[k]
	r.check(size != 0 && (!local || k != "halo" && k != "stamp"), "unsupported primitive")
	var d draw
	d.k = k
	d.line = r.ln
	if local {
		r.arity(size)
	} else {
		d.alpha = 255
		end := size + 1
		if len(t) > size+1 && !strings.HasPrefix(t[size], "#") && !(r.second && strings.HasPrefix(t[size], "@")) {
			r.unexpected(size, "expected color")
		}
		if r.second && len(t) > size+1 && t[size+1] == "alpha" {
			end += 2
			if len(t) < end {
				r.arity(end)
			}

			a := t[size+2]
			if strings.HasPrefix(a, "@") {
				d.opacity = r.ref(a, "alpha")
			} else {
				d.alpha = byte(r.value("alpha", a))
			}
		}
		if k == "stamp" && r.second && len(t) >= end {
			d.motion = r.options(end)
		} else {
			r.arity(end)
		}
		d.col, d.tint = r.paint(t[size])
	}
	xy := func(i int) point { return point{r.num(t[i]), r.num(t[i+1])} }
	switch k {
	case "stamp":
		d.stamp = true
		parts, ok := r.shapes[t[1]]
		r.check(ok, "expected earlier shape")
		d.shift.x, d.tx = r.coord(t[2])
		d.shift.y, d.ty = r.coord(t[3])
		r.expand(pl, d, parts)
		return prim{}
	case "rect":
		d.a = xy(1)
		d.b = xy(3)
		r.check(d.b.x > 0 && d.b.y > 0, "positive dimensions")
	case "triangle":
		d.a = xy(1)
		d.b = xy(3)
		d.c = xy(5)
		r.check(cross(d.a, d.b, d.c) != 0, "zero area")
	default:
		if local {
			d.a = xy(1)
		} else {
			d.a.x, d.tx = r.coord(t[1])
			d.a.y, d.ty = r.coord(t[2])
			// Keep offsets in the same checked translation as stamp offsets.
			if d.tx != nil {
				d.shift.x, d.a.x = d.a.x, 0
			}
			if d.ty != nil {
				d.shift.y, d.a.y = d.a.y, 0
			}
		}
		d.b.x = r.num(t[3])
		r.check(d.b.x > 0, "positive radius")
	}
	if !local {
		r.check(len(pl.list) < 4096, "primitive budget")
		pl.list = append(pl.list, d)
	}
	return d.prim
}

func compile(ctx context.Context, src string, header bool) (result *Plan, err error) {
	defer func() {
		if v := recover(); v != nil {
			if e, ok := v.(fault); ok {
				result = nil
				err = e
			} else {
				panic(v)
			}
		}
	}()
	r := parser{ctx: ctx, rest: src, tracks: map[string][]int32{}, shapes: map[string][]prim{}, layers: map[string]span{}, names: map[string]bool{}}
	r.check(len(src) <= 256<<10, "source size")
	r.next()
	r.arity(2)
	r.second = r.t[1] == "2"
	r.check(r.is("lab") && (r.second || r.t[1] == "1"), "version")
	r.kinds = make(map[string]string)
	p := &Plan{second: r.second}
	r.next()
	r.arity(2)
	s := r.t[1]
	r.check(r.is("title") && len(s) >= 3 && len(s) <= 82 && s[0] == '"' && s[len(s)-1] == '"', "title")
	p.title = s[1 : len(s)-1]
	r.check(strings.TrimSpace(p.title) != "" && !strings.Contains(p.title, "\""), "title text")
	r.next()
	r.arity(3)
	p.w = r.u(r.t[1])
	p.h = r.u(r.t[2])
	r.check(r.is("canvas") && min(p.w, p.h) > 0 && max(p.w, p.h) <= 1920 && p.w*p.h <= 2073600, "canvas")
	r.next()
	r.arity(6)
	p.n = r.u(r.t[1])
	p.f = r.u(r.t[4])
	r.check(r.is("time") && r.t[2] == "frames" && r.t[3] == "at" && r.t[5] == "fps" && p.n > 0 && p.n <= 1800 && p.f > 0 && p.f <= 30 && int64(p.w)*int64(p.h)*3*int64(p.n) <= 2<<30, "timeline")
	r.next()
	r.arity(2)
	r.check(r.is("paper"), "paper")
	p.paper = r.color(r.t[1])
	if header {
		return p, nil
	}
	r.next()
	for r.is("track") {
		period := p.n
		if r.second && len(r.t) == 6 {
			period = r.u(r.t[4])
			r.check(r.t[3] == "cycle" && period > 0 && p.n%period == 0, "cycle must divide timeline")
		} else {
			r.arity(4)
		}
		kind := r.t[2]
		r.check(len(r.tracks) < 64 && (kind == "px" || r.second && (kind == "rgb" || kind == "alpha" || kind == "deg" || kind == "scale")), "track type/count")
		name := r.decl()
		r.kinds[name] = kind
		r.tracks[name] = r.track(p.n, period, kind)
		r.next()
	}
	if r.second && r.is("sky") {
		r.readSky(p)
	}
	for r.is("shape") {
		r.arity(3)
		r.check(len(r.shapes) < 64, "shape count")
		name := r.decl()
		r.next()
		for !r.is("}") {
			r.check(len(r.shapes[name]) < 32, "parts")
			r.shapes[name] = append(r.shapes[name], r.mark(true, p))
			r.next()
		}
		r.arity(1)
		r.check(len(r.shapes[name]) > 0, "empty shape")
		r.next()
	}

	for r.is("layer") {
		r.arity(3)
		r.check(len(r.layers) < 8, "layer count")
		name := r.decl()
		start, before := r.ln, r.marks
		r.next()
		for !r.is("}") {
			r.marks++
			r.check(r.marks <= 2048, "mark count")
			r.mark(false, p)
			r.next()
		}
		r.arity(1)
		r.check(r.marks > before, "empty layer")
		r.layers[name] = span{start, r.ln}
		r.next()
	}
	r.check(r.marks > 0, "missing layer")
	last := -1
	for r.is("follow") {
		r.arity(3)
		n := r.u(r.t[1])
		sp, ok := r.layers[r.t[2]]
		r.check(ok && n < p.n && n > last && (last >= 0 || n == 0) && len(p.cues) < 1024, "cue target or order")
		p.cues = append(p.cues, cue{n, sp})
		last = n
		r.next()
	}
	r.arity(0)
	r.check(len(p.list)*p.n <= 2000000, "loop expansion")
	p.validate(&r)
	return p, nil
}

type Header struct {
	Title                      string
	Width, Height, Frames, FPS int
	Paper                      [3]byte
}

func (p *Plan) Header() Header { return Header{p.title, p.w, p.h, p.n, p.f, p.paper} }

// Probe reads only the five declarations needed for a provisional library card.
func Probe(ctx context.Context, prefix string) (Header, error) {
	p, e := compile(ctx, prefix, true)
	if e != nil {
		return Header{}, e
	}
	return p.Header(), nil
}

func Parse(ctx context.Context, text string) (*Plan, error) { return compile(ctx, text, false) }

func (p *Plan) Cues(yield func(frame, first, last int) bool) {
	for _, c := range p.cues {
		if !yield(c.n, c.lo, c.hi) {
			return
		}
	}
}
