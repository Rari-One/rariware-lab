package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/binary"
	"fmt"
	"hash/crc32"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func recordings(t *testing.T) (pcm, ogg []byte) {
	t.Helper()
	ogg, err := base64.StdEncoding.DecodeString(testOgg48kStereo3Frames)
	if err != nil {
		t.Fatal(err)
	}
	return bytes.Repeat([]byte{1, 2, 3, 4}, 4800), ogg
}
func labFixture(t *testing.T) string {
	t.Helper()
	b, err := os.ReadFile("examples/pulse.lab.txt")
	if err != nil {
		t.Fatal(err)
	}
	return string(b)
}
func v1Sound(t *testing.T, ext string, b []byte) string {
	return writeTestRWL(t, manifest{Version: 1, Title: "Sound", Cols: 1, Rows: 1, FPS: 30, Frames: 3, Background: "#000000", Audio: "audio." + ext}, blankFrames(1, 1, 3, 'A'), map[string][]byte{"audio." + ext: b})
}
func TestLabSound(t *testing.T) {
	pcm, ogg := recordings(t)
	for ext, a := range map[string][]byte{"ogg": ogg, "pcm": pcm} {
		t.Run(ext, func(t *testing.T) {
			dir := t.TempDir()
			dst := filepath.Join(dir, "sound.labp")
			track := filepath.Join(dir, "secret."+ext)
			putPackage(t, track, a)
			if err := packSource("examples/pulse.lab.txt", track, dst); err != nil {
				t.Fatal(err)
			}
			raw, err := os.ReadFile(dst)
			if err != nil {
				t.Fatal(err)
			}
			if !bytes.Equal(raw[32:], append([]byte(labFixture(t)), a...)) {
				t.Fatal("changed or extra data")
			}
			if err = packSource("examples/pulse.lab.txt", track, dst); err == nil {
				t.Fatal("overwrote existing file")
			}
			v, err := readPackage(v1Sound(t, ext, a))
			if err != nil {
				t.Fatal(err)
			}
			w, err := readPackage(dst)
			if err != nil || !bytes.Equal(v.pcm, w.pcm) || len(w.pcm) != 19200 || len(w.markers) != 2 || len(w.first) != 64*48*4 {
				t.Fatal(err)
			}
			exp := t.TempDir()
			if _, err := exportWork(testFace(t), dst, exp, 0, 0); err != nil {
				t.Fatal(err)
			}
			wav, err := os.ReadFile(filepath.Join(exp, "audio.wav"))
			if err != nil || !bytes.Equal(wav, wavFile(v.pcm)) {
				t.Fatal("v1 WAV parity", err)
			}
			p, err := inspectPackage(context.Background(), dst, false)
			if err != nil || p.plan != nil || p.first != nil || p.pcm != nil || p.w != 64 {
				t.Fatal("probe", err)
			}
			if err = packSource("examples/pine.lab.txt", track, filepath.Join(dir, "wrong.labp")); err == nil {
				t.Fatal("wrong duration")
			}
			for _, i := range []int{0, 8, 9, 10, 12, 16, 20, 24, 28, 32, len(raw) - 1} {
				b := bytes.Clone(raw)
				b[i] ^= 128
				le := binary.LittleEndian
				if i < 28 {
					le.PutUint32(b[28:], crc32.ChecksumIEEE(b[:28]))
				}
				putPackage(t, dst, b)
				if _, err = readPackage(dst); err == nil {
					t.Fatal("accepted change", i)
				}
			}
			for _, bad := range [][]byte{raw[:31], raw[:len(raw)-1], append(bytes.Clone(raw), 0)} {
				putPackage(t, dst, bad)
				if _, err = readPackage(dst); err == nil {
					t.Fatal("length")
				}
			}
			if ext == "ogg" {
				b := bytes.Clone(raw)
				b[len(b)-1] ^= 1
				binary.LittleEndian.PutUint32(b[24:], crc32.ChecksumIEEE(b[len(b)-len(a):]))
				binary.LittleEndian.PutUint32(b[28:], crc32.ChecksumIEEE(b[:28]))
				putPackage(t, dst, b)
				if _, err = readPackage(dst); err == nil {
					t.Fatal("invalid inner Ogg")
				}
			}
		})
	}
}
func TestLabPackReject(t *testing.T) {
	dir := t.TempDir()
	src := filepath.Join(dir, "test.lab.txt")
	dst := filepath.Join(dir, "bad.labp")
	putPackage(t, src, []byte(labFixture(t)))
	for i, b := range [][]byte{make([]byte, 19199), make([]byte, 19201), append([]byte("RIFF"), make([]byte, 19196)...), make([]byte, 19200)} {
		path := filepath.Join(dir, fmt.Sprintf("sound%d.pcm", i))
		if i == 3 {
			path += ".ogg"
		}
		putPackage(t, path, b)
		if packSource(src, path, dst) == nil {
			t.Fatal(i)
		}
		if _, err := os.Lstat(dst); !os.IsNotExist(err) {
			t.Fatal("partial output")
		}
	}
	for _, s := range []string{"lab 2", strings.Repeat(" ", sourceLimit+1), strings.Replace(labFixture(t), "30 fps", "11 fps", 1) + "bad"} {
		putPackage(t, src, []byte(s))
		if _, err := readPackage(src); err == nil {
			t.Fatal("invalid text")
		}
	}
	if err := packSource(dir, dir, dst); err == nil {
		t.Fatal("directory")
	}
}
