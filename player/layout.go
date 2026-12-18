package main

import (
	"image/color"

	e "github.com/hajimehoshi/ebiten/v2"
	"github.com/hajimehoshi/ebiten/v2/vector"
)

// Display layout is a session preference. Only the panes use it.
type displayLayout int

const (
	layoutAuto displayLayout = iota
	layoutPortrait
	layoutLandscape
	layoutCount
)

func (g *player) cycleLayout() {
	g.layout = (g.layout + 1) % layoutCount
	g.dragging = false
}

// Share button positions between drawing and hit testing. At narrow widths
// the existing shortcuts leave room for the current layout name.
type layoutToolbar struct {
	controls, theme, layout, guide                   int
	artLabel, controlsLabel, themeLabel, layoutLabel string
}

func (g *player) toolbar() layoutToolbar {
	mode := [...]string{"Auto", "Portrait", "Landscape"}[g.layout]
	if g.w < 905+len("[Safe zone on]")*9 {
		return layoutToolbar{365, 415, 460, 650, "[F]", "[F1]", "[T]", "[Layout: " + mode + "]"}
	}
	theme := "[Theme Lab]"
	if g.ide {
		theme = "[Theme IDE]"
	}
	return layoutToolbar{460, 540, 650, 905, "[Art view F]", "Controls", theme, "[Display Layout: " + mode + "]"}
}

// tall reports whether a piece is taller than it is wide once its 9 x 18
// pixel cells are drawn. Only the grid decides it; no manifest field is
// needed, so every existing package keeps its layout.
func (p piece) tall() bool { return p.h*18 > p.w*9 }

// minArt and minSource are the narrowest artwork column and source pane
// used by Auto. The artwork column must hold the clock
// (168 px) and a usable timeline. In Auto a window too narrow for both falls back
// to the stacked layout, which works at any width.
const minArt, minSource = 240, 320

func (g *player) sideBySide() bool {
	if g.full || g.tex == nil || g.id >= len(pieces) {
		return false
	}
	return g.layout == layoutPortrait || (g.layout == layoutAuto &&
		pieces[g.id].tall() && g.w-g.left() >= minArt+minSource)
}

// vsplit is the x position of the divider between an artwork and
// its source pane. By default it leaves the artwork exactly enough room to
// fill the window height; dragging the divider overrides that.
func (g *player) vsplit() int {
	left := g.left()
	lo, hi := left+minArt, g.w-minSource
	if g.vratio > 0 {
		return max(lo, min(hi, left+int(g.vratio*float64(g.w-left))))
	}
	p := pieces[g.id]
	artHeight := g.h - 38 - 40
	want := left + int(float64(artHeight)*float64(p.w*9)/float64(p.h*18)) + 24
	return max(lo, min(hi, want))
}

// artArea is the box the artwork is scaled into, before any status message.
func (g *player) artArea() (x0, y0, x1, y1 int) {
	switch {
	case g.full:
		return 0, 0, g.w, g.h
	case g.sideBySide():
		return g.left(), 38, g.vsplit(), g.h - 40
	default:
		return g.left(), 38, g.w, g.split() - 40
	}
}

// sourceOrigin is the top-left corner of the source pane's header bar.
func (g *player) sourceOrigin() (x, y int) {
	if g.sideBySide() {
		return g.vsplit(), 36
	}
	return g.left(), g.split()
}

// The safe-zone guide shades the parts of a vertical frame that short-form
// video apps usually cover with captions, the account name and buttons.
// These fractions are a conservative rule of thumb, not a platform spec.
const (
	safeTop    = 0.12
	safeBottom = 0.20
	safeRight  = 0.12
)

func (g *player) drawSafeZones(s *e.Image, x, y, w, h float32) {
	shade := color.NRGBA{0, 0, 0, 120}
	top, bottom, right := h*safeTop, h*safeBottom, w*safeRight
	vector.DrawFilledRect(s, x, y, w, top, shade, false)
	vector.DrawFilledRect(s, x, y+h-bottom, w, bottom, shade, false)
	vector.DrawFilledRect(s, x+w-right, y+top, right, h-top-bottom, shade, false)
	accent := g.colors().accent
	vector.StrokeRect(s, x, y+top, w-right, h-top-bottom, 1, color.NRGBA{accent.R, accent.G, accent.B, 200}, false)
}

// order lists pieces as the library shows them: landscape works first in
// filename order, then a Vertical group. With no vertical works it is the
// plain filename order, exactly as before.
func (g *player) order() []int {
	var wide, tall []int
	for i, p := range pieces {
		if p.tall() {
			tall = append(tall, i)
		} else {
			wide = append(wide, i)
		}
	}
	return append(wide, tall...)
}
