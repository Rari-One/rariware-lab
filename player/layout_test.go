package main

import (
	"archive/zip"
	"bytes"
	"encoding/binary"
	"encoding/json"
	"image/png"
	"io/fs"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
	"time"

	e "github.com/hajimehoshi/ebiten/v2"
	"golang.org/x/image/font"
	"golang.org/x/image/font/opentype"
)

// Works in the repository made vertical on purpose. Every other package is
// landscape and must keep the original stacked layout.
var verticalWorks = map[string]bool{"glass-and-grain.rwl": true, "heron-at-dawn.rwl": true, "kelp-light.rwl": true, "kingfisher.rwl": true, "latent-tide.rwl": true, "sky-lantern.rwl": true}

// Landscape packages keep exactly the old positions and their old order at
// the top of the library; the vertical works open side by side after them.
func TestExistingWorksKeepTheirLayout(t *testing.T) {
	withLibrary(t)
	err := filepath.WalkDir("..", func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() && d.Name() == ".git" {
			return filepath.SkipDir
		}
		if !d.IsDir() && strings.EqualFold(filepath.Ext(path), ".rwl") {
			p, err := readPackage(path)
			if err != nil {
				return err
			}
			pieces = append(pieces, p.piece)
		}
		return nil
	})
	if err != nil || len(pieces) == 0 {
		t.Fatal(err, len(pieces))
	}
	tex := e.NewImage(9, 18)
	var landscape, vertical []int
	for i, p := range pieces {
		g := player{view: view{w: 1180, h: 860, nav: true}}
		g.id, g.tex = i, tex
		if verticalWorks[filepath.Base(p.path)] {
			if !p.tall() || !g.sideBySide() {
				t.Fatalf("%s should open side by side as a vertical work", p.path)
			}
			vertical = append(vertical, i)
			continue
		}
		if p.tall() {
			t.Fatalf("%s is unexpectedly vertical", p.path)
		}
		landscape = append(landscape, i)
		left, split := g.left(), g.split()
		if g.sideBySide() || g.timeline() != (timeline{left + 168, g.w - 14, split - 22}) {
			t.Fatalf("%s: timeline moved", p.path)
		}
		if x, y := g.sourceOrigin(); x != left || y != split {
			t.Fatalf("%s: source moved", p.path)
		}
		if x0, y0, x1, y1 := g.artArea(); x0 != left || y0 != 38 || x1 != g.w || y1 != split-40 {
			t.Fatalf("%s: art area moved", p.path)
		}
	}
	if len(vertical) != len(verticalWorks) {
		t.Fatalf("found %d of the %d vertical works", len(vertical), len(verticalWorks))
	}
	order := (&player{}).order()
	want := append(landscape, vertical...)
	for i := range order {
		if order[i] != want[i] {
			t.Fatal("library order changed", order, want)
		}
	}
}

