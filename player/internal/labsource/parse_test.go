package labsource

import (
	"context"
	"fmt"
	"math/rand"
	"os"
	"strings"
	"testing"
)

var ctx = context.Background()

const file = "../../examples/pine.lab.txt"

func source() string {
	b, e := os.ReadFile(file)
	if e != nil {
		panic(e)
	}
	return strings.ReplaceAll(string(b), "\r\n", "\n")
}

func must(t *testing.T, s string) *Plan {
	t.Helper()
	p, e := Parse(ctx, s)
	if e != nil {
		t.Fatal(e)
	}
	return p
}

const head = "lab 1\ntitle \"A\"\ncanvas 8 8\ntime 1 frames at 1 fps\npaper #000000\n"
const dot = "disc 1 1 1 #FFFFFF\n"

func scene(body string) string { return head + "layer art {\n" + body + "}\n" }

func TestGrammar(t *testing.T) {
	s := source()
	p, e := Parse(ctx, source())
	if e != nil {
		t.Fatal(e)
	}
	if len(p.list) != 9 || p.follow(35) != (span{19, 22}) || p.follow(36) != (span{24, 29}) || p.follow(59) != p.follow(36) || p.follow(60) != p.follow(96) || p.follow(96) != p.follow(0) {
		t.Fatal("Plan")
	}
	for n, v := range map[int]int32{0: 18048, 12: 16448, 24: 12928, 48: 7808, 72: 12928} {
		if p.list[0].ty[n] != v {
			t.Fatal(n)
		}
	}
	must(t, strings.ReplaceAll(s, "\n", "\r\n"))
	must(t, strings.ReplaceAll(strings.TrimSpace(s), " ", "   "))
	must(t, scene(dot))
	for _, mode := range []string{"linear", "hold", "smooth"} {
		a := strings.Replace(head, "1 frames", "2 frames", 1) + "track x px {\n0 0\n2 -0.004 " + mode + "\n}\nlayer art {\ndisc @x 0 1 #FFFFFF\n}\n"
		for _, sign := range []int32{-1, 1} {
			v := sign
			if mode == "hold" {
				v = 0
			}
			if must(t, a).list[0].tx[1] != v {
				t.Fatal(mode)
			}
			a = strings.Replace(a, "-0.004", "0.004", 1)
		}
	}
	c, cancel := context.WithCancel(ctx)
	cancel()
	if _, e := Parse(c, source()); e == nil {
		t.Fatal("cancel")
	}
}

func TestReject(t *testing.T) {
	s := source()
	bad := []string{"", "\xff", strings.Repeat(" ", 262145), strings.Repeat("\n", 12000) + s, strings.Repeat("/", 513) + "\n" + s, s + "extra", scene("triangle 0 0 1 1 2 2 #000000\n"), scene(strings.Repeat("rect 0 0 8 8 #FFFFFF\n", 9)), scene(strings.Repeat(dot, 2049)), scene("stamp a 0 0 #000000\n"), scene(strings.Repeat("x ", 250) + "\n"), strings.Repeat(strings.Repeat("a ", 250)+"\n", 270), head + "shape tree {\nstamp tree 0 0\n}\nlayer a {\n" + dot + "}\n"}
	for _, pair := range [][2]string{{"lab 1", "lab 2"}, {"title", "\ttitle"}, {"Pine", "\u200b"}, {"lab", "lÐ°b"}, {"lab", "\ufefflab"}, {"title ", "title\r "}, {"#182840", "#abcd00"}, {"48 30.5", "0 4"}, {"96 70", "95 70"}, {"@rise", "@ rise"}, {"@rise", "@sky"}, {"@rise", "@pine"}, {"@rise", "@missing"}, {"@rise", "-0"}, {"@rise", "0.0000"}, {"@rise", "4096.001"}, {"@rise", "99999999999999"}, {"@rise", "01"}, {"@rise", "1e3"}, {"30 #603018", "@rise #603018"}, {"10 #FFE4", "0.001 #FFE4"}, {"layer sky", "layer rise"}, {"follow 0", "follow 1"}, {"follow 36", "follow 60"}, {"60 sky", "60 pine"}, {"layer ridge", "layer sky"}, {"px {", "rgb {"}, {"time 96", "time 1801"}, {"160 90", "1920 1920"}, {"at 24", "at 31"}, {"rise px", "layer px"}, {"rect -1", "rect @rise"}, {"stamp pine", "stamp rise"}, {"smooth", "eval()"}, {"paper", "include"}, {"// One", "// \x00"}} {
		bad = append(bad, strings.Replace(s, pair[0], pair[1], 1))
	}
	shape := "shape a {\n" + strings.Repeat("rect 4096 0 1 1\n", 32) + "}\nlayer art {\n"
	bad = append(bad, head+shape+"stamp a 4096 0 #000000\n}\n", head+shape+strings.Repeat("stamp a 0 0 #000000\n", 129)+"}\n", strings.Replace(head, "1 frames", "1800 frames", 1)+shape+strings.Repeat("stamp a 0 0 #000000\n", 40)+"}\n")
	for i, x := range bad {
		if _, e := Parse(ctx, x); e == nil {
			t.Fatal(i)
		}
	}
	// Every complete layer or cue can terminate a file, even before its newline.
	good := 0
	for i := 0; i < len(s); i++ {
		_, e := Parse(ctx, s[:i])
		v := strings.TrimSpace(s[:i])
		ok := false
		for _, end := range []string{"disc 80.5 @rise 10 #FFE4A0\n}", "stamp pine 122 33 #101820\n}", "follow 0 sky", "follow 36 ridge", "follow 60 sky"} {
			ok = ok || strings.HasSuffix(v, end)
		}
		if (e == nil) != ok {
			t.Fatal(i, e)
		}
		if ok {
			good++
		}
	}
	t.Logf("negative=%d prefixes=%d complete=%d", len(bad), len(s), good)
}

func TestMutation(t *testing.T) {
	r := rand.New(rand.NewSource(41))
	s := source()
	ok := 0
	for i := 0; i < 10000; i++ {
		b := []byte(s)
		for j := 0; j <= i%8; j++ {
			b[r.Intn(len(b))] = byte(r.Intn(256))
		}
		if _, e := Parse(ctx, string(b)); e == nil {
			ok++
		}
	}
	fmt.Println("10000 mutations accepted", ok)
}

func FuzzRead(f *testing.F) {
	f.Add(source())
	f.Add(scene(dot))
	f.Add(lit)
	f.Add(option("scale @zoom turn @rotate copies 3 step -5 1"))
	f.Fuzz(func(t *testing.T, s string) {
		if len(s) > 262145 {
			return
		}
		p, e := Parse(ctx, s)
		if e == nil && (p.n <= 0 || len(p.list) == 0) {
			t.Fatal("invalid Plan")
		}
	})
}

func (p *Plan) follow(n int) span {
	var s span
	for _, c := range p.cues {
		if c.n > n%p.n {
			break
		}
		s = c.span
	}
	return s
}
