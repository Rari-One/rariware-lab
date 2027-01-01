package main

import (
	"bytes"
	"fmt"

	"encoding/binary"

	e "github.com/hajimehoshi/ebiten/v2"

	"golang.org/x/image/font"
	"golang.org/x/image/font/opentype"
	"golang.org/x/image/math/fixed"
	"image"
	"image/color"

	_ "embed"
	"os"
	"path/filepath"
)

//go:embed fonts/JetBrainsMono-Regular.ttf
var mono []byte

type player struct {
	stream  *rasterReader
	damaged bool
	upload  bool
	loading
	id, last int
	view
	raw, pixels []byte
	tex         *e.Image
	masks       map[rune]*image.Alpha
	face        font.Face
}

// proceduralGlyphs provides crisp 9x18 alpha masks for celestial and decorative
// symbols that are absent from the bundled JetBrains Mono font (where they
// would otherwise draw as missing-glyph boxes). Shading levels: '.'=0, ':'=85,
// '+'=170, '#'=255. Existing font glyphs are untouched for backward parity.
var proceduralGlyphs = map[rune][18]string{
	'✦': { // U+2726 Black Four Pointed Star
		".........",
		".........",
		"....:....",
		"....+....",
		"....#....",
		"...+#+...",
		"...###...",
		"..+###+..",
		":#######:",
		"..+###+..",
		"...###...",
		"...+#+...",
		"....#....",
		"....+....",
		"....:....",
		".........",
		".........",
		".........",
	},
	'✧': { // U+2727 White Four Pointed Star
		".........",
		".........",
		"....:....",
		"....+....",
		"....#....",
		"...+#+...",
		"...#:#...",
		"..+#.#+..",
		":+#...#+:",
		"..+#.#+..",
		"...#:#...",
		"...+#+...",
		"....#....",
		"....+....",
		"....:....",
		".........",
		".........",
		".........",
	},
	'✴': { // U+2734 Eight Pointed Pinwheel Star
		".........",
		".........",
		".........",
		"....+....",
		".+..#..+.",
		"..+.#.+..",
		"...###...",
		"...###...",
		"+#######+",
		"...###...",
		"...###...",
		"..+.#.+..",
		".+..#..+.",
		"....+....",
		".........",
		".........",
		".........",
		".........",
	},
	'❖': { // U+2756 Black Diamond Minus White X
		".........",
		".........",
		".........",
		"....#....",
		"...###...",
		"....#....",
		".........",
		".#.....#.",
		"###...###",
		".#.....#.",
		".........",
		"....#....",
		"...###...",
		"....#....",
		".........",
		".........",
		".........",
		".........",
	},
	'★': { // U+2605 Black Star
		".........",
		".........",
		".........",
		"....#....",
		"...+#+...",
		"...###...",
		"#########",
		".+#####+.",
		"..#####..",
		"..#####..",
		".###.###.",
		".##...##.",
		":+.....+:",
		".........",
		".........",
		".........",
		".........",
		".........",
	},
	'☆': { // U+2606 White Star
		".........",
		".........",
		".........",
		"....#....",
		"...+#+...",
		"...#.#...",
		"###...###",
		".+#...#+.",
		"..#...#..",
		"..#...#..",
		".#+#.#+#.",
		".#+...+#.",
		":+.....+:",
		".........",
		".........",
		".........",
		".........",
		".........",
	},
}

