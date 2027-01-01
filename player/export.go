package main

import (
	"bytes"
	"context"
	"encoding/binary"
	"fmt"
	"image"
	"image/color"
	"image/png"
	"io"
	"math"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"sync"

	"golang.org/x/image/draw"
	"golang.org/x/image/font"
)

// Frame export turns a work into numbered PNG images and a WAV file, for editing.
// It reads the package and writes files into the folder it is given.
//
//	lab-player -export <work.rwl|work.rwl2> <output folder> [-size WIDTHxHEIGHT]
//
// RGB defaults to native size. Cell works default to 1080x1920 for
// vertical and 1920x1080 otherwise. Each work fits its own background.

const exportUsage = "usage: lab-player -export <work.rwl|work.rwl2> <output folder> [-size WIDTHxHEIGHT] (.rwl2 is experimental)"

func exportCommand(face font.Face, args []string, out, errOut io.Writer) int {
	if len(args) != 2 && !(len(args) == 4 && args[2] == "-size") {
		fmt.Fprintln(errOut, exportUsage)
		return 2
	}
	w, h := 0, 0
	if len(args) == 4 {
		if n, err := fmt.Sscanf(args[3], "%dx%d", &w, &h); err != nil || n != 2 || w < 16 || h < 16 || w > 4096 || h > 4096 {
			fmt.Fprintln(errOut, "size must look like 1080x1920, each side 16 to 4096 pixels")
			return 2
		}
	}
	report, err := exportWork(face, args[0], args[1], w, h)
	if err != nil {
		fmt.Fprintln(errOut, "export failed:", err)
		return 1
	}
	fmt.Fprint(out, report)
	return 0
}

// exportSize picks the output size and how the native frame maps into it:
// the scale that fits, the whole-number nearest-neighbour step taken first
// (so cell edges and Braille dots stay sharp), and the centred target box.
func exportSize(p piece, w, h int) (int, int, int, image.Rectangle) {
	if w == 0 {
		if p.raster {
			w, h = p.native()
		} else {
			w, h = 1920, 1080
			if p.tall() {
				w, h = 1080, 1920
			}
		}
	}
	nw, nh := p.native()
	fit := math.Min(float64(w)/float64(nw), float64(h)/float64(nh))
	step := max(1, int(math.Ceil(fit-1e-9)))
	if p.raster {
		step = 1
	}
	tw, th := int(math.Round(float64(nw)*fit)), int(math.Round(float64(nh)*fit))
	if p.raster {
		tw, th = max(1, tw), max(1, th)
	}
	x, y := (w-tw)/2, (h-th)/2
	return w, h, step, image.Rect(x, y, x+tw, y+th)
}

func exportWork(face font.Face, path, dir string, w, h int) (string, error) {
	ctx := context.Background()
	work, err := inspectPackage(ctx, path, true)
	if err != nil {
		return "", err
	}
	defer work.stream.close()
	if err := work.verify(ctx); err != nil {
		return "", err
	}
	p := work.piece
	w, h, step, box := exportSize(p, w, h)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return "", err
	}
	if err := clearExport(dir); err != nil {
		return "", err
	}
	// Build every glyph mask first, one at a time: the font face is not
	// safe to share between goroutines, but the finished masks are.
	g := player{face: face, masks: map[rune]*image.Alpha{}}
	stride := p.w * p.h * 5
	for i := 0; i < len(work.raw); i += 5 {
		g.mask(rune(binary.LittleEndian.Uint16(work.raw[i:])))
	}
	workers := min(8, max(1, runtime.NumCPU()))
	if p.raster {
		workers = 1
	}
	errs := make([]error, workers)
	var wg sync.WaitGroup
	for id := 0; id < workers; id++ {
		wg.Add(1)
		go func(id int) {
			defer wg.Done()
			errs[id] = exportFrames(&g, work, dir, w, h, step, box, id, workers, stride)
		}(id)
	}
	wg.Wait()
	for _, err := range errs {
		if err != nil {
			return "", err
		}
	}
	if len(work.pcm) > 0 {
		if err := os.WriteFile(filepath.Join(dir, "audio.wav"), wavFile(work.pcm), 0o644); err != nil {
			return "", err
		}
	}
	report := fmt.Sprintf("%s\n%d frames at %d fps (%s), %dx%d pixels, written to %s\n", p.name, p.count, p.fps,
		clockLabel(p.count, p.fps), w, h, dir)
	if len(work.pcm) > 0 {
		report += "Sound: audio.wav, 48 kHz stereo, exactly one loop.\n"
	}
	report += "Sequence starts at frame-0000.png. Use the frame rate above when importing.\n"
	// export.txt is written last, so its presence means the export finished.
	if err := os.WriteFile(filepath.Join(dir, "export.txt"), []byte(report), 0o644); err != nil {
		return "", err
	}
	return report, nil
}

