# Glass & Grain

A tall brass-and-glass hourglass, made for a phone held upright. Golden quartz sand pours steadily through the waist while an inverted funnel hollows out the upper bulb and a conical dune climbs the lower one. Luminous mineral grains — gold, amber, rose quartz, copper and pale quartz — drop through the stream, flash as they strike the apex, and tumble down the left or right slope. Near the end of the loop, the whole hourglass turns 180 degrees in a suspended cloud of falling gold, settling into the fresh upper bulb so the loop begins again without a cut.

The picture and the sound come from one score. Every luminous grain strikes the dune on the exact frame its note sounds, and its stereo pan matches the side of the cone it rolls down. The sound is a warm acoustic miniature in E Lydian: Karplus-Strong plucked overtones blended with crisp modal glass taps, a silky filtered-noise sand flow shaped by Beverloo's law, a glass-harmonica chord pad over a phone-friendly bass, and a warm brass resonance as the frame turns.

Made for a tall screen: 60 × 53 cells, 30 fps, 720 frames. One seamless 24-second loop with stereo sound: eight bars at 80 beats per minute.

## What to watch and listen for

| Time | Bars | Act | What you see | What you hear |
|---|---|---|---|---|
| 0.0 to 6.0 s | 1–2 | First stream | Freshly turned hourglass; a golden thread drops onto the bare lower glass floor and starts a small cone | `Emaj9` → `F♯6/9` glass pad and bass, steady sand hiss, first plucked mineral grains |
| 6.0 to 15.0 s | 3–5 | Steady measure | An inverted funnel carves into the upper sand while the lower dune climbs at the angle of repose; grains flash and roll down both slopes | `C♯m9` → `Aadd9` → `Emaj9`, lively stereo-panned mineral cascade |
| 15.0 to 20.4 s | 6–7 | Final grains | The upper bulb drains to its last funnel; the stream thins and breaks into individual glowing grains | `G♯m7` → `Aadd9`, notes space out and the sand hiss tapers to stillness |
| 20.4 to 24.0 s | 8 | The turn | Brief stillness, then the brass-and-glass frame rotates 180 degrees as sand loosens into a swirling golden cloud and settles into the new upper bulb | `Bsus4` brass swell, nine cascading glass-bead glints and a warm seating thud whose reverb wraps into bar 1 |

## Play it

Copy [glass-and-grain.rwl](glass-and-grain.rwl) into Lab Player's `artworks/` folder and relaunch, or drop it onto the open player. It is listed under **Vertical**. Turn on **Follow** to trace each visual and musical technique to its lines of code as the piece plays. Press **G** to preview the phone safe zones for Reels and Shorts — the hourglass sits centered in the clear middle of the frame.

To export frames and sound for short-form video, run from the `player/` folder into a new, empty directory:

```sh
./lab-player -export ../glass-and-grain/glass-and-grain.rwl glass-and-grain-frames
```

That writes 720 PNG frames at 1080 × 1920 (the 540 × 954 grid scaled cleanly at 2× and centered with 6 pixels of background above and below), `audio.wav`, and `export.txt`.

## Run it or make a seeded variant

You need Python 3.10 or newer. Everything uses only the Python standard library — no external dependencies, no network access.

```sh
python pack.py                       # builds glass-and-grain.rwl in this folder (~1 minute)
python pack.py --seed 19 custom.rwl  # build a variant with a different grain cascade
python sound.py                      # writes glass-and-grain.wav (24 s stereo @ 48 kHz)
python score.py                      # prints every grain's frame, time, note, pan and mineral
python glass_and_grain.py 248        # previews frame 248 (of 720) in a 24-bit UTF-8 terminal
python glass_and_grain.py 668        # previews the mid-flip frame
```

`pack.py` writes only the single `.rwl` archive with fixed ZIP timestamps, so running it with the same flags produces byte-for-byte identical output. `sound.py` writes only the WAV file named by `--out` (default `glass-and-grain.wav`).

## Where to look in the code

- `score.py`: the single timeline shared by pictures and sound. `flow_rate()` and `sand_fraction()` model Beverloo's constant-rate pour, `flip_angle()` eases the 180-degree rotation, and `compose()` generates the seeded E-major-pentatonic grain cascade.
- `sound.py`: the 48 kHz stereo synthesizer. `grain_strike()` blends a Karplus-Strong delay line with a `2.756×` modal glass partial, `add_sand_flow()` filters seeded white noise through the live flow envelope, `add_pad_and_bass()` uses wavetables with strong 2nd and 3rd harmonics for phone speakers, `add_turn_resonance()` scores the 180-degree flip, and `schroeder_reverb()` primes its comb and all-pass filters from the loop tail so there is no seam.
- `glass_and_grain.py`: the 60 × 53 Braille-dot renderer. `bulb_radius()`, `height_for_upper_volume()` and `apex_for_lower_volume()` conserve 3D volume of revolution between the upper funnel and lower cone. `draw_hourglass()` uses inverse 2D rigid-body rotation so the glass and brass turn cleanly without rotation holes, while lighting stays anchored to the room's fixed upper-left light source.
- `pack.py`: assembles `glass-and-grain.rwl` and its seventeen `Follow` markers.

## The physics and sound in it

- **Beverloo's law:** Unlike a water clock, whose flow slows as water depth drops, dry sand flows through a narrow hourglass neck at a nearly constant rate because friction against the glass walls supports the weight of the column above the orifice.
- **Angle of repose:** Dry quartz grains pile up to a steepest stable slope of about 32 degrees (`tan 32° ≈ 0.62`); steeper grains avalanche down the slope, carving an inverted funnel above and building a conical dune below.
- **Volume of revolution:** Because the blown-glass bulb widens away from the neck, the lower cone climbs quickly at first and then slows as it spreads across the wider belly. Integrating $r(u)^2\,du$ keeps total sand volume conserved throughout the pour.
- **Phones can't play deep bass:** Small phone speakers roll off below about 150 Hz, so `BASS_TABLE` boosts the 2nd and 3rd harmonics; your ear reconstructs the low root via the missing-fundamental effect.

## Techniques to look up

Beverloo's law, angle of repose, solids of revolution, inverse 2D rigid-body rotation, cubic Hermite smoothstep easing, Braille-dot sub-pixel rendering, 4×4 Bayer ordered dithering, FNV-1a spatial hashing, Karplus-Strong plucked-string synthesis, free-bar modal partials, wavetable synthesis with detuned chorus, missing-fundamental bass, one-pole high-pass and low-pass noise filtering, equal-power panning, circular wrap-around Schroeder reverb, and soft clipping with `tanh`.

## Numbers

| | |
|---|---|
| Grid | 60 × 53 cells, 540 × 954 pixels, exports at exact 2× (1080 × 1908) inside 1080 × 1920 |
| Loop | 720 frames at 30 fps = 24.0 s, eight bars at 80 BPM |
| Decoded cells | 60 × 53 × 720 × 5 B = 10.9 MiB (45% of the v0.3.1 24 MiB limit) |
| Audio | 1,152,000 stereo pairs = exactly one loop; peak −1.0 dBFS, average −12.1 dBFS |
| Package | about 4.7 MB, 7 files, 17 Follow markers |

## License

MIT License, Copyright (c) 2026 Rari-One. Original code, artwork and music use the repository's [MIT license](../LICENSE).

Made with: Gemini (Google), using Antigravity