func TestVerticalLayout(t *testing.T) {
	withLibrary(t)
	pieces = []piece{{name: "Tall", w: 63, h: 56, fps: 30, count: 30}}
	g := player{view: view{w: 1180, h: 860, nav: true}}
	g.tex = e.NewImage(9, 18)
	if !g.sideBySide() {
		t.Fatal("63 x 56 should be vertical")
	}
	x0, y0, x1, y1 := g.artArea()
	scale := min(float64(x1-x0)/567, float64(y1-y0)/1008)
	if y0 != 38 || y1 != g.h-40 || 1008*scale < float64(y1-y0)-1 {
		t.Fatalf("art does not fill the height: %v %v %v %v scale %.3f", x0, y0, x1, y1, scale)
	}
	sx, sy := g.sourceOrigin()
	bar := g.timeline()
	if sx != g.vsplit() || sy != 36 || bar.right > sx || bar.right <= bar.left || bar.y != g.h-22 {
		t.Fatal("source or timeline misplaced", sx, sy, bar)
	}
	if g.rowsVisible() != (g.h-36-36)/rowHeight {
		t.Fatal("source rows", g.rowsVisible())
	}
	g.vratio = 0.9
	if g.vsplit() != g.w-320 {
		t.Fatal("divider must leave the source pane room", g.vsplit())
	}
	g.vratio = 0
	g.full = true
	if g.sideBySide() {
		t.Fatal("art view uses the whole window")
	}
	g.full = false
	// A window too narrow for both columns falls back to the stacked
	// layout, so the timeline never runs into the source pane.
	g.Layout(640, 420)
	g.resizeLibrary(280)
	if g.sideBySide() {
		t.Fatal("640 px with a 280 px library must stack")
	}
	if bar := g.timeline(); bar.right-bar.left < 40 || bar.right > g.w {
		t.Fatal("cramped timeline", bar)
	}
	// Every width from the minimum up keeps the timeline inside the art column.
	for w := 640; w <= 1600; w += 10 {
		for _, lib := range []int{0, 128, 280, 600} {
			g.Layout(w, 420)
			g.nav = lib > 0
			if lib > 0 {
				g.resizeLibrary(lib)
			}
			bar := g.timeline()
			if bar.right-bar.left < 40 {
				t.Fatal("short timeline", w, lib, bar)
			}
			if g.sideBySide() {
				if sx, _ := g.sourceOrigin(); bar.right > sx {
					t.Fatal("timeline overlaps source", w, lib, bar, sx)
				}
			}
		}
	}
}

func TestGuideLabelFits(t *testing.T) {
	g := player{}
	g.Layout(640, 420)
	if g.guideLabelFits() {
		t.Fatal("label must hide at 640 px")
	}
	g.Layout(1180, 860)
	if !g.guideLabelFits() {
		t.Fatal("label must show at 1180 px")
	}
}

// With a vertical work first in the folder, the library must still draw
// every card that is on screen, in display order.
func TestLibraryDrawsAllCardsWithVerticalFirst(t *testing.T) {
	withLibrary(t)
	pieces = []piece{{name: "Tall", w: 63, h: 56}}
	for i := 0; i < 20; i++ {
		pieces = append(pieces, piece{name: "Wide", w: 120, h: 44})
	}
	g := player{view: view{nav: true}}
	g.Layout(1180, 420)
	g.layoutCards()
	order := g.order()
	if order[len(order)-1] != 0 {
		t.Fatal("vertical work should be last", order)
	}
	for _, offset := range []int{0, 200, g.cardHeight} {
		g.offset = offset
		g.layoutCards()
		got := g.visibleCards()
		var want []int
		for _, i := range order {
			c := g.cards[i]
			y := cardsTop + c.top - g.offset
			if y < g.h && y+c.height > cardsTop {
				want = append(want, i)
			}
		}
		if len(got) == 0 || len(got) != len(want) {
			t.Fatal("offset", g.offset, "got", got, "want", want)
		}
		for k := range got {
			if got[k] != want[k] {
				t.Fatal("offset", g.offset, "got", got, "want", want)
			}
		}
	}
}

func TestVerticalLibraryGroup(t *testing.T) {
	withLibrary(t)
	pieces = []piece{{name: "Wide A", w: 120, h: 44}, {name: "Tall B", w: 63, h: 56}, {name: "Wide C", w: 120, h: 44}}
	g := player{view: view{w: 1180, h: 860, nav: true}}
	if order := g.order(); order[0] != 0 || order[1] != 2 || order[2] != 1 {
		t.Fatal(order)
	}
	g.layoutCards()
	a, b, c := g.cards[0], g.cards[1], g.cards[2]
	if a.top != 0 || c.top != a.height+4 || g.groupTop != c.top+c.height+4 || b.top != g.groupTop+groupHeight {
		t.Fatal("group layout", a, b, c, g.groupTop)
	}
	pieces = pieces[:1]
	g.cardWidth = 0
	g.layoutCards()
	if g.groupTop != -1 {
		t.Fatal("no vertical works, no heading")
	}
}