// clearExport removes what an earlier export left in dir, so a shorter
// work exported into the same folder cannot pick up stale frames. It
// deletes only regular files named exactly like export output:
// frame-NNNN.png (four digits), audio.wav and export.txt. Anything else in
// the folder is left alone.
func clearExport(dir string) error {
	entries, err := os.ReadDir(dir)
	if err != nil {
		return err
	}
	for _, entry := range entries {
		name := entry.Name()
		frame := len(name) == len("frame-0000.png") && strings.HasPrefix(name, "frame-") &&
			strings.HasSuffix(name, ".png") && strings.Trim(name[6:10], "0123456789") == ""
		if !entry.Type().IsRegular() || !(frame || name == "audio.wav" || name == "export.txt") {
			continue
		}
		if err := os.Remove(filepath.Join(dir, name)); err != nil {
			return err
		}
	}
	return nil
}

// exportFrames renders every workers-th frame, starting at frame first,
// with its own buffers. Masks are only read here.
func exportFrames(g *player, work loaded, dir string, w, h, step int, box image.Rectangle, first, workers, stride int) error {
	p := work.piece
	nw, nh := p.native()
	native := image.NewRGBA(image.Rect(0, 0, nw, nh))
	big := native
	if step > 1 {
		big = image.NewRGBA(image.Rect(0, 0, nw*step, nh*step))
	}
	canvas := image.NewRGBA(image.Rect(0, 0, w, h))
	bg := color.RGBA{p.bg[0], p.bg[1], p.bg[2], 255}
	encoder := png.Encoder{CompressionLevel: png.BestSpeed}
	for n := first; n < p.count; n += workers {
		if p.raster {
			if err := work.stream.decode(n); err != nil {
				return err
			}
			work.stream.rgba(native.Pix)
		} else {
			frame := work.raw[n*stride : (n+1)*stride]
			for i := 0; i < p.w*p.h; i++ {
				v := frame[i*5:]
				paintCell(native.Pix, p.w, i, v, g.masks[rune(binary.LittleEndian.Uint16(v))], p.bg)
			}
		}
		if step > 1 {
			draw.NearestNeighbor.Scale(big, big.Bounds(), native, native.Bounds(), draw.Src, nil)
		}
		draw.Draw(canvas, canvas.Bounds(), &image.Uniform{bg}, image.Point{}, draw.Src)
		if box.Dx() == big.Bounds().Dx() && box.Dy() == big.Bounds().Dy() {
			draw.Draw(canvas, box, big, image.Point{}, draw.Src)
		} else if p.raster && box.Dx()%nw == 0 && box.Dy()%nh == 0 {
			draw.NearestNeighbor.Scale(canvas, box, native, native.Bounds(), draw.Src, nil)
		} else {
			// Bilinear is enough here: the sharp nearest-neighbour step has
			// already been taken, so this only trims the last few percent.
			draw.ApproxBiLinear.Scale(canvas, box, big, big.Bounds(), draw.Src, nil)
		}
		var buf bytes.Buffer
		if err := encoder.Encode(&buf, canvas); err != nil {
			return err
		}
		if err := os.WriteFile(filepath.Join(dir, fmt.Sprintf("frame-%04d.png", n)), buf.Bytes(), 0o644); err != nil {
			return err
		}
	}
	return nil
}

// wavFile wraps the package's PCM (signed 16-bit little-endian stereo at
// 48 kHz) in a standard 44-byte WAV header.
func wavFile(pcm []byte) []byte {
	var b bytes.Buffer
	put := func(v any) { binary.Write(&b, binary.LittleEndian, v) }
	b.WriteString("RIFF")
	put(uint32(36 + len(pcm)))
	b.WriteString("WAVEfmt ")
	put(uint32(16))
	put(uint16(1))         // PCM
	put(uint16(2))         // channels
	put(uint32(48000))     // sample rate
	put(uint32(48000 * 4)) // bytes per second
	put(uint16(4))         // bytes per sample frame
	put(uint16(16))        // bits per sample
	b.WriteString("data")
	put(uint32(len(pcm)))
	b.Write(pcm)
	return b.Bytes()
}
