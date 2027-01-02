package labsource

import (
	"context"
	"fmt"
	"runtime"
	"strings"
	"testing"
	"time"
)

type deadline struct {
	context.Context
	left int
}

func (d *deadline) Err() error {
	d.left--
	if d.left <= 0 {
		return context.Canceled
	}
	return nil
}

func TestLimits(t *testing.T) {
	var b strings.Builder
	b.WriteString(head)
	for i := range 64 {
		fmt.Fprintf(&b, "track t%d px {\n0 0\n1 1 smooth\n}\n", i)
	}
	for i := range 64 {
		fmt.Fprintf(&b, "shape s%d {\n%s}\n", i, strings.Repeat("rect 4095 0 1 1\n", 32))
	}
	b.WriteString("layer a {\n" + strings.Repeat("stamp s0 @t0 0 #FFFFFF\n", 128) + "}\n")
	s := b.String()
	var a, z runtime.MemStats
	runtime.GC()
	runtime.ReadMemStats(&a)
	p := must(t, s)
	runtime.ReadMemStats(&z)
	t.Log("4096 draws, 64 shapes, 64 tracks, parser bytes allocated", z.TotalAlloc-a.TotalAlloc)
	if len(p.list) != 4096 {
		t.Fatal("parser budget")
	}
	if e := p.Paint(&deadline{ctx, 5}, 0, make([]byte, p.w*p.h*4)); e == nil {
		t.Fatal("mid-render cancellation")
	}
	if _, e := Parse(&deadline{ctx, 10}, s); e == nil {
		t.Fatal("mid-parse cancellation")
	}
	for _, bad := range []string{strings.Replace(s, "shape s0", "track more px {\n0 0\n1 0 hold\n}\nshape s0", 1), strings.Replace(s, "layer a", "shape more {\nrect 0 0 1 1\n}\nlayer a", 1), strings.Replace(head, "8 8", "540 1920", 1) + "layer a {\n" + strings.Repeat("rect 0 0 1 1920 #000000\n", 522) + "}\n", strings.Replace(strings.Replace(head, "8 8", "1080 1920", 1), "1 fps", "30 fps", 1) + "layer a {\n" + strings.Repeat("rect 0 0 1080 1920 #000000\n", 7) + "}\n", strings.Replace(head, "1 frames", "1800 frames", 1) + "layer a {\n" + strings.Repeat(dot, 1200) + "}\n", strings.Repeat(" ", 513) + head, scene(dot) + "\r", scene(dot) + "//\u202e", scene(dot) + "\x00"} {
		if _, e := Parse(ctx, bad); e == nil {
			t.Fatal("limit bypass")
		}
	}
	// Maximal timeline with all tracks sampled, no frame history.
	long := strings.Replace(head, "1 frames", "1800 frames", 1)
	for i := range 64 {
		long += fmt.Sprintf("track t%d px {\n0 -4096\n1800 4096 smooth\n}\n", i)
	}
	long += "layer a {\n" + strings.Repeat("disc @t0 @t1 0.5 #FFFFFF\n", 1000) + "}\n"
	start := time.Now()
	runtime.ReadMemStats(&a)
	_, e := Parse(ctx, long)
	runtime.ReadMemStats(&z)
	t.Log("1.8M-visit candidate rejected during validation", e, "elapsed", time.Since(start), "allocated", z.TotalAlloc-a.TotalAlloc)
	if e == nil || !strings.Contains(e.Error(), "paint budget") {
		t.Fatal(e)
	}
}
