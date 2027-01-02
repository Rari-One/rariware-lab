package labsource

import (
	"bytes"
	"context"
	"fmt"
	"runtime"
	"strings"
	"testing"
)

func TestWideWorkers(t *testing.T) {
	for _, c := range [][4]int{{320, 180, 20, 1}, {540, 960, 20, 3}, {960, 540, 20, 3}, {1280, 720, 2, 2}, {1920, 1080, 20, 3}, {1920, 1080, 1, 1}} {
		if got := rowWorkers(c[0], c[1], c[2]); got != c[3] {
			t.Fatal(c, got)
		}
	}
	p := must(t, strings.NewReplacer("48 36", "1280 720", "35 #", "719 #").Replace(lit))
	defer runtime.GOMAXPROCS(runtime.GOMAXPROCS(1))
	want := render(t, p, 5)
	for _, n := range []int{2, 3} {
		runtime.GOMAXPROCS(n)
		if !bytes.Equal(want, render(t, p, 5)) {
			t.Fatal(n)
		}
	}
	// Block all lanes. Cancelling the waiting paint must still join its workers.
	for range cap(lanes) {
		lanes <- struct{}{}
	}
	defer func() {
		for range cap(lanes) {
			<-lanes
		}
	}()
	ctx, cancel := context.WithCancel(context.Background())
	ready := make(chan struct{}, 3)
	done := make(chan error, 1)
	go func() { done <- p.Paint(waitingContext{ctx, ready}, 1, make([]byte, p.w*p.h*4)) }()
	<-ready
	cancel()
	if <-done != context.Canceled {
		t.Fatal("waiting paint")
	}
}

type waitingContext struct {
	context.Context
	ready chan struct{}
}

func (c waitingContext) Done() <-chan struct{} { c.ready <- struct{}{}; return c.Context.Done() }

func TestTokenContext(t *testing.T) {
	for _, v := range []struct{ body, reason string }{
		{"disc 1 1 1 #FFFFFF extra", "unexpected input at token 6"},
		{"disc 1 1 1 0 #FFFFFF", "expected color at token 5"},
		{"disc 1 1", "expected 5 tokens"},
		{"disc 1 1 1 #FFFFFF " + strings.Repeat("a", 400), "a..."},
	} {
		_, err := Parse(ctx, scene("  "+v.body+"\n"))
		if err == nil || !strings.Contains(err.Error(), v.reason) || strings.Count(err.Error(), "line 7 byte ") != 1 || len(err.Error()) > 128 {
			t.Fatal(v.reason, err)
		}
	}
}

func BenchmarkCanvas(b *testing.B) {
	for _, d := range [][2]int{{540, 960}, {960, 540}, {1280, 720}, {1920, 1080}} {
		w, h := d[0], d[1]
		b.Run(fmt.Sprintf("%dx%d", w, h), func(b *testing.B) {
			p, err := Parse(ctx, fmt.Sprintf("lab 2\ntitle \"Light\"\ncanvas %d %d\ntime 24 frames at 24 fps\npaper #000000\nlayer a {\nhalo %d %d %d #FFFFDD alpha 144\nrect 0 0 %d %d #212253 alpha 100\n}\n", w, h, w/2, h/2, min(w, h)/2, w, h/2))
			if err != nil {
				b.Fatal(err)
			}
			buf := make([]byte, w*h*4)
			b.ReportAllocs()
			for b.Loop() {
				if err := p.Paint(ctx, 0, buf); err != nil {
					b.Fatal(err)
				}
			}
		})
	}
}
