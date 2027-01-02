package main

import (
	"bytes"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestSourceLabelsAndPreview(t *testing.T) {
	withLibrary(t)
	dir := t.TempDir()
	src := "examples/pulse.lab.txt"
	_, ogg := recordings(t)
	track := filepath.Join(dir, "signal.ogg")
	putPackage(t, track, ogg)
	pack := filepath.Join(dir, "revision.labp")
	if err := packSource(src, track, pack); err != nil {
		t.Fatal(err)
	}
	for i, path := range []string{src, pack} {
		w, err := readPackage(path)
		if err != nil {
			t.Fatal(err)
		}
		if w.name != "Signal" || !strings.Contains(w.sources[0], filepath.Base(path)) || w.markers[0].File != w.sources[0] {
			t.Fatal(w.piece)
		}
		pieces = append(pieces, w.piece)
		folder := t.TempDir()
		if _, err = exportWork(testFace(t), path, folder, 0, 0); err != nil {
			t.Fatal(err)
		}
		dst := filepath.Join(folder, "preview.png")
		if err = previewFrame(path, "2", dst); err != nil {
			t.Fatal(err)
		}
		if previewFrame(path, "0", dst) == nil {
			t.Fatal("overwritten")
		}
		expected, err := os.ReadFile(filepath.Join(folder, "frame-0002.png"))
		if err != nil {
			t.Fatal(err)
		}
		actual, err := os.ReadFile(dst)
		if err != nil || !bytes.Equal(expected, actual) {
			t.Fatal(i, err)
		}
		for _, bad := range []string{"-1", "3", "0.5", "65536"} {
			if previewFrame(path, bad, filepath.Join(folder, "bad.png")) == nil {
				t.Fatal(bad)
			}
		}
		if _, err = os.Stat(filepath.Join(folder, "bad.png")); !os.IsNotExist(err) {
			t.Fatal("partial preview")
		}
	}
	g := player{}
	g.layoutCards()
	for i, label := range []string{"[Text]", "[Packed]"} {
		if !strings.Contains(strings.Join(g.cards[i].lines, " "), label) {
			t.Fatal(g.cards)
		}
	}
}
