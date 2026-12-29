# Sky Lantern

A paper lantern lit above a quiet courtyard at night, made for a phone held upright. Warm air fills its saffron-orange paper dome until buoyancy lifts it clear of the eaves. It climbs through two ribbons of silver-blue mist that catch its warm glow, shedding glowing sparks that cool from white-gold to crimson ash as they fall. High in the midnight sky, the lantern shrinks into a golden star just as a fresh flame catches below at the courtyard eaves, closing the loop without a cut.

The picture and the sound come from one score. Every glowing ember detaches from the burner ring on the exact frame its koto-like string note sounds, panned gently to match the lantern's horizontal sway. Four singing bamboo-flute phrases float over the ascent above an F-major nocturnal pad, a warm cello-register bass, and a velvety low-passed night breeze.

Made for a tall screen: 60 × 53 cells, 30 fps, 720 frames. One seamless 24-second loop with stereo sound: eight bars at 80 beats per minute.

## What to watch and listen for

| Time | Bars | Act | What you see | What you hear |
|---|---|---|---|---|
| 0.0 to 5.0 s | 1–2 | Ignition & lift | The lantern warms above the silhouetted courtyard eaves and lifts smoothly upward as buoyancy overcomes gravity | `Fmaj9` → `Dm9`, warm cello bass, opening koto sparks, first bamboo-flute phrase (`F5`) |
| 5.0 to 14.0 s | 3–5 | Rising through mist | The lantern sways through two drifting silver-blue mist ribbons that catch its orange-gold light; embers drift down and cool along a blackbody ramp | `Bbmaj7` → `C6/9` → `Fmaj9`, denser stereo-panned spark cascade, second flute phrase (`G5`) |
| 14.0 to 20.5 s | 6–7 | High thermal | The lantern climbs past distant festival lanterns into the starry canopy, shrinking with perspective | `Am7` → `Bbmaj9`, higher softer sparks, third flute phrase (`A5`) |
| 20.5 to 24.0 s | 8 | Star & next flame | The high lantern dissolves gently into the starry sky while a fresh lantern catches fire at the courtyard eaves | `C9sus4` resolving into `Fmaj9`, closing flute phrase (`F5`) carrying across the loop seam |

## Play it

Copy [sky-lantern.rwl](sky-lantern.rwl) into Lab Player's `artworks/` folder and relaunch, or drop it onto the open player. It is listed under **Vertical**. Turn on **Follow** to trace each visual and musical technique to its lines of code as the piece plays. Press **G** to preview the phone safe zones for Reels and Shorts — the silhouetted eaves sit inside the bottom 20% margin while the rising lantern owns the clear middle of the frame.

To export frames and sound for short-form video, run from the `player/` folder into a new, empty directory:

```sh
./lab-player -export ../sky-lantern/sky-lantern.rwl sky-lantern-frames
```

That writes 720 PNG frames at 1080 × 1920 (the 540 × 954 grid scaled cleanly at 2× and centered with 6 pixels of background above and below), `audio.wav`, and `export.txt`.

## Run it or make a seeded variant

You need Python 3.10 or newer. Everything uses only the Python standard library — no external dependencies, no network access.

```sh
python pack.py                       # builds sky-lantern.rwl in this folder (~1 minute)
python pack.py --seed 29 custom.rwl  # build a variant with a different spark cascade
python sound.py                      # writes sky-lantern.wav (24 s stereo @ 48 kHz)
python score.py                      # prints every spark's frame, time, note, pan and lifetime
python sky_lantern.py 275            # previews frame 275 (of 720) in a 24-bit UTF-8 terminal
python sky_lantern.py 650            # previews the star-and-new-flame hand-off
```

`pack.py` writes only the single `.rwl` archive with fixed ZIP timestamps, so running it with the same flags produces byte-for-byte identical output. `sound.py` writes only the WAV file named by `--out` (default `sky-lantern.wav`).

## Where to look in the code

- `score.py`: the single timeline shared by pictures and sound. `lantern_state()` models thermal buoyancy lift, horizontal breeze sway, and perspective scaling; `next_lantern_glow()` times the seamless courtyard ignition; `compose()` generates the seeded F-major-pentatonic spark sequence.
- `sound.py`: the 48 kHz stereo synthesizer. `spark_pluck()` uses a Karplus-Strong delay line for koto-like silk-string plucks, `bamboo_flute()` builds a hollow odd-harmonic flute with delayed vibrato and filtered breath onset, `add_pad_and_bass()` lays down open nocturnal chords over a warm cello-register bass, `add_night_breeze()` shapes a deeply low-passed night breeze, and `schroeder_reverb()` primes its comb and all-pass filters from the loop tail so there is no seam.
- `sky_lantern.py`: the 60 × 53 Braille-dot renderer. `blackbody_rgb()` maps ember temperature to color, `draw_mist()` scatters warm lantern light onto the drifting mist ribbons, `draw_lantern()` shades the paper dome with subsurface glow and vertical bamboo ribs, and `draw_sparks()` wraps late sparks across the 24-second loop seam.
- `pack.py`: assembles `sky-lantern.rwl` and its sixteen `Follow` markers.

## The physics and sound in it

- **Thermal buoyancy:** Heating the air inside a paper lantern lowers its density relative to the cool night air outside. Once the buoyant lift exceeds the weight of the paper and bamboo frame, the lantern accelerates gently upward and settles into a steady terminal climb.
- **Blackbody cooling:** A glowing ember's color depends on its temperature (Planck's law). As a spark leaves the flame and radiates heat into the night air, it cools from incandescent white-gold (~3600 K) through saffron and tangerine to deep crimson (~1100 K) and ash.
- **Atmospheric scattering in mist:** Light from the lantern falls off roughly exponentially through mist droplets, turning the nearby silver-blue cloud band warm orange-gold as the lantern passes through it.
- **Cylindrical flute harmonics:** A bamboo flute behaves like an open-closed resonant air column with prominent odd harmonics (especially the 3rd) and a soft noise burst from the player's breath across the embouchure.

## Techniques to look up

Archimedes' buoyancy principle, Planckian blackbody radiation, subsurface light scattering, perspective foreshortening, cubic Hermite smoothstep easing, Braille-dot sub-pixel rendering, 4×4 Bayer ordered dithering, FNV-1a spatial hashing, Karplus-Strong plucked-string synthesis, wavetable synthesis with delayed vibrato, cascaded one-pole low-pass filtering, equal-power panning, circular wrap-around Schroeder reverb, and soft clipping with `tanh`.

## Numbers

| | |
|---|---|
| Grid | 60 × 53 cells, 540 × 954 pixels, exports at exact 2× (1080 × 1908) inside 1080 × 1920 |
| Loop | 720 frames at 30 fps = 24.0 s, eight bars at 80 BPM |
| Decoded cells | 60 × 53 × 720 × 5 B = 10.9 MiB (45% of the v0.3.1 24 MiB limit) |
| Audio | 1,152,000 stereo pairs = exactly one loop; peak −1.0 dBFS |
| Package | about 4.8 MB, 7 files, 16 Follow markers |

## License

MIT License, Copyright (c) 2026 Rari-One. Original code, artwork and music use the repository's [MIT license](../LICENSE).

Made with: Gemini (Google), using Antigravity
