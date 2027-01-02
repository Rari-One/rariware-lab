# Make a moving light with Lab source

This is an experiment in the source-enabled engineering build. The file names and rules may change. Released v0.4.0 plays [v1 packages](PACKAGES.md) and cannot open these new files. Keep your existing .rwl works as they are.

**Start with a text editor and this build of the player.** A viewer needs just the player and one file, offline. The player reads shapes, colors and timing from text and draws frames as needed. It cannot run Python, JavaScript or other artist code.

## First picture

Save the text below as `passing-light.lab.txt` in UTF-8 without a byte-order mark, or open [the example](examples/passing-light.lab.txt). Drag it onto the player. In four seconds a lamp moves behind a pier and back. The disc and halo share a track. The post covers both halfway through.

~~~text
lab 1
title "Passing Light"
canvas 160 90
time 96 frames at 24 fps
paper #14233B

track drift px {
  0 32
  48 80 smooth
  96 32 smooth
}

shape post {
  rect -7 0 14 50
}

layer lamp {
  halo @drift 52 25 #6C3618
  disc @drift 52 6 #FFE8BF
}

layer pier {
  stamp post 80 30 #091423
  rect 0 76 160 14 #091423
}

follow 0 lamp
follow 36 pier
follow 60 lamp
~~~

1. Press Space and click the second timeline tick. Follow highlights the pier layer. Period steps forward one frame and comma steps back. At frame 48 the post hides the disc.
2. In the **frame 48** key, change the position **80 to 108**. Keep the frame number 48. Save and select the title again to reload. Now the light should emerge on the other side. A bad edit keeps the previous work playing. Fix the text and select Retry.
3. Change smooth to linear on both arrival keys to compare the turnaround. Move the entire pier layer before the lamp layer to put the light in front. Frame 96 sets the boundary of the loop. Only frames 0 through 95 appear.

Try [The Last Pine](examples/pine.lab.txt) to see a triangle and rectangle reused as three trees. Press L to cycle layouts. Use F11 for fullscreen (Control + Command + F on Mac) and Escape to return. Drag the timeline across the loop and try the bracket keys to switch works.

## Check and share

The following commands assume the player is in the current directory. Use `.\lab-player.exe` in PowerShell in place of `./lab-player`. If the executable has a different name, use that name.

~~~sh
./lab-player -verify examples/passing-light.lab.txt
./lab-player -export examples/passing-light.lab.txt light-frames
~~~

Verification checks syntax, references, all frame budgets, the entire recording if present and the first picture. Exit code zero means success. To check every rendered frame, export to a **new empty directory**. Export replaces matching prior outputs. Source works default to native PNG dimensions and write audio.wav only when there is a track. Compare the first and last pictures at the declared frame rate. A large export can need substantial disk space. Use the player verifier for these files. The Python gallery checker handles v1.

Use ordinary local files. A silent piece travels as one .lab.txt file. For sound use a single .labp file as described below. Drop one work onto the window or copy it into artworks beside the executable before launch. Library cards are provisional. The first 128 candidate places favor .rwl files. If those places are full you can open one extra source work explicitly. Long opening comments may give a temporary filename in place of the title.

For contributions, keep the editable text, credit and licensing notes. Include a recording only with permission. Check embedded comments and audio metadata for private details. Keep generated packs and frame folders out of Git. Explain the intended loop, what to look for and one simple edit a learner can try.

## Quick language reference

The fixed header lines in order are lab 1, title "Name", canvas W H, time N frames at F fps, paper #RRGGBB. Then declare tracks, shapes, one or more layers and finally optional follow lines. Each table row with braces stands for an opening line ending in {, one or more body lines and a closing line containing }. Use one statement per line. Put a space before an opening brace and a closing brace on its own line. Use ordinary spaces, LF or CRLF. Blank lines and whole lines beginning with // are fine. No trailing comments, tabs, escapes, semicolons or calculations.

| Declaration or layer mark | Meaning |
|---|---|
| track name px { … } | First line 0 value. Later lines frame value hold, linear or smooth. Strictly increasing through N. The mode applies to travel into that key. Hold jumps on arrival. Smooth uses cubic easing with a level tangent at both ends. |
| shape name { … } | Reusable local rect, triangle or disc lines with literal numbers and **no colors**. No stamps or halos inside. |
| layer name { … } | Paint listed marks from top to bottom, then paint the next layer over them. |
| rect x y width height #RRGGBB | Solid rectangle from its upper left. |
| triangle x1 y1 x2 y2 x3 y3 #RRGGBB | Three noncollinear points in either order of winding. |
| disc x y radius #RRGGBB | Solid circle. |
| halo x y radius #RRGGBB | Add a radial wash, brightest at center and zero at the edge. Channels clip at 255. Put silhouettes later to block light. |
| stamp shapeName x y #RRGGBB | Translate all parts of an earlier shape and give them this color. |
| follow frame layerName | Start at 0 if used, increase strictly, stop below N. |

