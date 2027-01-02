package main

import (
	e "github.com/hajimehoshi/ebiten/v2"
	"github.com/hajimehoshi/ebiten/v2/audio"
	"github.com/hajimehoshi/ebiten/v2/inpututil"
	"github.com/hajimehoshi/ebiten/v2/text"
	"github.com/hajimehoshi/ebiten/v2/vector"
	"image/color"
	"math"
	"path/filepath"
	"sort"

	"time"
)

type view struct {
	layout                                    displayLayout
	sound                                     *audio.Player
	ratio                                     float64
	dragging                                  bool
	listing                                   []styledLine
	start                                     time.Time
	nav, full, paused, follow                 bool
	file, line, column, offset, w, h, skipped int
	since                                     time.Duration
	lines                                     [][]string
	status                                    string
	libraryDir                                string
	libraryErr                                error
	scrubbing, resumeAfterScrub               bool
	artHintUntil, statusUntil                 time.Time
	pointerX, pointerY                        int
	scrubX                                    int
	navWidth, cardWidth, cardHeight           int
	cards                                     []libraryCard
	groupTop                                  int
	resizingNav, help, ide                    bool
	vratio                                    float64
	guide, capture                            bool
}

func (g *player) activate(i int, p loaded, makeTrack func([]byte) (*audio.Player, error)) error {
	// Validation and decoding have already succeeded, even in silent mode.
	var next *audio.Player
	if !g.silent {
		var err error
		next, err = makeTrack(p.pcm)
		if err != nil {
			g.showError("Audio unavailable for " + filepath.Base(p.path))
			return err
		}
	}
	w, h := p.native()
	pixels := make([]byte, w*h*4)
	tex := e.NewImage(w, h)
	g.labPlayback.join(true)
	g.labPlayback = labPlayback{}
	if p.lab {
		g.labPlayback = labPlayback{plan: p.plan, back: pixels, upload: true}
		pixels = p.first
	}
	g.stopTrack()
	g.sound = next
	if i == len(pieces) {
		pieces = append(pieces, p.piece)
	} else {
		pieces[i] = p.piece
	}
	g.id = i
	g.cardWidth = 0
	g.revealCard(i)
	g.scrubbing = false
	g.dragging = false
	g.last = -1
	if p.lab {
		g.last = 0
	}
	g.raw = p.raw
	g.lines = p.lines
	g.line = 0
	g.column = 0
	g.file = 0
	g.prepareListing()
	g.follow = len(p.markers) > 0
	g.paused = false
	g.since = 0
	g.start = time.Now()
	g.status = ""
	if g.silent && len(p.pcm) > 0 {
		g.showError("Silent mode — playing without sound.")
	}
	g.pixels = pixels
	if g.tex != nil {
		g.tex.Deallocate()
	}
	g.tex = tex
	if g.sound != nil {
		g.sound.Play()
	}
	return nil
}
func (g *player) elapsed() time.Duration {
	if g.paused {
		return g.since
	}
	if g.sound != nil {
		return g.sound.Position()
	}
	return g.since + time.Since(g.start)
}
func (g *player) frame() int {
	p := pieces[g.id]
	return int(g.elapsed()*time.Duration(p.fps)/time.Second) % p.count
}
func (g *player) activeMarker() *marker {
	m := pieces[g.id].markers
	n := g.displayedFrame()
	i := sort.Search(len(m), func(i int) bool { return m[i].Frame > n })
	if i == 0 {
		return nil
	}
	mark := m[i-1]
	if !pieces[g.id].lab && mark.EndLine > mark.Line {
		end := pieces[g.id].count
		if i < len(m) {
			end = m[i].Frame
		}
		span := end - mark.Frame
		if span > 1 {
			mark.Line += (n - mark.Frame) * (mark.EndLine - mark.Line) / (span - 1)
		}
	}
	return &mark
}
func (g *player) left() int {
	if g.nav && !g.full {
		return g.sidebarWidth()
	}
	return 0
}
func (g *player) split() int {
	ratio := g.ratio
	if ratio == 0 {
		ratio = .68
	}
	return max(120, min(g.h-108, int(float64(g.h)*ratio)))
}
func (g *player) sourceScroll(delta int) {
	if len(g.lines) == 0 {
		return
	}
	g.follow = false
	g.line = max(0, min(len(g.lines[g.file])-1, g.line+delta))
}

// The hint uses wall time so it also fades while playback is paused.
func hintAlpha(now, until time.Time) uint8 {
	const fade = 500 * time.Millisecond
	remaining := until.Sub(now)
	if remaining <= 0 {
		return 0
	}
	if remaining >= fade {
		return 255
	}
	return uint8(remaining * 255 / fade)
}