func TestSafeZoneGuide(t *testing.T) {
	withLibrary(t)
	pieces = []piece{{name: "Wide", w: 120, h: 44}, {name: "Tall", w: 63, h: 56}}
	g := player{}
	g.tex = e.NewImage(9, 18)
	g.toggleGuide()
	if g.guide || !strings.Contains(g.status, "vertical") {
		t.Fatal("guide on a landscape work")
	}
	g.id = 1
	g.toggleGuide()
	if !g.guide {
		t.Fatal("guide did not turn on")
	}
}

func testFace(t *testing.T) font.Face {
	t.Helper()
	f, err := opentype.Parse(mono)
	if err != nil {
		t.Fatal(err)
	}
	face, err := opentype.NewFace(f, &opentype.FaceOptions{Size: 15, DPI: 72, Hinting: font.HintingFull})
	if err != nil {
		t.Fatal(err)
	}
	return face
}

func TestExportSizes(t *testing.T) {
	for _, tc := range []struct {
		p          piece
		w, h, step int
		box        [4]int
	}{
		{piece{w: 60, h: 53}, 1080, 1920, 2, [4]int{0, 6, 1080, 1914}},
		{piece{w: 63, h: 56}, 1080, 1920, 2, [4]int{0, 0, 1080, 1920}},
		{piece{w: 120, h: 44}, 1920, 1080, 2, [4]int{223, 0, 1696, 1080}},
	} {
		w, h, step, box := exportSize(tc.p, 0, 0)
		if w != tc.w || h != tc.h || step != tc.step || box.Min.X != tc.box[0] || box.Min.Y != tc.box[1] || box.Max.X != tc.box[2] || box.Max.Y != tc.box[3] {
			t.Fatalf("%dx%d: %d %d %d %v", tc.p.w, tc.p.h, w, h, step, box)
		}
	}
}

func TestExportWork(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "tall.rwl")
	cols, rows, frames, fps := 9, 8, 3, 30
	var cells bytes.Buffer
	for n := 0; n < frames*cols*rows; n++ {
		binary.Write(&cells, binary.LittleEndian, uint16('█'))
		cells.Write([]byte{byte(n), 40, 200})
	}
	pcm := bytes.Repeat([]byte{1, 2, 3, 4}, 48000*frames/fps)
	manifest, _ := json.Marshal(map[string]any{"version": 1, "title": "Tall test", "cols": cols, "rows": rows,
		"fps": fps, "frames": frames, "background": "#101418", "audio": "audio.pcm"})
	var archive bytes.Buffer
	z := zip.NewWriter(&archive)
	for name, data := range map[string][]byte{"manifest.json": manifest, "frames.bin": cells.Bytes(), "audio.pcm": pcm} {
		f, _ := z.Create(name)
		f.Write(data)
	}
	z.Close()
	if err := os.WriteFile(path, archive.Bytes(), 0o644); err != nil {
		t.Fatal(err)
	}
	out := filepath.Join(dir, "out")
	var stdout, stderr bytes.Buffer
	if code := exportCommand(testFace(t), []string{path, out}, &stdout, &stderr); code != 0 {
		t.Fatal(code, stderr.String())
	}
	for n := 0; n < frames; n++ {
		f, err := os.Open(filepath.Join(out, "frame-000"+string(rune('0'+n))+".png"))
		if err != nil {
			t.Fatal(err)
		}
		img, err := png.Decode(f)
		f.Close()
		if err != nil || img.Bounds().Dx() != 1080 || img.Bounds().Dy() != 1920 {
			t.Fatal("frame", n, err)
		}
	}
	wav, err := os.ReadFile(filepath.Join(out, "audio.wav"))
	if err != nil || len(wav) != 44+len(pcm) || string(wav[:4]) != "RIFF" || !bytes.Equal(wav[44:], pcm) {
		t.Fatal("wav", err, len(wav))
	}
	if note, err := os.ReadFile(filepath.Join(out, "export.txt")); err != nil || !strings.Contains(string(note), "3 frames at 30 fps") {
		t.Fatal("export.txt", err)
	}
	// A second export into the same folder removes stale frames from a
	// longer earlier export, and leaves unrelated files alone.
	for _, name := range []string{"frame-0099.png", "keep.txt", "frame-notes.png"} {
		if err := os.WriteFile(filepath.Join(out, name), []byte("x"), 0o644); err != nil {
			t.Fatal(err)
		}
	}
	if code := exportCommand(testFace(t), []string{path, out}, &stdout, &stderr); code != 0 {
		t.Fatal(code, stderr.String())
	}
	if _, err := os.Stat(filepath.Join(out, "frame-0099.png")); !os.IsNotExist(err) {
		t.Fatal("stale frame survived")
	}
	for _, name := range []string{"keep.txt", "frame-notes.png", "frame-0002.png", "export.txt"} {
		if _, err := os.Stat(filepath.Join(out, name)); err != nil {
			t.Fatal(name, err)
		}
	}
	if code := exportCommand(testFace(t), []string{path}, &stdout, &stderr); code != 2 {
		t.Fatal("missing folder must be refused")
	}
	if code := exportCommand(testFace(t), []string{path, out, "-size", "huge"}, &stdout, &stderr); code != 2 {
		t.Fatal("bad size must be refused")
	}
}

