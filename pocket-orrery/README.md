# Pocket Orrery

A miniature tabletop brass planetarium that ticks, turns, and chimes in a seamless 24-second loop. Three planets — copper Mercury, sea-glass Terra with a silver moon, and ringed ivory Saturn — glide along tilted elliptical orbits driven by integer harmonic ratios (4 : 2 : 1) around a pulsing golden Sun lamp.

Every note in the music comes from the geometry itself: each time a planet crosses a brass meridian wire it rings out from its exact left-to-right screen position, and twice per loop all three worlds line up in syzygy to send a shimmering resonance ring and brass-bell chord across the dial.

## What you will see and hear

- **Braille 3D projection.** The 120 × 40 cell frame maps to a 240 × 160 Braille dot canvas. Because each Lab Player cell has a 9:18 aspect ratio and Braille holds 2 × 4 dots, every dot is a true 1:1 square. Orbits are tilted by a 0.50 foreshortening factor and depth-sorted with the painter's algorithm so planets pass cleanly behind and in front of the central Sun.
- **Clockwork brass linkages.** Thin brass arms connect the central escapement hub to each planet's collar, while Saturn carries a tilted 14-degree ring and Terra carries a silver moon on an 8-revolution epicycle.
- **Synchronized D Lydian score.** At 80 BPM (8 bars = 24 s), Saturn's four quadrants shift a warm four-chord pad (`Dmaj7#11 -> Aadd9 -> Bm9 -> Gmaj7#11`), Terra plucks harp intervals, Mercury chimes on glass celesta notes, the moon pings on the off-beat, and the central escapement ticks every beat. All decay tails wrap circularly across the loop seam for zero clicks.

## Run it

Requires **Python 3.10 or newer** using only the standard library (no external dependencies, offline, deterministic).

```sh
python3 pocket-orrery/pack.py          # builds pocket-orrery/pocket-orrery.rwl (~10–20 s)
python3 pocket-orrery/sound.py         # writes pocket-orrery/pocket-orrery.wav (24 s stereo loop)
python3 pocket-orrery/score.py         # prints the synchronized orbital event schedule
python3 pocket-orrery/orrery.py 120    # previews frame 120 of 576 in a 24-bit color terminal
```

To validate the package against Lab Player's loader from the repository root:

```sh
python3 -I player/build_package.py --check
```

## Where to look in the code

- `score.py` — `PLANETS` and `build_events()` show how integer orbital ratios guarantee a seamless loop and derive every audio event directly from screen geometry.
- `orrery.py` — `BrailleCanvas` shows 2 × 4 Unicode Braille bitmasking (`U+2800..U+28FF`), and `render_frame()` shows painter's-algorithm depth sorting around the Sun.
- `sound.py` — `SIN_TABLE` and `_add_voice()` demonstrate wavetable additive/FM synthesis and circular-buffer tail wrapping (`(start + i) % TOTAL_SAMPLES`) so reverb decays seamlessly across frame 575 -> 0.
- `pack.py` — `find_passage()` locates Follow markers by searching the source rather than hard-coding line numbers, and `zip_entry()` fixes ZIP timestamps for byte-for-byte reproducible builds.

Made with: Grok Bot (Winnie)