func (g *player) artInput(now time.Time, x, y int, activity bool) {
	if activity || x != g.pointerX || y != g.pointerY {
		g.artHintUntil = now.Add(2500 * time.Millisecond)
	}
	g.pointerX, g.pointerY = x, y
}

func (g *player) artExitHit(now time.Time, x, y int) bool {
	return g.full && !g.capture && hintAlpha(now, g.artHintUntil) > 0 && x >= g.w-90 && x < g.w && y >= 0 && y < 36
}

func (g *player) Update() error {
	x, y := e.CursorPosition()
	click := inpututil.IsMouseButtonJustPressed(e.MouseButtonLeft)
	key := inpututil.IsKeyJustPressed
	now := time.Now()
	g.pollLoading(key(e.KeyEnter))
	// Test the previous hint before movement can reveal it on this same click.
	exitClick := click && g.artExitHit(now, x, y)
	if g.full && !g.capture {
		playbackKey := key(e.KeySpace) || key(e.KeyR) || key(e.KeyBracketLeft) || key(e.KeyBracketRight)
		stepKey := g.paused && (key(e.KeyComma) || key(e.KeyPeriod))
		g.artInput(now, x, y, playbackKey || stepKey || key(e.KeyT) || key(e.KeyG) || key(e.KeyF1) || key(e.KeyEscape))
	}
	if files := e.DroppedFiles(); files != nil {
		g.openDrop(files)
	}
	if g.scrubbing {
		err := g.updateScrub(x, e.IsMouseButtonPressed(e.MouseButtonLeft), false)
		g.followMarker()
		return err
	}
	// Fullscreen capture stays clean even when playback keys or the mouse move.
	// Ctrl+Cmd+F is the Mac's own fullscreen shortcut; MacBook keyboards use
	// F11 for volume, so it works alongside F11.
	macFull := key(e.KeyF) && e.IsKeyPressed(e.KeyControl) && e.IsKeyPressed(e.KeyMeta)
	if !g.help && (key(e.KeyF11) || macFull || g.capture && (key(e.KeyEscape) || key(e.KeyF))) {
		g.capture = !g.capture
		g.full = g.capture
		g.dragging, g.resizingNav = false, false
		e.SetFullscreen(g.capture)
		e.SetCursorShape(e.CursorShapeDefault)
		if g.capture {
			e.SetCursorMode(e.CursorModeHidden)
		} else {
			e.SetCursorMode(e.CursorModeVisible)
		}
		return nil
	}
	buttons := g.toolbar()
	if !g.capture && (key(e.KeyF1) || !g.help && !g.full && click && y < 36 && x >= buttons.controls && x < buttons.theme) {
		g.help = !g.help
		g.dragging, g.resizingNav = false, false
		e.SetCursorShape(e.CursorShapeDefault)
		return nil
	}
	if g.help {
		if key(e.KeyEscape) || click {
			g.help = false
		}
		g.followMarker()
		return nil
	}
	if key(e.KeyT) || !g.full && click && y < 36 && x >= buttons.theme && x < buttons.layout {
		g.ide = !g.ide
	}
	if !g.capture && key(e.KeyG) || !g.full && click && y < 36 && x >= buttons.guide && x < buttons.guide+140 && g.guideLabelFits() && g.tex != nil && pieces[g.id].tall() {
		g.toggleGuide()
	}
	if g.resizingNav {
		g.resizeLibrary(x)
		g.resizingNav = e.IsMouseButtonPressed(e.MouseButtonLeft)
		if !g.resizingNav {
			e.SetCursorShape(e.CursorShapeDefault)
		}
		return nil
	}
	layoutClick := click && y >= 0 && y < 36 && x >= buttons.layout && x < buttons.layout+len(buttons.layoutLabel)*9
	if !g.full && (key(e.KeyL) || layoutClick) {
		g.cycleLayout()
		return nil
	}
	if key(e.KeyBracketLeft) {
		g.moveWork(-1)
	} else if key(e.KeyBracketRight) {
		g.moveWork(1)
	}
	if key(e.KeyF) || key(e.KeyEscape) && g.full || exitClick || click && !g.full && y < 36 && x >= 320 && x < buttons.controls {
		g.dragging = false
		e.SetCursorShape(e.CursorShapeDefault)
		g.full = !g.full
		if g.full {
			g.artInput(now, x, y, true)
		}
		return nil
	}
	if !g.full && (key(e.KeyTab) || click && y < 36 && x < 100) {
		g.nav = !g.nav
	}
	if g.tex != nil {
		if g.paused && (key(e.KeyComma) || key(e.KeyPeriod)) {
			delta := 1
			if key(e.KeyComma) {
				delta = -1
			}
			count := pieces[g.id].count
			if err := g.seekFrame((g.frame() + delta + count) % count); err != nil {
				return err
			}
		}
		if key(e.KeySpace) || !g.full && click && y < 36 && x >= 100 && x < 210 {
			g.togglePause()
		}
		if key(e.KeyR) || !g.full && click && y < 36 && x >= 210 && x < 320 {
			if err := g.restart(); err != nil {
				return err
			}
		}
	}
	if g.full {
		return nil
	}
	onSidebar := g.nav && !g.dragging && y >= 36 && x >= g.left()-5 && x <= g.left()+4
	if onSidebar {
		e.SetCursorShape(e.CursorShapeEWResize)
		if click {
			g.resizingNav = true
		}
		g.followMarker()
		return nil
	}
	bar := g.timeline()
	if g.tex != nil && click && x >= bar.left-4 && x <= bar.right+4 && y >= bar.y-10 && y <= bar.y+10 {
		g.resumeAfterScrub = !g.paused
		if !g.paused {
			g.togglePause()
		}
		g.scrubbing = true
		err := g.updateScrub(x, true, true)
		g.followMarker()
		return err
	}
	side := g.sideBySide()
	onDivider := g.tex != nil && x >= g.left() && y >= g.split()-6 && y < g.split()+5
	if side {
		onDivider = y >= 36 && x >= g.vsplit()-5 && x < g.vsplit()+5
	}
	if click && onDivider {
		g.dragging = true
	}
	if !e.IsMouseButtonPressed(e.MouseButtonLeft) {
		g.dragging = false
	}
	switch {
	case (onDivider || g.dragging) && side:
		e.SetCursorShape(e.CursorShapeEWResize)
	case onDivider || g.dragging:
		e.SetCursorShape(e.CursorShapeNSResize)
	default:
		e.SetCursorShape(e.CursorShapeDefault)
	}
	if g.dragging {
		if side {
			g.vratio = float64(max(1, x-g.left())) / float64(max(1, g.w-g.left()))
		} else {
			g.ratio = float64(max(120, min(g.h-108, y))) / float64(g.h)
		}
		return nil
	}
	_, wheel := e.Wheel()
	if g.nav && x < g.left() && y >= 36 {
		g.libraryInput(x, y, click, wheel)
	}
	if g.tex == nil || len(g.lines) == 0 {
		return nil
	}
	sx, sy := g.sourceOrigin()
	if x >= sx && y >= sy {
		if wheel != 0 {
			g.sourceScroll(-int(wheel) * 3)
		}
		if click && y < sy+30 {
			local := x - sx
			if local < 100 {
				g.file = (g.file + 1) % len(g.lines)
				g.prepareListing()
				g.line = 0
				g.column = 0
				g.follow = false
			} else if local < 225 && len(pieces[g.id].markers) > 0 {
				g.follow = !g.follow
			}
		}
	}
	if key(e.KeyPageDown) {
		g.sourceScroll(g.rowsVisible())
	}
	if key(e.KeyPageUp) {
		g.sourceScroll(-g.rowsVisible())
	}
	if key(e.KeyArrowDown) {
		g.sourceScroll(1)
	}
	if key(e.KeyArrowUp) {
		g.sourceScroll(-1)
	}
	if key(e.KeyArrowRight) {
		g.column = min(262144, g.column+8)
		g.follow = false
	}
	if key(e.KeyArrowLeft) {
		g.column = max(0, g.column-8)
		g.follow = false
	}
	g.followMarker()
	return nil
}

