package main

import (
	"errors"
	"io/fs"
	"path/filepath"
	"runtime"
	"strings"
	"time"

	e "github.com/hajimehoshi/ebiten/v2"
	"github.com/hajimehoshi/ebiten/v2/text"
	"github.com/hajimehoshi/ebiten/v2/vector"
)

func (g *player) openPath(path string) {
	g.autoUntil = time.Time{}
	g.firstError = ""
	if g.ready != nil {
		g.cancelLoading()
		g.wanted = nil
	}
	if g.scan != nil && !g.waiting {
		g.initial = path
		return
	}
	g.requestPath(path)
}

func (g *player) requestPath(path string) {
	abs, err := filepath.Abs(path)
	if err != nil || !strings.EqualFold(filepath.Ext(path), ".rwl") && !isLab(path) {
		g.showError("Choose .rwl, .lab.txt or .labp: " + filepath.Base(path))
		return
	}
	for i, p := range pieces {
		if abs == p.path || runtime.GOOS == "windows" && strings.EqualFold(abs, p.path) {
			g.queue(i, abs)
			return
		}
	}
	// Allow one explicit source open even with 128 legacy cards.
	if len(pieces) >= 128 && !(len(pieces) == 128 && isLab(path)) {
		g.showError("Library is full. Could not open " + filepath.Base(path))
		return
	}
	g.queue(len(pieces), abs)
}

func (g *player) openDrop(files fs.FS) {
	entries, err := fs.ReadDir(files, ".")
	if err != nil || len(entries) != 1 {
		g.showError("Drop one artwork at a time.")
		return
	}
	entry := entries[0]
	path, ok := entry.(e.AbsPather)
	if !ok || entry.IsDir() {
		g.showError("Choose .rwl, .lab.txt or .labp: " + entry.Name())
		return
	}
	g.openPath(path.AbsPath())
}

func (g *player) moveWork(delta int) {
	if len(pieces) == 0 || len(pieces) == 1 && g.tex != nil {
		return
	}
	// Step through works in library order, so the Vertical group comes
	// after the landscape works.
	order := g.order()
	cursor := g.id
	if g.cursor != nil {
		cursor = *g.cursor
	} else if g.tex == nil {
		i := 0
		if delta < 0 {
			i = len(order) - 1
		}
		g.selectPiece(order[i])
		return
	}
	at := 0
	for i, id := range order {
		if id == cursor {
			at = i
		}
	}
	g.selectPiece(order[(at+delta+len(order))%len(order)])
}

func (g *player) emptyMessage() string {
	switch {
	case g.waiting:
		return "Large folder. Press Enter to scan the next 4,096 names or drop a work to stop scanning."
	case g.scan != nil:
		return "Reading artwork titles…"
	case g.wanted != nil:
		return "Opening artwork…"
	case errors.Is(g.libraryErr, fs.ErrNotExist):
		return "Couldn’t find the artworks folder beside the player. If you downloaded the showcase, extract the whole archive and open the player again. You can also drop a .rwl, .lab.txt or .labp file here."
	case g.libraryErr != nil:
		return "Couldn’t read the artworks folder: " + g.libraryDir
	case len(pieces) > 0 && len(g.failed) == len(pieces):
		return "No works opened. Select a title to retry or drop another artwork here."
	case len(pieces) > 0:
		return "Choose a work from the library or drop a .rwl, .lab.txt or .labp file here."
	case g.skipped > 0:
		return "No playable artworks found. Drop a .rwl, .lab.txt or .labp file here to play it."
	default:
		return "No artworks here yet. Drop a .rwl, .lab.txt or .labp file here to play it."
	}
}

func (g *player) showError(message string) {
	g.status = message
	g.statusUntil = time.Now().Add(3 * time.Second)
}

func (g *player) drawMessage(s *e.Image, message string, x, y, width int) int {
	startY := y
	advance, _ := g.face.GlyphAdvance('0')
	cols := max(1, width/max(1, advance.Ceil()))
	for _, line := range wrapText(message, cols) {
		vector.DrawFilledRect(s, float32(x-2), float32(y-16), float32(len([]rune(line))*advance.Ceil()+4), 19, g.colors().background, false)
		text.Draw(s, line, g.face, x, y, g.colors().ink)
		y += 20
	}
	return y - startY
}

func wrapText(message string, cols int) []string {
	var lines []string
	r := []rune(message)
	for len(r) > 0 {
		n := min(len(r), cols)
		if n < len(r) {
			for i := n; i > 0; i-- {
				if r[i] == ' ' {
					n = i
					break
				}
			}
		}
		lines = append(lines, string(r[:n]))
		r = r[n:]
		if len(r) > 0 && r[0] == ' ' {
			r = r[1:]
		}
	}
	return lines
}