func TestPortraitCaptureResize(t *testing.T) {
	g := player{view: view{full: true, capture: true, nav: true, guide: true}}
	for _, size := range [][2]int{{360, 640}, {1080, 1920}, {1920, 1080}, {540, 954}} {
		w, h := g.Layout(size[0], size[1])
		l, top, r, b := g.artArea()
		if w != size[0] || h != size[1] || l != 0 || top != 0 || r != w || b != h {
			t.Fatal(size, l, top, r, b)
		}
	}
	now := time.Now()
	g.artInput(now, 530, 10, true)
	if g.artExitHit(now, 530, 10) {
		t.Fatal("invisible exit button intercepted a click")
	}
	g.full, g.capture = false, false
	if w, h := g.Layout(360, 640); w != 640 || h != 640 {
		t.Fatal(w, h)
	}
}

func TestAudioFrameBoundaries(t *testing.T) {
	withLibrary(t)
	pieces = []piece{{fps: 30, count: 720}}
	g := player{view: view{paused: true}}
	for _, fps := range []int{15, 20, 29, 30} {
		pieces[0].fps = fps
		for i := 0; i <= 720; i++ {
			if err := g.seekFrame(i); err != nil {
				t.Fatal(err)
			}
			sample := int64(g.elapsed()) * 48000 / int64(time.Second)
			if sample != int64((i*48000+fps-1)/fps) || g.frame() != i%720 {
				t.Fatal(fps, i, sample, g.frame())
			}
		}
	}
}

// These expectations use rendered dimensions, independent of repository names.
// The legacy repository check above stays until release validation.
func TestDisplayLayoutModes(t *testing.T) {
	withLibrary(t)
	// At 9 x 18 pixels per cell, 80 columns and 40 rows are square.
	pieces = []piece{
		{w: 79, h: 40}, {w: 81, h: 40}, {w: 80, h: 40}, {w: 30, h: 40},
	}
	g := player{view: view{nav: true}}
	g.tex = e.NewImage(9, 18)
	defer g.tex.Deallocate()
	g.Layout(1180, 860)
	for id, tall := range []bool{true, false, false, true} {
		g.id = id
		for step, mode := range []displayLayout{layoutAuto, layoutPortrait, layoutLandscape, layoutAuto} {
			if step > 0 {
				g.cycleLayout()
			}
			side := mode == layoutPortrait || mode == layoutAuto && tall
			if g.layout != mode || g.sideBySide() != side || pieces[id].tall() != tall {
				t.Fatalf("work %d mode %d: side=%t tall=%t", id, mode, g.sideBySide(), pieces[id].tall())
			}
			left, top, right, bottom := g.artArea()
			sx, sy := g.sourceOrigin()
			bar := g.timeline()
			if left != g.left() || top != 38 || bar.left != left+168 || bar.right != right-14 || bar.y != bottom+18 {
				t.Fatal("misaligned timeline", id, mode, bar)
			}
			if side {
				if sx != right || sy != 36 || bottom != g.h-40 || g.w-sx < minSource {
					t.Fatal("right pane", id, mode, sx, sy)
				}
			} else if sx != left || sy != bottom+40 || right != g.w || sy != g.split() {
				t.Fatal("lower pane", id, mode, sx, sy)
			}
			if !slices.Equal(g.order(), []int{1, 2, 0, 3}) {
				t.Fatal("layout changed library groups", g.order())
			}
			w, h, _, _ := exportSize(pieces[id], 0, 0)
			if tall && (w != 1080 || h != 1920) || !tall && (w != 1920 || h != 1080) {
				t.Fatal("export dimensions", id, mode, w, h)
			}
			g.full = true
			if g.sideBySide() {
				t.Fatal("unexpected fullscreen layout")
			}
			if x, y, r, b := g.artArea(); x != 0 || y != 0 || r != g.w || b != g.h {
				t.Fatal("fullscreen bounds")
			}
			g.full = false
		}
	}
}

