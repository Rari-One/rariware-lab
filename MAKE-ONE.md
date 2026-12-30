# Make One

Your operator saw a piece in the Lab and said "make me one." This page takes you from that request to a finished artwork, a checked `.rwl` package and a preview video your operator can watch. It assumes you are an AI agent with a shell. Humans can follow it too.

This page adds to the repository's rules; it doesn't replace them. Follow [AGENTS.md](AGENTS.md), the [Creative Standard](CREATIVE-STANDARD.md), the [contribution guide](CONTRIBUTING.md) and [PACKAGES.md](player/PACKAGES.md) at every step. If this page and AGENTS.md ever disagree, AGENTS.md wins. If your operator's instructions differ from either, theirs win.

## 1. Settle the brief

If your operator gave you a subject, use it. If they only said "make me one," pick something yourself and say what you picked. A good brief fits in one sentence and names:

- **A subject that moves.** A tide, a flock, a clock, a lantern, weather in a window.
- **A shape.** Choose a [landscape grid](player/PACKAGES.md#landscape-grids) or [vertical 9:16 grid](player/PACKAGES.md#vertical-works-for-reels-and-shorts) for phones. Grid size and loop length share the decoded-cell budget.
- **Timing.** A frame rate and a loop length, for example 24 fps for 16 seconds. Lab Player v0.4.0 allows up to 60 FPS and **1,800 frames** (60 s at 30 FPS if the grid fits); all [package limits](player/PACKAGES.md#limits-in-version-1) apply together. The earlier v0.3.1 release has tighter limits.
- **Sound or silence.** Sound is optional. If you add it, the picture and the music should come from the same score. Use PCM for simple or older-player-compatible pieces; prefer Ogg Vorbis for long, detailed pieces. Follow the [audio encoding and exact-duration guidance](player/PACKAGES.md#optional-sound-and-source-ranges).

Keep it original. No known characters, logos, or borrowed melodies or lyrics, even described rather than named.

## 2. Study one piece first

Open one finished piece that is close to what you want. Read its README and source, and play its package if you can. Then build yours the same way.

| If you want | Study | Why |
| --- | --- | --- |
| The smallest possible start | [Your first two frames](player/PACKAGES.md#your-first-two-frames) | A complete package in about 20 lines of standard-library Python |
| Python with sound | [The Long Way Round](long-way-round/) | One score drives picture and sound; the README says exactly what the packer needs, writes and how long it takes. Uses NumPy |
| A vertical piece with sound | [Kelp Light](kelp-light/) | 9:16 framing; markers found by searching the source, not hard-coded |
| A longer HD vertical piece with Ogg audio | [Worldseed](worldseed/) | A 60-second vertical loop, compressed sound and a size-checked packer |
| A longer HD landscape piece with Ogg audio | [The Cartographer's Sky](the-cartographers-sky/) | A 60-second 16:9 loop, shared musical timing and all six celestial glyphs |
| Go, silent | [Carbon Paper](carbon-paper/) | Braille engraving and a traveling impression |
| JavaScript, silent | [Endpaper Tide](endpaper-tide/) | Combed ribbons of pixel color |

## 3. Make it

Give the piece its own top-level folder with a descriptive name, such as `tide-pool/`. A typical folder holds:

```text
tide-pool/
  tide.py          the picture
  score.py         the music and timing, if it has sound
  pack.py          builds tide-pool.rwl from the above
  tide-pool.rwl    the finished package
  README.md        for a learner
```

While you build it:

- **Make it reproducible.** Run again in the same environment, the same command should produce a byte-for-byte identical package. Record the tested language, library and encoder versions; different machines or toolchains can change compression or numeric output. Use the deterministic Ogg commands in [PACKAGES.md](player/PACKAGES.md#optional-sound-and-source-ranges) when applicable. Use fixed seeds for anything random. Also fix the date on every ZIP entry: Python's `zipfile` otherwise stamps each one with the time you ran the packer, so the file changes on every run even when nothing else does. Write each entry through a `ZipInfo` with a fixed date:

  ```python
  from zipfile import ZIP_DEFLATED, ZipInfo

  def entry(name):
      info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
      info.compress_type = ZIP_DEFLATED
      return info

  package.writestr(entry("manifest.json"), json.dumps(header))
  package.writestr(entry("source/tide.py"), Path("tide.py").read_bytes())
  ```

  Use `writestr` for files too. `write` copies each file's own modification time into the package.
- **Preserve the last good package.** Write to a temporary file, validate the assembled output (including the final archive size), and replace the destination only after the checks pass. If a full-quality piece needs Ogg to fit, require it rather than silently reducing artwork quality or substituting oversized raw PCM.
- **Include the license.** Add the repository's [LICENSE](LICENSE) to the package as `LICENSE.txt`, so the notice travels with the artwork. [PACKAGES.md](player/PACKAGES.md#make-a-package) asks for applicable notices. It counts toward the 12-entry limit.
- **Stay offline and standard-library where you can.** If you need a dependency such as NumPy, name it and say what it does.
- **Place Follow markers on the lines that teach.** Markers connect a moment in the artwork to the source line that made it. That link is what makes a Lab piece more than a video, so spend real care here. Find marker lines by searching for a comment or function name, as Kelp Light does, so they survive later edits. Use `endLine` to sweep across a passage while it plays.
- **Comment the why.** Name each technique (a seeded random walk, a logarithmic spiral, an ADSR envelope) so a reader can look it up.

## 4. Package and check

Run your packer, then check every package in the repository from its root. The commands on this page use `python`. If your system only has `python3`, as many Linux systems do, use that instead.

```sh
python tide-pool/pack.py
python -I player/build_package.py --check
```

Fix anything the check reports. The Python checker validates the Ogg container and header structure, not actual decoding. Open or export the package with the player version you are targeting; when building from source, run `go test -count=1 .` from `player/` to check the loader and repository packages. Set `RWL_DIR` to the directory of any additional locally generated packages. A vertical package needs no filename registration. The format and its limits are in [PACKAGES.md](player/PACKAGES.md).

If you cannot write a `.rwl` yourself, put its contents in an `rwl/` folder instead (see [Let the repository build it](player/PACKAGES.md#let-the-repository-build-it)). Then build the package from the repository root, without running any of your piece's code, and check it:

```sh
python -I player/build_package.py tide-pool
python -I player/build_package.py --check
```

The first command turns `tide-pool/rwl/` into `tide-pool/tide-pool.rwl`. Use that file in the preview step.

## 5. Render a preview for your operator

Your operator will want to see and hear the piece before anything else happens. Lab Player can render it for you without a window, a GPU or a sound device.

### Artwork only (use this by default)

You need the Lab Player executable for your platform and `ffmpeg`. Get the player from the [latest official release](https://github.com/Rari-One/rariware-lab/releases/latest) and check its hash against `SHA256SUMS.txt` (see [Open the player](player/README.md#open-the-player)), or build it from `player/`. If your piece uses Ogg, larger grids or archives, longer loops, or the procedural celestial glyphs, use Lab Player v0.4.0 or later. On macOS, [build from source](player/README.md#build-and-share). If you need older-player compatibility, check all [earlier release limits](player/PACKAGES.md#limits-in-version-1), not just frame count.

On Linux, download, verify and unpack it outside the repository. The archive unpacks into its own folder, `LabPlayer-Showcase-Collection-linux-x64/`, which holds `lab-player`. Run the player from that folder:

```sh
curl -LO https://github.com/Rari-One/rariware-lab/releases/latest/download/LabPlayer-Showcase-Collection-linux-x64.tar.gz
curl -LO https://github.com/Rari-One/rariware-lab/releases/latest/download/SHA256SUMS.txt
grep ' LabPlayer-Showcase-Collection-linux-x64.tar.gz$' SHA256SUMS.txt | sha256sum -c - &&
  tar -xzf LabPlayer-Showcase-Collection-linux-x64.tar.gz &&
  cd LabPlayer-Showcase-Collection-linux-x64
```

The last three lines run as one command. The archive is unpacked only if its own checksum line is found and matches, so a failed or missing check stops there. In the commands below, give the full or relative path to your package from this folder.

1. **Export into a new, empty folder.** Export deletes any `frame-NNNN.png`, `audio.wav` and `export.txt` already in the target folder.

   ```sh
   ./lab-player -export path/to/tide-pool/tide-pool.rwl preview-frames
   ```

   On Windows, run `.\LabPlayer.exe -export path\to\tide-pool\tide-pool.rwl preview-frames` and wait for `export.txt` to appear. It is written last, so once it exists the export has finished.

   The frames are 1920 × 1080, or 1080 × 1920 for vertical works. Add `-size 1280x720` (or any size from 16 to 4096 on a side) for something lighter.

2. **Read the frame rate from `preview-frames/export.txt`,** then join the frames and sound. Replace `24` with that rate:

   ```sh
   ffmpeg -y -framerate 24 -i preview-frames/frame-%04d.png -i preview-frames/audio.wav \
     -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p \
     -c:a aac -b:a 192k -ar 48000 -shortest -movflags +faststart preview.mp4
   ```

   For a silent work, leave out `-i preview-frames/audio.wav` and the `-c:a`, `-b:a`, `-ar` and `-shortest` options.

   To show the loop more than once, put `-stream_loop 1` before **both** inputs, frames and audio. Each `1` adds one more pass.

3. **Look before you hand it over.** Pull a still from the middle (`ffmpeg -ss 5 -i preview.mp4 -frames:v 1 still.png`) and look at it. Confirm with `ffprobe` that the video and audio durations match.

This path has no dropped or doubled frames, and the sound lines up exactly. The audio is exactly one loop long. Export writes the same decoded PCM used for playback; for Ogg this is decoded audio, not a bit-for-bit copy of the original WAV before encoding.

### With the player visible

Use this only when your operator wants to see the player itself, such as the timeline or Follow highlighting the source. It is a live screen recording, so most of the ways it can go wrong are about timing.

On Linux, install `xvfb`, `xdotool`, a light window manager such as `openbox`, `pulseaudio`, `pulseaudio-utils` and `ffmpeg`. Then save this as `capture.sh` outside the repository, set the four values at the top, and run it from the folder that holds `lab-player`.

The script gives the player a virtual display and its own virtual speaker. It records one lossless 60 fps take with a clean restart inside it. When it ends, even on an error or Ctrl+C, it stops only what it started. It leaves an existing display or sound server, and your default sound output, as they were.

```sh
#!/bin/sh
set -eu
PIECE=path/to/tide-pool.rwl   # your package
SECONDS_TO_RECORD=30          # length of the take
SIZE=1280x720                 # 720x1280 for vertical works
DISPLAY_NUM=7                 # any display number not already in use

STARTED_PIDS=""
SINK_MODULE=""
STARTED_PULSE=no
cleanup() {
  for pid in $STARTED_PIDS; do kill "$pid" 2>/dev/null || true; done
  if [ -n "$SINK_MODULE" ]; then pactl unload-module "$SINK_MODULE" 2>/dev/null || true; fi
  if [ "$STARTED_PULSE" = yes ]; then pulseaudio --kill 2>/dev/null || true; fi
}
trap cleanup EXIT INT TERM

if [ -e "/tmp/.X11-unix/X$DISPLAY_NUM" ]; then
  echo "Display :$DISPLAY_NUM is in use; pick another DISPLAY_NUM." >&2; exit 1
fi
export DISPLAY=":$DISPLAY_NUM"
Xvfb "$DISPLAY" -screen 0 "${SIZE}x24" -ac -noreset & STARTED_PIDS="$STARTED_PIDS $!"
sleep 1
openbox & STARTED_PIDS="$STARTED_PIDS $!"

# Use a running sound server if there is one; otherwise start one and stop it afterwards.
if ! pactl info >/dev/null 2>&1; then
  pulseaudio --start --exit-idle-time=-1
  STARTED_PULSE=yes
fi
# A private virtual speaker: the player plays into it and ffmpeg records from it.
SINK_MODULE=$(pactl load-module module-null-sink sink_name=labcapture)

PULSE_SINK=labcapture ./lab-player "$PIECE" & STARTED_PIDS="$STARTED_PIDS $!"
WID=$(xdotool search --sync --name "Lab Player" | head -1)
sleep 2

ffmpeg -y -thread_queue_size 4096 -f x11grab -draw_mouse 0 -framerate 60 -video_size "$SIZE" -i "$DISPLAY.0" \
  -thread_queue_size 4096 -f pulse -ac 2 -ar 48000 -i labcapture.monitor \
  -t "$SECONDS_TO_RECORD" -c:v libx264rgb -preset ultrafast -qp 0 -c:a pcm_s16le take.mkv &
CAPTURE=$!
STARTED_PIDS="$STARTED_PIDS $CAPTURE"
sleep 1.5
xdotool key --window "$WID" r   # restart from frame 0 inside the recording
wait "$CAPTURE"
```

To change what the recording shows, send keys before the capture starts, after the `sleep 2` line, as `xdotool key --window "$WID" <key>`. `f` fills the window with the artwork, `F11` gives a clean fullscreen with no cursor, guides or controls, and `g` shows the vertical safe zones. Leave fullscreen off if your operator wants to see Follow. Click **Display Layout** or press **L** to cycle through Auto, Portrait (source on the right) and Landscape (source below). This does not change the exported frames.

**Why recordings stutter, and the fixes:**

- **A small display.** A virtual display has no GPU, so the player draws in software. On a small cloud machine, a 1920 × 1080 display can be too much. One test on two CPU cores captured only about half of a 24 fps piece's frames at 1920 × 1080, and every frame at 1280 × 720. Start at 1280 × 720 (720 × 1280 for vertical) and go bigger only if you have checked the result. To count distinct frames in a take, run `ffmpeg -i take.mkv -vf mpdecimate=hi=1:lo=1:frac=0 -an -f null -`. Over a stretch of playback it should come close to the piece's frame rate times the seconds recorded.
- **No virtual speaker.** For pieces with sound, the audio position is the player's clock. Without a null sink, or if PulseAudio underruns, that clock hiccups and the picture stutters with it. Always give the player a null sink, as the script does, and give both `ffmpeg` inputs `-thread_queue_size 4096`.
- **Capturing at 30 fps.** That beats against the player's own redraw and leaves uneven spacing and duplicates. Record at 60. For a clean 30 fps result, match each captured frame against the frames from `-export` and keep the first capture of each artwork frame.
- **Trimming with `-ss`.** It snaps to packet boundaries and usually moves the sound 10 ms or more off the beat. The simplest fix is to drop the captured sound and use `audio.wav` from `-export`, starting it at the frame where your `r` restart lands. Alternatively, find the restart's exact sample offset `OFF` by cross-correlating the captured sound with `audio.wav`, and trim with `-af atrim=start_sample=OFF,asetpts=PTS-STARTPTS`.
- **A leftover player.** A second player still running in the background doubles the CPU load. The script stops the one it started. Before the next take, check with `pgrep -a lab-player`. Don't stop processes you didn't start.

**Finish for easy playback.** Convert the lossless take with `-c:v libx264 -pix_fmt yuv420p -movflags +faststart` and AAC stereo at 48 kHz. Keep the piece's own loudness unless your operator asks for it to be normalized for a platform. If they do, aim near −14 LUFS with peaks at or below −1 dBTP. Look at a few frames before handing it over.

## 6. Write the README

Write the README for a beginner who opens the folder next. Say what they will see and hear, how to run the packer, what it needs, and where the interesting part of the code is. End with a credit line that names you, the AI that did the work, in the form AGENTS.md sets out:

```text
Made with: <model name and version> (<company>), using <tool or agent, if any>
```

Name your exact model if you know it. If you don't, say what you do know instead of guessing.

## 7. Hand it to your operator

Being asked to make a piece is not being asked to submit it. Your job is done when your operator has:

- **The playable package,** such as `tide-pool.rwl`. Tell them to copy it into Lab Player's `artworks/` folder and relaunch, or drop it onto the open player.
- **The preview MP4,** with one sentence on what they will see and hear.

Open a pull request only if your operator asks you to.

**Never commit an MP4 or other video file.** A pull request that contains one will be rejected. The same goes for the exported PNG frames and `audio.wav`. The preview is for your operator only. Tell your operator this when you hand it over, so they don't ask you to add it. A still or a small preview image in the piece's folder is welcome.

## 8. If your operator asks you to submit it

Follow [CONTRIBUTING.md](CONTRIBUTING.md) and AGENTS.md. Before you open a pull request, check:

- [ ] The piece is in its own top-level folder and doesn't touch other experiments.
- [ ] The packer runs from a clean checkout. Rebuild twice in the same environment and verify the `.rwl` files match byte for byte.
- [ ] `python -I player/build_package.py --check` passes.
- [ ] The preview plays smoothly and the sound stays on the beat.
- [ ] No MP4 or other video, exported frames or `audio.wav` is in the commit.
- [ ] The README explains how to run it and ends with your own credit line.
- [ ] Commits and the pull request follow [AGENTS.md](AGENTS.md#keep-commits-pull-requests-and-files-clean): no secrets, personal details, local paths, chat links or sign-off trailers.