func (g *player) followMarker() {
	if g.follow {
		if m := g.activeMarker(); m != nil {
			for i, s := range pieces[g.id].sources {
				if s == m.File {
					if g.file != i {
						g.file = i
						g.column = 0
						g.line = 0
						g.prepareListing()
					}
					g.reveal(m.Line - 1)
					break
				}
			}
		}
	}
}

func (g *player) Draw(s *e.Image) {
	palette := g.colors()
	ink, accent := palette.ink, palette.accent
	s.Fill(palette.background)
	if g.help {
		defer g.drawShortcuts(s)
	}
	label := func(x, y int, str string, c color.Color) { text.Draw(s, str, g.face, x, y, c) }
	left := g.left()
	artLeft, top, artRight, bottom := g.artArea()
	if !g.full && g.status != "" {
		// Reserve space for the message above the artwork, even with the library closed.
		top += g.drawMessage(s, g.status, left+10, top+16, artRight-left-20)
	}
	if g.tex != nil && bottom > top {
		g.paint()
		p := pieces[g.id]
		nw, nh := p.native()
		aw, ah := float64(nw), float64(nh)
		scale := math.Min(float64(artRight-artLeft)/aw, float64(bottom-top)/ah)
		x0 := float64(artLeft) + (float64(artRight-artLeft)-aw*scale)/2
		y0 := float64(top) + (float64(bottom-top)-ah*scale)/2
		op := &e.DrawImageOptions{}
		op.GeoM.Scale(scale, scale)
		op.GeoM.Translate(x0, y0)
		// Shrinking with the default nearest filter drops whole rows and
		// columns of pixels, which cuts strokes out of letters in a small pane.
		// Blend instead when the work is drawn below its own size; at full
		// size or larger, nearest keeps every cell crisp.
		if scale < 1 {
			op.Filter = e.FilterLinear
		}
		s.DrawImage(g.tex, op)
		if !g.capture && g.guide && p.tall() {
			g.drawSafeZones(s, float32(x0), float32(y0), float32(aw*scale), float32(ah*scale))
		}
	}
	if g.capture {
		return
	}
	if g.full {
		now := time.Now()
		if a := hintAlpha(now, g.artHintUntil); a > 0 {
			label(g.w-80, 22, "[Exit F]", color.NRGBA{accent.R, accent.G, accent.B, a})
		}
		if now.Before(g.statusUntil) {
			g.drawMessage(s, g.status, 8, 24, g.w-110)
		}
		return
	}
	button := "[Pause]"
	if g.paused {
		button = "[Play]"
	}
	label(10, 24, "[Library]", accent)
	label(110, 24, button, accent)
	label(220, 24, "[Restart]", accent)
	buttons := g.toolbar()
	label(330, 24, buttons.artLabel, accent)
	label(buttons.controls, 24, buttons.controlsLabel, accent)
	label(buttons.theme, 24, buttons.themeLabel, accent)
	label(buttons.layout, 24, buttons.layoutLabel, accent)
	if g.tex != nil && pieces[g.id].tall() && g.guideLabelFits() {
		guide := "[Safe zone G]"
		if g.guide {
			guide = "[Safe zone on]"
		}
		label(buttons.guide, 24, guide, accent)
	}
	if g.nav {
		g.drawLibrary(s)
	}
	if g.tex == nil {
		g.drawMessage(s, g.emptyMessage(), left+10, top+120, g.w-left-20)
		return
	}
	g.drawTimeline(s)
	sx, split := g.sourceOrigin()
	vector.DrawFilledRect(s, float32(sx), float32(split), float32(g.w-sx), 30, palette.panel, false)
	if g.sideBySide() {
		vector.DrawFilledRect(s, float32(sx-2), 36, 2, float32(g.h-36), palette.divider, false)
		vector.DrawFilledRect(s, float32(sx-3), float32((g.h+36)/2-17), 4, 34, ink, false)
	} else {
		vector.DrawFilledRect(s, float32(sx), float32(split-2), float32(g.w-sx), 2, palette.divider, false)
		vector.DrawFilledRect(s, float32((g.w+sx)/2-17), float32(split-3), 34, 4, ink, false)
	}
	if len(g.lines) == 0 {
		label(sx+10, split+21, "No source included", ink)
		return
	}
	label(sx+8, split+21, "[File >]", accent)
	if len(pieces[g.id].markers) > 0 {
		v := "[Follow off]"
		if g.follow {
			v = "[Follow on]"
		}
		label(sx+100, split+21, v, accent)
	}
	label(sx+229, split+21, pieces[g.id].sources[g.file], ink)
	g.drawListing(s)
}

// guideLabelFits reports whether the window is wide enough for the
// "[Safe zone on]" button. In narrower windows the G key still works.
func (g *player) guideLabelFits() bool { return g.toolbar().guide+len("[Safe zone on]")*9 <= g.w }

// toggleGuide shows or hides the safe-zone guide. It only draws over
// vertical works, where short-form video apps place their own controls.
func (g *player) toggleGuide() {
	if g.tex == nil || !pieces[g.id].tall() {
		g.showError("The safe-zone guide is for vertical works.")
		return
	}
	g.guide = !g.guide
}

func (g *player) Layout(w, h int) (int, int) {
	g.w, g.h = max(640, w), max(420, h)
	if g.full {
		// A portrait window can be narrower than the controls require.
		g.w, g.h = max(1, w), max(1, h)
	}
	return g.w, g.h
}
