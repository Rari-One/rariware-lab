package main

import (
	"context"
	"path/filepath"
	"time"
)

type catalog struct {
	items   []piece
	skipped int
	err     error
}

type selection struct {
	id   int
	path string
}

type staged struct {
	request *selection
	work    loaded
	err     error
}

// Only Update owns the catalog and transport. Request identity is the
// generation token. Keep one in-flight read and only the newest intent.
type loading struct {
	scan                chan catalog
	pause, resume       chan struct{}
	waiting             bool
	cancel              context.CancelFunc
	ready               chan staged
	wanted              *selection
	cursor              *int
	failed              map[int]bool
	initial, firstError string
	attempts            int
	autoUntil           time.Time
}

func (g *player) cancelLoading() {
	if g.cancel != nil {
		g.cancel()
	}
}

func (g *player) beginScan(args []string) {
	if len(args) > 0 {
		g.initial = args[0]
	}
	ctx, cancel := context.WithCancel(context.Background())
	g.cancel = cancel
	done, pause, resume := make(chan catalog, 1), make(chan struct{}), make(chan struct{}, 1)
	g.scan, g.pause, g.resume = done, pause, resume
	dir := g.libraryDir
	go func() {
		more := func() bool {
			select {
			case pause <- struct{}{}:
			case <-ctx.Done():
				return false
			}
			select {
			case <-resume:
				return true
			case <-ctx.Done():
				return false
			}
		}
		items, skipped, err := scanLibrary(ctx, dir, false, more)
		done <- catalog{items, skipped, err}
	}()
}

func (g *player) selectPiece(i int) {
	g.firstError = ""
	g.autoUntil = time.Time{}
	g.queue(i, pieces[i].path)
}

func (g *player) queue(i int, path string) {
	g.cancelLoading()
	g.wanted = &selection{i, path}
	if i < len(pieces) {
		g.cursor = &i
	}
	g.startRead()
}

func (g *player) startRead() {
	if g.scan != nil || g.ready != nil || g.wanted == nil {
		return
	}
	ctx, cancel := context.WithCancel(context.Background())
	ch, req := make(chan staged, 1), g.wanted
	g.ready, g.cancel = ch, cancel
	go func() {
		p, err := inspectPackage(ctx, req.path, true)
		if err != nil {
			p = loaded{}
		}
		ch <- staged{req, p, err}
	}()
}

// The time budget limits scheduling, not the duration of an OS read.
func (g *player) tryNext() {
	if g.attempts >= 3 || !time.Now().Before(g.autoUntil) {
		return
	}
	for _, i := range g.order() {
		if !g.failed[i] {
			g.attempts++
			g.queue(i, pieces[i].path)
			return
		}
	}
}

func (g *player) pollLoading(enter bool) {
	select {
	case <-g.pause:
		g.waiting = true
	default:
	}
	if enter && g.waiting {
		select {
		case g.resume <- struct{}{}:
			g.waiting = false
		default:
		}
	}
	select {
	case list := <-g.scan:
		g.cancelLoading()
		g.scan, g.pause, g.resume = nil, nil, nil
		g.waiting = false
		if g.wanted != nil {
			g.startRead()
			return
		}
		pieces, g.skipped, g.libraryErr = list.items, list.skipped, list.err
		g.autoUntil = time.Now().Add(time.Second)
		if g.initial != "" {
			g.attempts++
			g.requestPath(g.initial)
			if g.wanted != nil {
				return
			}
			g.firstError = g.status
		}
		g.tryNext()
	case result := <-g.ready:
		g.cancelLoading()
		g.ready = nil
		if result.request != g.wanted {
			result.work.stream.close()
			g.startRead()
			return
		}
		g.wanted = nil
		i := result.request.id
		if result.err != nil {
			g.showError("Could not open " + filepath.Base(result.request.path))
		} else if g.activate(i, result.work, openTrack) == nil {
			if g.failed[i] {
				delete(g.failed, i)
				g.cardWidth = 0 // activate cached the title before the retry succeeded.
			}
			g.cursor = nil
			g.autoUntil = time.Time{}
			if g.firstError != "" {
				g.showError(g.firstError)
				g.firstError = ""
			}
			return
		}
		result.work.stream.close()
		if i < len(pieces) {
			if g.failed == nil {
				g.failed = make(map[int]bool)
			}
			g.failed[i] = true
			g.cardWidth = 0
		}
		if g.initial != "" && g.attempts == 1 && !g.autoUntil.IsZero() {
			g.firstError = g.status
		}
		g.tryNext()
		if g.wanted == nil && g.firstError != "" {
			g.showError(g.firstError)
			g.firstError = ""
		}
	default:
	}
}

func (g *player) closeLibrary() {
	g.cancelLoading()
	if g.ready != nil {
		result := <-g.ready
		result.work.stream.close()
		g.ready = nil
	}
	g.stream.close()
}
