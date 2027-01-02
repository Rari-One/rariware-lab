package main

import (
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/hajimehoshi/ebiten/v2/audio"
)

func TestAudioDiagnostic(t *testing.T) {
	cause := errors.New("audio: audio error: oto: initialization failed")
	if err := playbackError(cause); !errors.Is(err, cause) || !strings.Contains(err.Error(), "-silent") {
		t.Fatal(err)
	}
	other := errors.New("graphics device lost")
	if playbackError(other) != other {
		t.Fatal("misreported unrelated failure")
	}
}

func TestSilentPlayback(t *testing.T) {
	withLibrary(t)
	g := player{silent: true}
	defer func() {
		g.closeLibrary()
		if g.tex != nil {
			g.tex.Deallocate()
		}
	}()
	pcm, ogg := recordings(t)
	dir := t.TempDir()
	for ext, data := range map[string][]byte{"ogg": ogg, "pcm": pcm} {
		track := filepath.Join(dir, "signal."+ext)
		dst := track + ".labp"
		putPackage(t, track, data)
		if err := packSource("examples/pulse.lab.txt", track, dst); err != nil {
			t.Fatal(err)
		}
		for _, path := range []string{v1Sound(t, ext, data), dst} {
			w, err := readPackage(path)
			if err != nil || len(w.pcm) != 19200 {
				t.Fatal(err)
			}
			err = g.activate(len(pieces), w, func([]byte) (*audio.Player, error) { t.Fatal("opened backend in silent mode"); return nil, nil })
			if err != nil || g.sound != nil || !strings.Contains(g.status, "Silent mode") {
				t.Fatal(err, g.status)
			}
			g.start = time.Now().Add(-time.Second)
			if g.elapsed() < time.Second {
				t.Fatal("clock did not advance")
			}
			g.togglePause()
			if err := g.seekFrame(2); err != nil || g.frame() != 2 {
				t.Fatal(err)
			}
			g.since += time.Second/30 + 1
			if g.frame() != 0 {
				t.Fatal("wrap")
			}
		}
		old := g.tex
		b, err := os.ReadFile(dst)
		if err != nil {
			t.Fatal(err)
		}
		putPackage(t, dst, b[:len(b)-1])
		g.openPath(dst)
		waitForLoad(t, &g)
		if !g.failed[g.id] || g.tex != old || !g.paused {
			t.Fatal("invalid audio accepted")
		}
	}
}
