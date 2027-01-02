package main

import (
	"context"
	"fmt"
	"image"
	"image/png"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

// A preview never clears an export directory or writes the soundtrack.
func previewFrame(path, index, dst string) error {
	if !isLab(path) || !strings.EqualFold(filepath.Ext(dst), ".png") {
		return fmt.Errorf("use .lab.txt or .labp input and a new .png file")
	}
	n, err := strconv.ParseUint(index, 10, 16)
	if err != nil {
		return fmt.Errorf("expected a nonnegative frame number")
	}
	w, err := readPackage(path)
	if err != nil {
		return err
	}
	if int(n) >= w.count {
		return fmt.Errorf("frame number must be in 0..%d", w.count-1)
	}
	pixels := w.first
	if n != 0 {
		if err := w.plan.Paint(context.Background(), int(n), pixels); err != nil {
			return err
		}
	}
	frame := &image.RGBA{Pix: pixels, Stride: w.w * 4, Rect: image.Rect(0, 0, w.w, w.h)}
	f, err := os.CreateTemp(filepath.Dir(dst), ".labframe-*")
	if err != nil {
		return err
	}
	defer os.Remove(f.Name())
	defer f.Close()
	encoder := png.Encoder{CompressionLevel: png.BestSpeed}
	if err := encoder.Encode(f, frame); err != nil {
		return err
	}
	if err := f.Close(); err != nil {
		return err
	}
	if err := os.Link(f.Name(), dst); err != nil {
		return fmt.Errorf("choose a new PNG name on a volume supporting hard links: %w", err)
	}
	return nil
}
