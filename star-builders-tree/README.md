# The Star-Builder's Tree

A golden winter spark darts into a quiet snowy clearing, weaving a frost-dusted pine tier by tier, hanging sixteen glowing jewel ornaments, sweeping warm golden fairy-light garlands across the boughs, and climbing to ignite a radiant eight-pointed crowning star. A golden light wave cascades down the tree as pastel winter aurora ribbons shimmer overhead, before a gentle flurry of golden snow returns a single spark from the star back to the opening frame in a seamless 42-second vertical loop.

The picture and the sound come from one score. Every woven bough, hung jewel, swept garland bulb, and the crowning-star ignition line up with a note in a 28-bar G-major waltz: celesta, glockenspiel, pizzicato bass, a winter string pad, and sleigh bells.

Made for a tall screen: 60 × 53 cells, 120 × 212 square Braille sub-pixels, 20 fps, 840 frames. One seamless 42-second loop with stereo sound.

## What you will see and hear

- **The spark.** A golden comet weaves the six pine tiers, hangs the ornaments, sweeps the garlands, spirals to the crown, then condenses back into a spark that crosses the loop seam.
- **The tree.** Frost-dusted evergreen tiers bloom from the bottom up. Sixteen jewel ornaments pop in with a halo; five catenary garlands chase with warm fairy lights.
- **The crown.** At 26.0 s the eight-pointed star ignites, a shockwave ring expands, and a golden light wave runs down the boughs while winter aurora ribbons shimmer overhead.
- **Sound.** Celesta waltz melody, glockenspiel sparkles panned to the spark and ornaments, pizzicato bass on the waltz downbeat, a breathing string pad, and sleigh-bell pulses. Note tails wrap across the loop so the seam stays continuous.

## Run it

You need Python 3.10 or newer. Everything uses the standard library: there are no dependencies, no network access, and no extra assets.

From the repository root:

```sh
python3 star-builders-tree/pack.py         # builds star-builders-tree.rwl in this folder
python3 star-builders-tree/score.py        # prints the act timeline, event counts, and spark seam
python3 star-builders-tree/sound.py        # synthesizes the loop and prints RMS / seam diagnostics
python3 star-builders-tree/tree.py 540     # shows frame 540 (of 840) in a UTF-8 terminal with 24-bit color
```

`pack.py` writes only `star-builders-tree.rwl` beside itself, or to the path you pass as its first argument. ZIP entries use a fixed date, so running it again in the same environment produces the same bytes. `score.py`, `sound.py`, and `tree.py` write no files.

Copy `star-builders-tree.rwl` into Lab Player's `artworks/` folder and relaunch, or drop it onto the open player. It is listed under **Vertical**. Turn on **Follow** to jump to the code behind what you see and hear. Press **G** to preview the phone safe zones for Reels and Shorts.

To export frames and sound for short-form video, run from the `player/` folder into a new, empty directory:

```sh
./lab-player -export ../star-builders-tree/star-builders-tree.rwl star-builders-tree-frames
```

That writes 840 PNG frames at 1080 × 1920 (the 540 × 954 grid scaled at 2× and centered), `audio.wav`, and `export.txt`.

## Where to look in the code

- `score.py`: the shared timeline. `spark_state()` is the unbroken spark path, including the handoff across the loop seam. `TIERS`, `ORNAMENTS`, and `GARLANDS` place the tree. `build_events()` writes every note.
- `tree.py`: the Braille renderer. `_draw_trunk_and_pine()` blooms each tier, `_draw_ornaments()` hangs the jewels, `_draw_garlands()` drapes the catenaries, and `_draw_crowning_star()` lights the crown.
- `sound.py`: the 48 kHz stereo synthesizer. `_synth_celesta()`, `_synth_glock()`, and `_synth_bass()` are additive voices; `_add_winter_pad()` crossfades chords; `_apply_circular_shimmer()` wraps the hall delay around the loop.
- `pack.py`: builds the `.rwl` package. `find_passage()` locates Follow markers by searching the source, and `zip_entry()` fixes ZIP timestamps for byte-for-byte rebuilds.

## Techniques to look up

Braille-dot sub-pixel drawing, a catenary curve, Catmull–Rom spline interpolation, cubic Hermite smoothstep easing, integer-cycle periodic motion, additive synthesis, equal-power (constant-power) panning, circular delay / wrap-around mixing, and `tanh` soft clipping.

## Numbers

| | |
|---|---|
| Grid | 60 × 53 cells, 540 × 954 pixels, exports at 2× inside 1080 × 1920 |
| Loop | 840 frames at 20 fps = 42.0 s, 28 bars of 3/4 at 120 BPM |
| Decoded cells | 60 × 53 × 840 × 5 B = 12.7 MiB (53% of the v0.3.1 24 MiB limit) |
| Audio | 2,016,000 stereo pairs = exactly one loop |
| Package | about 9.2 MB, 8 files, 14 Follow markers |

## License

MIT License, Copyright (c) 2026 Rari-One. Original code, artwork and music use the repository's [MIT license](../LICENSE).

Made with: Grok Bot (Winnie)