Origin upper left, x right, y down. Pixel coordinates can be negative. Use unsigned whole numbers for counts and frame numbers. Positions and dimensions take ordinary decimals with up to three fractional digits, magnitude ≤4096, rounded to 1/256 px with ties away from zero. Whole numbers have at most five digits. No leading zero padding, negative zero, exponent or plus sign. Sizes must remain positive. Transformed bounds must stay within ±8192 px. Only layer disc/halo centers and stamp translations accept @name in either axis. Reference an earlier px track with no space after @. Other geometry stays literal. Colors use six uppercase hex digits. Names use a lowercase ASCII letter then up to 30 lowercase letters, digits or underscores. Unique across declarations, no keywords. Title is nonblank, 1–80 UTF-8 bytes without embedded quotes. No control or invisible formatting characters. No imports, file or URL references, loops, executable code, custom fonts, shaders, sound generation or random functions.


### Exact drawing rules

Use 1/256 pixel fixed units. At an exact key use that value. Between keys A and B separated by h frames, let d be the frames since A. Use fraction p/q equal to 0/1 for hold, d/h for linear or d²(3h−2d)/h³ for smooth. Round ((q−p)A+pB)/q once to the nearest fixed unit, ties away from zero. Matching first and final values give a continuous position at wrap.

Each pixel starts with four paper-colored samples at quarter and three-quarter offsets in each axis. Rectangles include their top and left edges and exclude bottom and right. Discs include their boundary. Orient triangles to positive signed cross product. Accept positive edge cross products and include zero only for upward edges or horizontal edges going right. Solid shapes replace covered samples. A halo uses the pixel center for all four samples. For fixed radius R and fixed distance D rounded down to the nearest fixed unit, add each color channel times max(0,R−D)/R rounded to nearest with halves up. Clamp at 255. Resolve each RGB channel by averaging four samples with halves up.

## Pack one recording

Use a track you can share. The player packs the supplied bytes locally. It never searches for a filename in the artwork, runs a tool, trims, pads, converts or generates sound.

- Use one unchained Ogg Vorbis stream (.ogg) or headerless signed 16-bit little-endian PCM (.pcm), interleaved left then right. Both require 48,000 Hz stereo. Opus and WAV containers are unsupported. Use the matching suffix. Raw PCM has no rate or format metadata, so check your export settings. The player rejects RIFF and OggS signatures in a raw input.
- Require exactly 48,000 × N / F stereo sample frames, an integer. Each raw stereo frame occupies four bytes. Passing Light needs 192,000 frames or 768,000 raw bytes. Encoded and decoded audio must each fit 16 MiB.
- For a quick check, [Signal](examples/pulse.lab.txt) lasts three frames at 30 fps, exactly 4,800 stereo frames or 19,200 raw bytes. With your own matching recording named signal.ogg, run the commands below. Alternatively supply signal.pcm as the second input. No recording comes with the example.

~~~sh
./lab-player -pack-source examples/pulse.lab.txt signal.ogg signal.labp
./lab-player -verify signal.labp
./lab-player -export signal.labp signal-frames
~~~

Play signal.labp and check the loop. The output must be a **new filename** in an existing trusted directory on a volume supporting hard links. If it already exists, pick another name. The packer verifies a temporary file before linking it into place. An audio length error means the sample count differs from the visual timeline. Correct the recording or the frame count and recheck the last key and cues.

### Container for tool authors

The first 32 bytes use little-endian integers. Bytes 0–7 are ASCII LABSOUND. Byte 8 is 1. Byte 9 is 1 for PCM or 2 for Vorbis. Bytes 10–11 are zero. Five unsigned 32-bit fields at offsets 12, 16, 20, 24 and 28 give the source byte length, sound byte length, source CRC, sound CRC and CRC of bytes 0–27. Use IEEE CRC-32 over the exact bytes. Append the nonempty text, then the nonempty sound, then end the file. No padding, paths or other sections. CRC detects corruption and cannot prove authorship.

## Working limits

- Up to 256 KiB text, 12,000 physical lines, 512 bytes per line without newline and 65,536 tokens. Up to 64 tracks of 2–64 keys each, 64 shapes of 1–32 parts, 8 nonempty layers and 1,024 cues.
- Width and height 1–1,920, area ≤2,073,600 pixels, 1–30 integer fps and 1–1,800 frames. Require 3 × W × H × N ≤2 GiB even though no frame sequence is stored. Try 540 × 960 at 24 fps first.
- At most 2,048 layer marks, 4,096 expanded primitives per frame, 2 million expanded primitive visits per loop and 1 million clipped primitive-row visits per frame. A stamp counts all its parts. Hidden geometry still costs work.
- Each frame starts at 8 × canvas area. Add 4 per pixel in each outward-rounded clipped bounding box, or 16 for a halo. Stay within 40 × canvas area per frame and peak cost × fps ≤1,990,656,000. Shrink large halos or use fewer overlapping shapes if a frame is rejected. Passing limits cannot guarantee smooth playback on every machine.

This first vocabulary supports stylized light, silhouettes and repeated motifs. It has no paths, gradient fills, transparency, general blur or arbitrary Python conversion.
