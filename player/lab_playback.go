package main

import (
	"context"
	"github.com/Rari-One/rariware-lab/player/internal/labsource"
	e "github.com/hajimehoshi/ebiten/v2"
)

// The game thread owns the front buffer. A single pending paint owns back
// until joined. Neither a seek nor a switch can reuse it before that point.
type labPlayback struct {
	plan            *labsource.Plan
	back            []byte
	next            int
	done            chan error
	stop            context.CancelFunc
	upload, damaged bool
}

func (s *labPlayback) join(discard bool) error {
	if s.done == nil {
		return nil
	}
	if discard {
		s.stop()
	}
	err := <-s.done
	s.stop()
	s.done, s.stop = nil, nil
	return err
}

func (g *player) closeLibrary() {
	g.cancelLoading()
	g.labPlayback.join(true)
	if g.scan != nil {
		<-g.scan
		g.scan = nil
	}
	if g.ready != nil {
		<-g.ready
		g.ready = nil
	}
}

func (g *player) displayedFrame() int {
	if g.plan != nil {
		return g.last
	}
	return g.frame()
}

// Prepare only the next frame. Scrubbing and explicit jumps discard any
// obsolete prediction and compute directly from the immutable plan.
func (g *player) presentLab(n int) {
	if g.damaged {
		return
	}
	if n != g.last {
		var err error
		if g.done != nil && g.next == n {
			err = g.join(false)
		} else {
			g.join(true)
			err = g.plan.Paint(context.Background(), n, g.back)
		}
		if err != nil {
			g.stopTrack()
			g.damaged, g.paused = true, true
			g.scrubbing, g.resumeAfterScrub = false, false
			if g.capture {
				e.SetFullscreen(false)
				e.SetCursorMode(e.CursorModeVisible)
			}
			g.full, g.capture, g.help = false, false, false
			if g.failed == nil {
				g.failed = make(map[int]bool)
			}
			g.failed[g.id] = true
			g.cardWidth = 0
			g.showError("Cannot draw this frame. Select the artwork to retry.")
			return
		}
		g.pixels, g.back = g.back, g.pixels
		g.last, g.upload = n, true
	}
	if g.done == nil && !g.paused && pieces[g.id].count > 1 {
		ctx, cancel := context.WithCancel(context.Background())
		next := (n + 1) % pieces[g.id].count
		done := make(chan error, 1)
		g.next, g.stop, g.done = next, cancel, done
		plan, buf := g.plan, g.back
		go func() { done <- plan.Paint(ctx, next, buf) }()
	}
}
