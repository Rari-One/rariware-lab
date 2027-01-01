# Experimental lossless RGB artwork

This engineering build can play local `.rwl2` files. The extension, signature and limits are provisional. Released v0.4.0 ignores this extension. Choose [version 1](PACKAGES.md) for compact glyph artwork and released players. Keep existing packages as they are.

Choose RGB when the work depends on the exact pixels you draw. Compose lighting, text and transparency in your own program. Save each finished frame as opaque, top-down RGB8 in sRGB, square pixels, no padding. The player reads data only. It displays optional listings as text and follows their cues. It never runs the author's program.

Drop a file or put it beside the other works in `artworks/`. Keep the file available during playback. Library cards reflect metadata only. Opening checks the index, listings, sound and first frame. The player reads one frame ahead. If a later frame fails, playback stops on the last valid picture. Repair the file and select its title again.

### Check and export

Run `lab-player -verify work.rwl2` to check the entire file without opening a window. Exit status zero means success. This also checks version 1 files. Use the player verifier for RGB. The existing Python gallery tools target version 1.

Use `lab-player -export work.rwl2 empty-folder` for native PNGs and optional WAV. Use a dedicated empty directory because [export replaces matching files](PACKAGES.md). An explicit `-size WIDTHxHEIGHT` fits and centers the image with the artwork background. Whole-number enlargement uses nearest neighbor. Other resizing uses approximate bilinear sampling. Only native output preserves every source pixel.

### Make a silent test piece

From the player source folder with Python 3.10 or newer, run this [standard-library example](raster_example.py) on the authoring computer. Use a new filename on a local filesystem that supports hard links. It writes a 96 × 96 orbit with a one-pixel ring and two Follow cues. The released v0.4.0 tools cannot verify or play it.

~~~sh
python3 -I raster_example.py orbit.rwl2
./lab-player -verify orbit.rwl2
./lab-player orbit.rwl2
~~~

On Windows use your Python launcher and LabPlayer.exe. To adapt the example, replace orbit() with your own generator of finished RGB byte strings. Pass the correct dimensions, frame count and rate to write_silent, along with a listing you have permission to share. Check that the listing contains no secrets or local details. Cues are triples of frame, line and end line for this single listing. The writer reserves space for the index and links a finished temporary file into place without overwriting existing files. Verify each result before sharing it. Playback does not need Python.

### Trial writer reference

Use unsigned little-endian integers and byte counts. Each CRC is the standard IEEE CRC-32. CRCs detect damaged bytes and do not authenticate the author. Write the following sections in order with no padding, gaps, external references or trailing bytes.

| Byte offset | Header field |
| --- | --- |
| 0 | Eight bytes, ASCII `RWL2RGB` followed by LF |
| 8 | Four u16 values for width, height, integer fps and frame count |
| 16 | Four u16 values for title length, source count, cue count and sound type (0 silent, 1 PCM, 2 Ogg Vorbis) |
| 24 | Three background RGB bytes and one zero flags byte |
| 28 | Two u32 lengths for combined source bodies and encoded sound |
| 36 | Two u32 CRCs for combined source bodies and encoded sound (empty CRC is zero) |
| 44 | u32 CRC over bytes 0–43 followed by the complete metadata and index |

1. **Metadata** begins at byte 48. Write the title as 1–80 UTF-8 bytes, with no controls and some non-whitespace. For each source write u16 name length, u32 body length and the UTF-8 name. Use unique relative names under `source/`, at most 160 bytes each, with forward slashes and no controls, colon, empty or dot segments. Then write each cue as four u16 values for zero-based frame, zero-based source index, first line and inclusive last line (zero for a fixed highlight). Frames strictly increase. Lines are one-based.
2. **Index** has one record per frame in playback order. Write four u32 values for absolute file offset, stored length, CRC of decoded RGB and method. The first offset follows all source bodies and sound. Each next offset equals the previous offset plus its stored length.
3. **Bodies** are the source texts in declared order, then sound. Use up to eight UTF-8 listings of at most 256 KiB and 12,000 lines each, without NUL. Allow at most 1,024 cues. Sound uses the [version 1 audio rules](PACKAGES.md) with exactly one loop of 48 kHz stereo, 16 MiB encoded and decoded limits. Silence requires zero bytes.
4. **Frames** use method 0 for exactly 3 × width × height raw bytes, or method 1 for one complete zlib stream without a dictionary, strictly smaller than raw. Compress each frame independently. Fall back to raw when compression does not save space. A writer can reserve the index, stream frames, fill offsets and CRCs, then verify the temporary file before replacing an older copy.

All limits apply together. Each axis is 1–1,920 pixels, with up to 2,073,600 pixels per frame, 1–30 fps, 1–1,800 frames, 2 GiB total decoded RGB and 512 MiB stored for the whole file. These are acceptance limits. Playback speed depends on the machine, content and local storage. For example, 540 × 960 at 24 fps for 12 seconds needs 447,897,600 raw RGB bytes. A 1080 × 1920 work at 30 fps for 12 seconds exceeds the decoded limit even if highly compressible.

See `testRaster` in [raster_test.go](raster_test.go) for a small deterministic example with both frame methods and a source cue.