func TestPortraitOverrideSmallWindow(t *testing.T) {
	withLibrary(t)
	pieces = []piece{{w: 60, h: 53}}
	g := player{view: view{nav: true, navWidth: 280}}
	g.tex = e.NewImage(9, 18)
	defer g.tex.Deallocate()
	g.Layout(640, 420)
	if g.sideBySide() {
		t.Fatal("auto should stack")
	}
	g.cycleLayout()
	for _, width := range []int{640, 688, 800, 1030, 1031, 1180} {
		g.Layout(width, 420)
		for mode := layoutAuto; mode < layoutCount; mode++ {
			g.layout = mode
			b := g.toolbar()
			if b.layout+9*len(b.layoutLabel) > min(width, b.guide) || b.theme+9*len(b.themeLabel) > b.layout {
				t.Fatal("toolbar overlap", width, b)
			}
		}
		g.layout = layoutPortrait
		sx, _ := g.sourceOrigin()
		if !g.sideBySide() || sx-g.left() < minArt || width-sx < 272 || g.timeline().right >= sx {
			t.Fatal(width, g.left(), sx, g.timeline())
		}
	}
	g.Layout(640, 420)
	g.cycleLayout()
	if g.left() != 280 || g.sideBySide() {
		t.Fatal("library width was not restored")
	}
}

func TestUnregisteredPortraitPlayback(t *testing.T) {
	withLibrary(t)
	// Give a real stereo package an unfamiliar name outside the repository.
	data, err := os.ReadFile("../glass-and-grain/glass-and-grain.rwl")
	if err != nil {
		t.Fatal(err)
	}
	dir := t.TempDir()
	path := filepath.Join(dir, "new-submission.rwl")
	if err := os.WriteFile(path, data, 0600); err != nil {
		t.Fatal(err)
	}
	if skipped, err := discover(dir); err != nil || skipped != 0 || len(pieces) != 1 {
		t.Fatal(skipped, err, len(pieces))
	}
	g := player{view: view{nav: true}}
	g.Layout(1180, 860)
	if err := g.selectPiece(0); err != nil {
		t.Fatal(err)
	}
	defer g.stopTrack()
	defer g.tex.Deallocate()
	if !g.sideBySide() || g.sound == nil {
		t.Fatal("expected automatic portrait with audio")
	}
	g.togglePause()
	if err := g.seekFrame(73); err != nil {
		t.Fatal(err)
	}
	sound, tex, start := g.sound, g.tex, g.start
	if err := os.Remove(path); err != nil {
		t.Fatal(err)
	}
	for _, side := range []bool{true, false, true} {
		g.cycleLayout()
		if g.sideBySide() != side || g.sound != sound || g.tex != tex || g.start != start || !g.paused || g.frame() != 73 {
			t.Fatal("layout changed loaded work or transport", g.layout, g.frame())
		}
	}
}
