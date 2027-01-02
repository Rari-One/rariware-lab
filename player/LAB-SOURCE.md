# Make a moving light with Lab source

This is an experiment in the source-enabled engineering build. The file names and rules may change. Released v0.4.0 plays [v1 packages](PACKAGES.md) and cannot open these new files. Keep your existing .rwl works as they are.

**Start with a text editor and this build of the player.** A viewer needs just the player and one file, offline. The player reads shapes, colors and timing from text and draws frames as needed. It cannot run Python, JavaScript or other artist code.

## Get the engineering player

Use a source-enabled build or build the [source branch](https://github.com/Rari-One/rariware-lab/tree/engineering/lab-source/player) with [Go 1.27.4](https://go.dev/dl/). In a fresh directory run these commands. The first build needs the source and pinned modules. Playback works offline.

~~~sh
git clone --single-branch --branch engineering/lab-source https://github.com/Rari-One/rariware-lab.git
cd rariware-lab/player
CGO_ENABLED=0 go build -trimpath -o lab-player .
~~~

In Windows PowerShell replace the last line with `go build -trimpath -o lab-player.exe .`. Run the examples from the player directory. Use the console build to see diagnostics and `--help`.

If the audio device fails, restart with `./lab-player -silent examples/pine.lab.txt`. You can omit the path to open the library. This session uses the system's monotonic clock and skips the output device for all works. Tracks are still checked. Restart normally to hear audio again. Use export separately to keep the soundtrack.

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

Try [The Last Pine](examples/pine.lab.txt) to see a triangle and rectangle reused as three trees. Press L to cycle layouts. Open the shortcut guide with F1 or the Controls button. Escape closes it. G toggles the separate vertical safe-zone overlay. Use F11 for fullscreen (Control + Command + F on Mac) and Escape to return. Drag the timeline across the loop and try the bracket keys to switch works.

Use **frame 48** for the Passing Light before and after pictures and The Last Pine comparison. That is two seconds into playback. Frame numbers start at zero.

## Check and share

The following commands assume the player is in the current directory. Use `.\lab-player.exe` in PowerShell in place of `./lab-player`. If the executable has a different name, use that name.

~~~sh
./lab-player -verify examples/passing-light.lab.txt
./lab-player -frame examples/passing-light.lab.txt 48 before.png
./lab-player -export examples/passing-light.lab.txt light-frames
~~~

Verification checks syntax, references, all frame budgets, the entire recording if present and the first picture. Success prints dimensions, timing and, for source, peak paint cost and headroom. This is a work estimate, not a speed or loop-quality test.

Use `-frame` on .lab.txt or .labp to save just one native PNG without writing sound. After the edit use a different filename such as after.png. Like packing, preview needs a new file on a volume supporting hard links. For all frames, export to a fresh folder. Reusing an existing export folder replaces matching prior outputs. Source works default to native PNG dimensions and write audio.wav only when there is a track. Compare the first and last pictures at the declared frame rate. A large export can need substantial disk space. Use the player verifier for these files. The Python gallery checker handles v1.

Use ordinary local files. A silent piece travels as one .lab.txt file. For sound use a single .labp file as described below. Drop one work onto the window or copy it into artworks beside the executable before launch. Library cards are provisional. [Text] marks a standalone source and [Packed] a copy with sound. The source pane shows the file name and identifies embedded text. The first 128 candidate places favor .rwl files. If those places are full you can open one extra source work explicitly. Long opening comments may give a temporary filename in place of the title.

For contributions, keep the editable text, credit and licensing notes. Include a recording only with permission. Check embedded comments and audio metadata for private details. Keep generated packs and frame folders out of Git. Explain the intended loop, what to look for and one simple edit a learner can try.

## Lab 1 quick language reference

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

## Choose how the loop joins

The word after a key describes how the light **arrives**. These three keys keep position 32 through frame 47, jump to 80 at frame 48 and glide back to 32 by the boundary.

~~~text
0 32
48 80 hold
96 32 smooth
~~~

For a wave moving continuously to the right, repeat identical crests every 40 pixels. Move the whole strip one wavelength over the loop. Keep just the first five header lines of Passing Light in a copy, then add this block.

~~~text
track roll px {
  0 -40
  96 0 linear
}
shape waves {
  triangle 0 70 20 55 40 70
  triangle 40 70 60 55 80 70
  triangle 80 70 100 55 120 70
  triangle 120 70 140 55 160 70
  triangle 160 70 180 55 200 70
}
layer water {
  stamp waves @roll 0 #74C8DE
}
~~~

The extra crest fills the edge. Frame 95 should flow into frame 0, even though their pixels can differ. Different endpoint values are legal. The verifier cannot tell a deliberate repeat or a hidden offscreen reset from an unintended jump. Inspect the seam at playback speed.

## Try moving light with lab 2

Use the source-enabled build with lab 2 support. Keep existing lab 1 files as they are. A new header opts into different costs and reserved names. An older player cannot open lab 2. The extensions and audio envelope stay the same.

Open [Saltglass](examples/saltglass.lab.txt), a four-second landscape study. Watch frame 48 as the sun rises and the cloud thins. Change the middle fog value from 36 to 180 and compare the two previews using new filenames. Notice how the overlapping circles make a single cloud. Try changing the high color at frame 48 while keeping the keys at 0 and 96 equal.

~~~sh
./lab-player -verify examples/saltglass.lab.txt
./lab-player -frame examples/saltglass.lab.txt 48 noon.png
./lab-player examples/saltglass.lab.txt
~~~

Keep the five header lines, starting with **lab 2**. Paper stays a literal color. Write tracks, optionally one sky, shapes, layers and finally follow cues, in that order. The following is a complete short example.

~~~text
lab 2
title "Evening"
canvas 320 180
time 96 frames at 24 fps
paper #121C33
track top rgb {
  0 #151A46
  48 #843E64 smooth
  96 #151A46 smooth
}
track lamp alpha cycle 24 {
  0 80
  12 230 smooth
  24 80 smooth
}
track bob px cycle 48 {
  0 106
  24 112 smooth
  48 106 smooth
}
sky {
  0 @top
  179 #FEB778
}
layer dock {
  halo 160 @bob-2 28 #FF9B46 alpha @lamp
  disc 160 @bob-2 5 #FFF4CF
  rect 0 116 320 64 #1C3051
}
follow 0 dock
~~~

- New reserved words are rgb, alpha, cycle and sky. Light and position tracks declare px, rgb (#RRGGBB) or alpha (integer 0–255). See the motion example below for deg and scale. Use an earlier track of the requested type. After the type, optional **cycle P** repeats every P frames. P is positive and divides N exactly. End the keys at P instead of N. The last key is the boundary. At frame P the first key plays again. Interpolate each channel independently with the same key modes, rounding once to nearest with ties away from zero.
- Only disc and halo centers and stamp translations in layers allow one signed literal offset on a px track, like **@bob-2** or **@bob+0.5**. No spaces, second track or calculations. Round the magnitude to 1/256 px before adding to the rounded track. It must round above zero. Both the literal and final coordinate stay within ±4096 px.
- Sky replaces the background fill. Use 2–4 increasing integer rows from 0 to height minus one. Each takes a color or rgb track. The painter mixes between stops by row after evaluating the tracks. Paper still fills export margins.
- Every layer mark accepts a literal color or rgb track followed by optional **alpha amount** (literal or alpha track, default 255). Solids mix each covered sample with the previous color in byte space. A stamp blends the union of its parts once. Separate marks blend separately. A halo adds its rounded falloff scaled by alpha, saturating at 255. Draw opaque foreground shapes last to block the light. No changes inside shape definitions.
- Keep all lab 1 size, row, expansion, frame and rate ceilings. For lab 2 start with 8 × area, add 24 × height for sky, 64 per expanded part even offscreen and 8 per clipped part-row. Add work per clipped box pixel of 4 for opaque solids, 12 for translucent solids, 20 for translucent stamp parts, 16 for halos or 20 for translucent halos. Alpha tracks always use the higher cost, even at zero or full opacity. An explicit constant 255 uses the opaque cost. A near-limit lab 1 scene may need simplifying to fit lab 2.

For a blinking signal, use a repeating alpha track on the disc and halo. Share a hold track for their y position to move both offscreen between appearances. Allow room for the halo radius. For a flash across several layers, write down the frame numbers first and use the same keys on every affected track.

## Rock a boat and sweep a beam

Open [The Breakwater](examples/harbor.lab.txt) in the lab 2 motion build. The lighthouse beam starts pointing right. At frames 48, 96 and 144 it points down, left and up. The opaque tower covers the light behind it. Try changing the two −4 values in roll to -9 and the middle 4 to 9. Keep the hull and both sails on the same tracks so they rock together.

~~~sh
./lab-player -verify examples/harbor.lab.txt
./lab-player -frame examples/harbor.lab.txt 48 beam.png
~~~

Only lab 2 layer stamps take these options. Use them once each in this order, omitting the brackets. Earlier builds reject the new syntax. Existing works need no changes.

~~~text
stamp shapeName x y color [alpha amount] [scale factor] [turn degrees] [copies count step dx dy]
~~~

- Put the pivot at (0, 0) inside the shape. The player scales both axes together, turns clockwise about that pivot, then places it at x, y. The beam starts at its narrow tip and the boat turns at the waterline.
- Use a literal scale from 0.125 to 4 or an earlier scale track. The default is 1. Scale uses steps of 1/4096. Turn takes -360 to 360 degrees or an earlier deg track. Default turn is zero. Both accept up to three decimal places. Angles interpolate in thousandths of a degree before rounding to one of 4,096 directions. For a full turn use 0 to 360 linear. A move from 350 to 10 travels back 340 degrees.
- For example, the following fragments show a repeating scale and a row of lamps. Put the track before any sky or shape and the stamp inside a layer after defining gleam.

~~~text
track pulse scale cycle 48 {
  0 0.65
  24 1.2 smooth
  48 0.65 smooth
}
stamp gleam 90 200 #FFE9AF scale @pulse copies 8 step 40 0
~~~

Copies includes the original. Use 1–32 and two literal pixel steps. Each next pivot moves by that amount in canvas axes even while the shape turns. Negative steps are allowed. Parts of one stamp share opacity coverage. Overlapping copies blend separately in order.

Each copy uses one of the 2,048 marks and pays for every part. A transformed rectangle counts as two triangles, including on neutral frames of an animation. Each triangle pays for its own box. Literal identity keeps the ordinary rectangle. Thin parts can collapse when scaled down. Check every transformed extent fits ±8192 px, including hidden copies. If verification fails, shorten the row, thicken tiny parts or reduce the motion. There are no nested stamps or calculated step expressions.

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

Play signal.labp and check the loop. Editing the separate text does not update a packed copy. Repeat the packing command with the edited text and a new output name, such as signal-v2.labp. Verify and drop that new file onto the player. The output must be a **new filename** in an existing trusted directory on a volume supporting hard links. If it already exists, pick another name. The packer verifies a temporary file before linking it into place. An audio length error means the sample count differs from the visual timeline. Correct the recording or the frame count and recheck the last key and cues.

### Line up picture and sound

Compose or record separately. At playback the **one .labp file** contains both the exact text and the recording. There is no second file to start. For Saltglass use exactly 192,000 stereo sample frames. Start the recording at frame zero. At 24 fps each picture spans 2,000 stereo frames. The Follow changes at 0, 24, 48 and 72 line up with samples 0, 48,000, 96,000 and 144,000. At 192,000 the next loop begins. Check the seam in your editor.

~~~sh
./lab-player -pack-source examples/saltglass.lab.txt shore.pcm shore.labp
./lab-player -verify shore.labp
./lab-player -export shore.labp shore-frames
~~~

Use your own matching shore.pcm or substitute an authorized shore.ogg. A wrong length fails without padding or trimming. For other rates seek to the first sample at or after frame n, rounding n × 48,000 / FPS up. Playback follows the audio position, pausing and seeking both together. Silent playback uses elapsed time. Export writes the decoded WAV and a native PNG per frame. Import the sequence at its declared FPS with the WAV at zero. Display Layout only rearranges the panes. Landscape and portrait use identical timing. No Python or encoder is needed for playback.

### Optional Ogg preparation

If you already use FFmpeg with libvorbis, this example takes the first four seconds of an authorized recording for Passing Light. Use at least four seconds of input. This step trims longer recordings and does not pad short ones. The viewer never needs FFmpeg.

~~~sh
ffmpeg -n -i recording.wav -map 0:a:0 -map_metadata -1 -af "aresample=48000,atrim=end_sample=192000,asetpts=PTS-STARTPTS" -ac 2 -ar 48000 -c:a libvorbis -q:a 5 -bitexact -serial_offset 1 light.ogg
./lab-player -pack-source examples/passing-light.lab.txt light.ogg light.labp
./lab-player -verify light.labp
~~~

Use the same input and encoder build for repeatability. The [sample cutoff](https://ffmpeg.org/ffmpeg-filters.html#atrim) counts after resampling. The [bitexact option](https://ffmpeg.org/ffmpeg.html) and [fixed Ogg serial](https://ffmpeg.org/ffmpeg-formats.html#ogg) reduce variation across runs. Different builds may still differ. The packer checks the actual decoded length. For another piece replace 192000 with the exact stereo frame count from its timeline.

### Container for tool authors

The first 32 bytes use little-endian integers. Bytes 0–7 are ASCII LABSOUND. Byte 8 is 1. Byte 9 is 1 for PCM or 2 for Vorbis. Bytes 10–11 are zero. Five unsigned 32-bit fields at offsets 12, 16, 20, 24 and 28 give the source byte length, sound byte length, source CRC, sound CRC and CRC of bytes 0–27. Use IEEE CRC-32 over the exact bytes. Append the nonempty text, then the nonempty sound, then end the file. No padding, paths or other sections. CRC detects corruption and cannot prove authorship.

## Working limits

- Up to 256 KiB text, 12,000 physical lines, 512 bytes per line without newline and 65,536 tokens. Up to 64 tracks of 2–64 keys each, 64 shapes of 1–32 parts, 8 nonempty layers and 1,024 cues.
- Width and height 1–1,920, area ≤2,073,600 pixels, 1–30 integer fps and 1–1,800 frames. Require 3 × W × H × N ≤2 GiB even though no frame sequence is stored. Start at 960 × 540 landscape or 540 × 960 portrait at 24 fps. Test playback on the intended machine before increasing resolution.
- At most 2,048 layer marks, 4,096 expanded primitives per frame, 2 million expanded primitive visits per loop and 1 million clipped primitive-row visits per frame. A stamp counts all its parts. Hidden geometry still costs work.
- Each lab 1 frame starts at 8 × canvas area. Add 4 per pixel in each outward-rounded clipped bounding box, or 16 for a halo. Stay within 40 × canvas area per frame and peak cost × fps ≤1,990,656,000. Shrink large halos or use fewer overlapping shapes if a frame is rejected. Passing limits cannot guarantee smooth playback on every machine.

Lab 1 uses a solid background, opaque shapes and additive halos. Lab 2 also supports animated colors, opacity, a vertical sky gradient, cycles and position offsets. Neither version supports paths, arbitrary gradient fills, blur filters or scripts.

### Reading a budget error

The first rejected frame is numbered from zero. Compare cumulative work, work times fps and clipped primitive rows with their separate limits. The largest contributions identify lines worth editing. A stamp includes all its parts. A cheap last mark can take a scene over budget.

Thin diagonals pay for the entire clipped box, rounded outwards. For example, replace the first pair below with the second inside a shape. Keep the shared vertices and outer edges exact. Fully visible at an integer position, this reduces lab 1 work from 8,704 to 4,608 units. It doubles the primitives and still visits 64 rows in total.

~~~text
// One long rail
triangle 0 0 2 0 32 32
triangle 2 0 34 32 32 32
// Two shorter sections
triangle 0 0 2 0 16 16
triangle 2 0 18 16 16 16
triangle 16 16 18 16 32 32
triangle 18 16 34 32 32 32
~~~

Use hold as a switch. In a 96-frame work, try this y track on a small stamp near the origin. It moves above the canvas for frames 20 through 59. Check the entire shape or halo clears the edge. Offscreen geometry still counts toward expansion and coordinate limits.

~~~text
track lamp px {
  0 0
  20 -2000 hold
  60 0 hold
  96 0 hold
}
~~~

Smooth has zero velocity at both ends of each segment. Two smooth segments meet at rest on that axis, even without a repeated frame. Use linear keys at equal slopes for constant motion through a midpoint.

On POSIX systems newly packed files start owner-only (0600 or more restrictive). When sharing, explicitly copy with suitable destination permissions or grant the intended reader access. Check from the receiving account.