func (g *player) mask(ch rune) *image.Alpha {
	if a := g.masks[ch]; a != nil {
		return a
	}
	a := image.NewAlpha(image.Rect(0, 0, 9, 18))
	switch {
	case ch >= 0x2800 && ch <= 0x28ff:
		bits := [4][2]int{{1, 8}, {2, 16}, {4, 32}, {64, 128}}
		for j, r := range bits {
			for i, b := range r {
				if int(ch-0x2800)&b != 0 {
					for y := 0; y < 2; y++ {
						for x := 0; x < 2; x++ {
							a.SetAlpha(1+5*i+x, 2+4*j+y, color.Alpha{255})
						}
					}
				}
			}
		}
	case ch >= '▁' && ch <= '█' || ch == '▀':
		for y := 0; y < 18; y++ {
			if (ch == '▀' && y < 9) || (ch != '▀' && y >= 18-(int(ch-'▁'+1)*18+4)/8) {
				for x := 0; x < 9; x++ {
					a.SetAlpha(x, y, color.Alpha{255})
				}
			}
		}
	default:
		if rows, ok := proceduralGlyphs[ch]; ok {
			for y, row := range rows {
				for x := 0; x < len(row) && x < 9; x++ {
					var v uint8
					switch row[x] {
					case ':':
						v = 85
					case '+':
						v = 170
					case '#':
						v = 255
					}
					if v > 0 {
						a.SetAlpha(x, y, color.Alpha{v})
					}
				}
			}
		} else {
			d := font.Drawer{Dst: a, Src: image.White, Face: g.face, Dot: fixed.P(0, 14)}
			d.DrawString(string(ch))
		}
	}
	g.masks[ch] = a
	return a
}

// paintCell draws cell i of a frame into an RGBA pixel buffer that is
// cols cells wide: the glyph mask blends the cell's ink over the background.
// The player and the frame exporter share it, so exports match the screen.
func paintCell(pixels []byte, cols, i int, v []byte, a *image.Alpha, bg [3]byte) {
	for y := 0; y < 18; y++ {
		base := ((i/cols*18+y)*cols*9 + i%cols*9) * 4
		for x := 0; x < 9; x++ {
			alpha := int(a.Pix[y*9+x])
			for k := 0; k < 3; k++ {
				pixels[base+x*4+k] = byte((int(v[2+k])*alpha + int(bg[k])*(255-alpha) + 127) / 255)
			}
			pixels[base+x*4+3] = 255
		}
	}
}

func (g *player) paint() {
	p := pieces[g.id]
	if p.raster {
		// Updates can outnumber draws. Only queue a texture upload when
		// presenting, even during rapid switching or a minimized window.
		if g.upload {
			g.tex.WritePixels(g.pixels)
			g.upload = false
		}
		return
	}
	n := g.frame()
	if n != g.last {
		stride := p.w * p.h * 5
		f := g.raw[n*stride : (n+1)*stride]
		for i := 0; i < p.w*p.h; i++ {
			v := f[i*5:]
			if g.last >= 0 && bytes.Equal(v[:5], g.raw[g.last*stride+i*5:g.last*stride+i*5+5]) {
				continue
			}
			paintCell(g.pixels, p.w, i, v, g.mask(rune(binary.LittleEndian.Uint16(v))), p.bg)
		}
		g.tex.WritePixels(g.pixels)
		g.last = n
	}
}
func main() {
	f, err := opentype.Parse(mono)
	if err != nil {
		panic(err)
	}
	face, err := opentype.NewFace(f, &opentype.FaceOptions{Size: 15, DPI: 72, Hinting: font.HintingFull})
	if err != nil {
		panic(err)
	}
	if len(os.Args) > 1 && os.Args[1] == "-verify" {
		if len(os.Args) != 3 {
			fmt.Fprintln(os.Stderr, "usage: lab-player -verify <work.rwl|work.rwl2> (.rwl2 is experimental)")
			os.Exit(2)
		}
		if _, err := readPackage(os.Args[2]); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		return
	}
	if len(os.Args) > 1 && os.Args[1] == "-export" {
		// Headless: no window, no sound device. See export.go.
		os.Exit(exportCommand(face, os.Args[2:], os.Stdout, os.Stderr))
	}
	g := player{face: face, masks: map[rune]*image.Alpha{}}
	exe, err := os.Executable()
	if err != nil {
		panic(err)
	}
	g.libraryDir = filepath.Join(filepath.Dir(exe), "artworks")
	g.beginScan(os.Args[1:])
	defer g.closeLibrary()
	defer g.stopTrack()
	g.nav = true
	setWindowIcon()
	e.SetWindowTitle("RariWare Lab Player")
	e.SetWindowSize(1180, 860)
	e.SetWindowResizingMode(e.WindowResizingModeEnabled)
	if err = e.RunGameWithOptions(&g, &e.RunGameOptions{X11ClassName: "lab-player", X11InstanceName: "lab-player"}); err != nil {
		panic(err)
	}
}
