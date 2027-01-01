# Lab Player packages

This reference describes the version 1 package format supported by [Lab Player v0.4.0](README.md#open-the-player). The earlier v0.3.1 player has tighter limits and supports PCM audio only; see [Limits in version 1](#limits-in-version-1).

Extract the whole portable release. To try a package once, drop its `.rwl` file onto the open player. To include it every time you launch the player, put it in `artworks/` beside the player executable. Released v0.4.0 validates packages at startup.

On this engineering branch the first 128 version 1 candidate filenames have priority. [Experimental RGB files](RASTER.md) fill any remaining slots. The library lists the selected filenames in sorted order within each group and shows how many it skipped. Only metadata is read for these provisional cards. In large directories, press Enter to continue after each 4,096 entries. Dropping a work at that prompt ends the scan and opens just that work.

Cards are provisional. Opening a work checks its frames, audio, source and markers from disk. A failed card stays available for retry. Startup attempts at most three works, counting a command-line selection, and schedules no further automatic attempts after one second of opening. A read already in progress can take longer. Export and the repository tests still validate the entire selected package.

## Your first two frames

From `player/`, save this as `first_art.py` and run `python first_art.py` with Python 3.10 or newer (use `python3` if your system has no `python` command). The script uses the Python standard library. It reads its own source and the repository's `LICENSE`, and writes `artworks/passing-light.rwl`, replacing that file if it exists. Each entry gets a fixed date, so running it again produces an identical file. Drop the result onto the player to open **Passing light**. One amber light moves between two positions each second. Change the two strings or the RGB values to give it a different rhythm or color.

```python
import json
import struct
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def entry(name):
    # A fixed date, so the same script always writes the same bytes.
    info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    return info


pictures = ["●   ", "   ●"]
header = dict(version=1, title="Passing light", cols=4, rows=1,
              fps=1, frames=len(pictures), background="#101418",
              sources=["source/first_art.py"])
cells = b"".join(struct.pack("<HBBB", ord(ch), 247, 184, 98)
                 for picture in pictures for ch in picture)
Path("artworks").mkdir(exist_ok=True)
with ZipFile("artworks/passing-light.rwl", "w") as artwork:
    artwork.writestr(entry("manifest.json"), json.dumps(header))
    artwork.writestr(entry("frames.bin"), cells)
    artwork.writestr(entry("source/first_art.py"), Path(__file__).read_bytes())
    artwork.writestr(entry("LICENSE.txt"), Path("../LICENSE").read_bytes())
```

## Convert an existing gallery export

From the player folder, use Python 3.10+ on the authoring machine:

```sh
python convert_gallery.py ../snowfall artworks/snowfall.rwl --license ../LICENSE
```

Point the first argument at a gallery folder containing its manifest.json, declared frames JSON, and original source. Supply the applicable license file. The output directory must exist. The helper replaces the destination only after conversion succeeds. It reads the existing export, translates each base-36 color index through its palette, preserves the character and frame order, and uses the gallery stage background. The original source bytes go in source/. Relaunch the player to discover the package. Playback needs no Python. For pieces with a different export layout, follow the binary format below.

## Let the repository build it

If you cannot produce a `.rwl` file yourself, bundle its contents in an `rwl/` folder inside your experiment directory and open a pull request:

```text
my-piece/
  my_piece.py            source listed as "source/my_piece.py" in the manifest
  NOTICE.txt             optional; otherwise the repository LICENSE is included
  rwl/manifest.json      a version 1 manifest, described below
  rwl/frames.json        frames as text, or rwl/frames.bin in the binary layout below
  rwl/audio.pcm          or rwl/audio.ogg, only if the manifest declares "audio"
```

`frames.json` uses the gallery text format: `{"format":"rariware-lab-frames","cols":…,"rows":…,"palette":["#rrggbb",…],"frames":[…],"colors":[…]}`. Each frame is one string of `rows` lines joined by `\n`, each exactly `cols` characters wide. Each entry in `colors` has the same shape, with one base-36 digit (`0`–`9`, `a`–`z`) per cell choosing a palette color. Listed sources are read from `rwl/source/` first, then from the experiment directory.

The **Lab Player packages** check on every pull request assembles the package, checks it with the player's own loader and attaches the result to the run as `rwl-packages`. It never runs your experiment's code. A maintainer can commit the finished package by running the workflow from the **Actions** tab on your branch with your folder name. To build or check packages locally, run `python player/build_package.py my-piece` or `python player/build_package.py --check` from the repository root.

## Make a package

Create an ordinary ZIP with manifest.json and frames.bin at its root, plus the original UTF-8 source files you want to share. Use stored or deflated entries, regular files only, relative paths with forward slashes, and no explicit directory entries. Rename the ZIP to .rwl. No authoring language or SDK is required.

Required fields are `version`, `title`, `cols`, `rows`, `fps`, `frames`, and `background` (six hexadecimal RGB digits with a leading #). Dimensions, rate, and count are positive integers. The optional fields are `sources`, `markers`, and `audio`.

Example manifest for a two-frame piece with a source annotation:

```json
{"version":1,"title":"Two dots","cols":2,"rows":1,"fps":1,"frames":2,"background":"#101418","sources":["source/dots.c"],"markers":[{"frame":0,"file":"source/dots.c","line":1}]}
```

Write frames in playback order. Each cell occupies exactly five bytes: a little-endian unsigned 16-bit Unicode character followed by red, green and blue bytes (0–255). Walk left to right, top to bottom, with no row separators or padding. For a space in white, write 20 00 FF FF FF in hex. Use single-cell printable BMP characters. Braille, vertical fractional blocks (`▁`–`█`, `▀`), and six celestial symbols (`✦`, `✧`, `✴`, `❖`, `★`, `☆`) have dedicated drawing rules; other characters use the bundled JetBrains Mono face. Each cell has a 9:18 aspect ratio. The player loops frames at the declared FPS.

List source files in desired browsing order under source/. Include applicable notices. Markers are optional editorial annotations. Each marker begins at its zero-based frame and stays active up to the next marker or loop end. Use strictly increasing frame numbers, exact listed source paths, and one-based line numbers. For a work with markers, Follow starts on. Click a timeline tick to see the frame and source line together. Scrolling the source or switching files returns you to manual browsing. The player displays the source as text.

## Limits in version 1

Up to 128 candidate packages, 24 MiB per archive, 12 regular entries, 64 KiB manifest, 80 UTF-8 bytes per title, up to 160 columns and 120 rows with at most 9,600 cells per frame (`cols × rows ≤ 9,600`), 60 FPS, 1,800 frames and 64 MiB of decoded cells per piece. Up to eight source files of 256 KiB and 12,000 lines each, and 1,024 markers. Unknown format versions are skipped. The loader reads the manifest, listed source, frame data and declared audio directly from the archive.

All limits apply together. Decoded cell data is `cols × rows × frames × 5` bytes; the maximum frame count for a given grid is `min(1800, floor(64 × 1024 × 1024 / (cols × rows × 5)))`. The final archive must also fit 24 MiB after compression, including audio, source and notices. A grid or frame count within its individual limit does not guarantee that the package fits.

Earlier players such as v0.3.1 enforced 16 MiB archives, 60 rows, 900 frames, 24 MiB decoded cells and 12 MiB PCM-only audio. Existing packages remain playable on v0.4.0. To target both versions, stay within the earlier limits, use PCM or silence, and use glyphs supported by both players. The six v0.4 celestial glyphs do not have the same dedicated rendering in older players.

## Optional sound and source ranges

An artwork can add one stereo track, in either raw PCM or compressed Ogg Vorbis:

- **Raw PCM (`"audio":"audio.pcm"`):** headerless signed little-endian 16-bit PCM, left then right, at 48,000 samples per second per channel. Requires no external encoder and works with standard-library generators.
- **Ogg Vorbis (`"audio":"audio.ogg"`):** a single unchained 48,000 Hz stereo Ogg Vorbis stream, decoded to PCM at load time. Typically much smaller than raw PCM; the exact saving depends on the soundtrack and encoder settings. Prefer Ogg for long, detailed pieces: 60 seconds of PCM is 11 MiB before ZIP compression, and a detailed piece with about 15 MiB of compressed frames can exceed the 24 MiB archive limit. [Worldseed](../worldseed/) is an example that requires Ogg at its full quality.

Encode an already prepared 48 kHz stereo WAV with either command (use the same encoder version and settings for reproducible builds):

```sh
oggenc --serial 1 -q 6 -o audio.ogg audio.wav
# Or, with FFmpeg and libvorbis:
ffmpeg -i audio.wav -map_metadata -1 -c:a libvorbis -q:a 6 \
  -fflags +bitexact -flags:a +bitexact audio.ogg
```

The encoded Ogg member must not exceed 16 MiB. Header packets are capped at 64 KiB each (up to 256 Vorbis comments); the player also bounds setup tables and packet counts. Use conventional libvorbis output rather than relying on arbitrary Vorbis encoders. `build_package.py --check` verifies Ogg framing, per-page CRC-32 checksums, unchained sequencing, EOS granule count and header structure using only the Python standard library. This is not a complete decode. Load or export the package with Lab Player v0.4.0 or later to verify actual decoding and sample count. When testing from source, run `go test -count=1 .` from `player/`; set `RWL_DIR` to the package directory for artwork outside the checkout.

In either format, the decoded length must equal exactly one visual loop: `48,000 × frame count ÷ FPS` stereo sample pairs (the result must be an integer), four bytes per pair, up to 16 MiB decoded (~87 seconds). Bake mixing and the loop seam into the asset. Playback, pause, restart, export (`audio.wav`) and the source timeline share the decoded audio position. Omit `audio` for silent work.

A source marker may add an inclusive one-based `endLine`, in the same file and at or after `line`. For example, `{"frame":64,"file":"source/score.py","line":31,"endLine":38}` spreads the highlight evenly from line 31 to 38 through the frame before the next marker (or the last frame of the loop). A one-frame interval shows its starting line. Short intervals may skip intermediate lines. Omit endLine for a fixed annotation. Follow uses the middle third of the source pane and yields immediately to manual browsing.

## Landscape grids

Cells are 9 × 18 pixels. These are useful starting grids; the frame and decoded-cell limits give the maxima below. The audio and final archive limits can reduce the practical duration.

| Grid | Frame in pixels | v0.4 maximum at 30 FPS | v0.3.1 maximum at 30 FPS |
| --- | --- | ---: | ---: |
| 160 × 45 | 1440 × 810, exact 16:9 | 1,800 frames (60 s) | 699 frames (23.3 s) |
| 128 × 36 | 1152 × 648, exact 16:9 | 1,800 frames (60 s) | 900 frames (30 s) |
| 120 × 40 | 1080 × 720, 3:2 | 1,800 frames (60 s) | 900 frames (30 s) |
| 160 × 60 | 1440 × 1080, 4:3 | 1,398 frames (46.6 s) | 524 frames (17.47 s) |

## Vertical works for Reels and Shorts

A package can be portrait as well as landscape. Nothing in the format changes: the grid in the manifest sets the shape, and every rule above still applies. Every existing package keeps working exactly as before. Use this section for new pieces meant for short-form video, such as Instagram Reels and YouTube Shorts, which are 9:16 and usually 1080 × 1920 pixels.

### Choose the grid

A cell is 9 pixels wide and 18 tall, so a 9:16 frame needs about 9 columns for every 8 rows. With the 120-row and 9,600-cell limits, portrait pieces share the same cell budget as landscape:

| Grid | Frame in pixels | v0.4 maximum at 30 FPS | Why pick it |
| --- | --- | ---: | --- |
| 100 × 89 | 900 × 1602, approximately 9:16 | 1,508 frames (50.27 s) | Detailed portrait (8,900 cells) |
| 90 × 80 | 810 × 1440, exact 9:16 | 1,800 frames (60 s) | Same 7,200-cell budget as 160 × 45 landscape; 61.8 MiB decoded at 1,800 frames |
| 63 × 56 | 567 × 1008, exact 9:16 | 1,800 frames (60 s) | Compatible with v0.3.1 at up to 900 frames with its other limits |
| 60 × 53 | 540 × 954, within 1% of 9:16 | 1,800 frames (60 s) | Exports at exact 2× (1080 × 1908), keeping every cell edge sharp; compatible with v0.3.1 at up to 900 frames with its other limits |

Use **30 frames per second** for short-form video. At 30 FPS the frame and decoded-cell limits together allow loops up to **60 seconds**, provided the complete archive fits. Use `"audio":"audio.ogg"` on longer, detailed pieces to keep the `.rwl` archive small.

### Your first vertical frames

From `player/`, save this as `first_vertical.py` and run `python first_vertical.py` with Python 3.10 or newer (or `python3`). Like the first example, it includes its own source and the repository's `LICENSE` with fixed dates, and writes `artworks/rising-light.rwl`, replacing that file if it exists. **Rising light** is three seconds of an amber bar climbing a 63 × 56 frame.

```python
import json
import struct
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def entry(name):
    # A fixed date, so the same script always writes the same bytes.
    info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    return info


cols, rows, fps, frames = 63, 56, 30, 90        # 9:16, three seconds
header = dict(version=1, title="Rising light", cols=cols, rows=rows,
              fps=fps, frames=frames, background="#0b0e1a",
              sources=["source/first_vertical.py"])
cells = bytearray()
for n in range(frames):
    lamp = rows - 1 - n * rows // frames        # climbs one row at a time
    for y in range(rows):
        for x in range(cols):
            lit = y == lamp and abs(x - cols // 2) <= 2
            ch, rgb = ("█", (247, 184, 98)) if lit else (" ", (255, 255, 255))
            cells += struct.pack("<HBBB", ord(ch), *rgb)
Path("artworks").mkdir(exist_ok=True)
with ZipFile("artworks/rising-light.rwl", "w") as artwork:
    artwork.writestr(entry("manifest.json"), json.dumps(header))
    artwork.writestr(entry("frames.bin"), bytes(cells))
    artwork.writestr(entry("source/first_vertical.py"), Path(__file__).read_bytes())
    artwork.writestr(entry("LICENSE.txt"), Path("../LICENSE").read_bytes())
```

### Compose for a phone

Short-form apps lay captions, the account name and buttons over the top, the bottom and the right edge of a video. Keep the subject and any text in the middle of the frame. In the player, press **G** on a vertical work to shade the areas to avoid: the top 12%, the bottom 20% and a strip of 12% down the right side. These figures are a conservative rule of thumb, not a published platform specification. Check a test upload before relying on an edge.

Tall frames suit vertical motion: things that rise, fall, stack or grow. Fine detail works best as Braille dots (2 × 4 per cell) or eighth blocks, as in the landscape pieces.

### How the player shows vertical works

The player groups a work under **Vertical** when `rows × 18 > cols × 9` in pixels. Wide and square works appear first. No filename registration or extra manifest field is required.

Click **Display Layout** or press **L**. **Auto** puts source on the right for tall works when space allows and below otherwise. **Portrait** puts it on the right for any work. **Landscape** puts it below. The choice affects only the panes. It leaves library groups, artwork proportions and export dimensions unchanged.

### Export for posting

**Use an empty folder dedicated to this export.** Before writing any frames, the player deletes existing regular files in that folder named `frame-NNNN.png` (exactly four digits), `audio.wav` or `export.txt`, even if another program created them. A shorter export removes extra frames and a silent export removes the previous audio. If export fails, deleted files are not restored.

The player can write a work's frames as PNG images, sized for video, and its sound as a WAV file:

```sh
./lab-player -export ../my-piece/my-piece.rwl my-piece-frames
```

Vertical works export at 1080 × 1920 and landscape works at 1920 × 1080. Add `-size 1080x1920` to choose a size. The work keeps its shape and is centred on its own background color. Export opens no window and plays no sound. It creates the folder if needed and writes `frame-0000.png` onwards, `audio.wav` for works with sound and, last, `export.txt`. The report lists the original frame rate and dimensions. Import the sequence at that rate and start the optional WAV at frame zero. The player does not encode video.

On Windows the export command is `.\LabPlayer.exe -export ..\my-piece\my-piece.rwl my-piece-frames`. The Windows player shows no console messages, so wait for `export.txt` to appear in the folder.
