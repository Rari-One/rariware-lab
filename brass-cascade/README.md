# Brass Cascade

A tall mechanical chime tower made for a phone held upright. Glowing marbles — gold, turquoise, coral, ivory and amber — drop from an antique-brass hopper and bounce down a diamond lattice of 38 tuned brass chime pins. Each pin is tuned left-to-right on G major pentatonic like a xylophone: low notes on the left, high notes on the right. Every impact flashes the pin, sends out an expanding chime ripple, and rings a vibraphone note panned to that exact column. At the bottom, six organ-length brass resonator tubes catch the marbles with a warm marimba anchor while a left-side brass chain lift carries returned marbles back up to the top hopper.

The picture and the sound come from one score. At 100 beats per minute and 30 frames per second, every eighth-note hop takes exactly 0.30 seconds (9 frames). Each marble launches with the exact parabolic velocity needed under constant gravity to land dead-center on its next pin on the exact beat of its note.

Made for a tall screen: 60 × 53 cells, 30 fps, 720 frames. One seamless 24-second loop with stereo sound: ten bars at 100 beats per minute.

## What to watch and listen for

| Time | Bars | Act | What you see | What you hear |
|---|---|---|---|---|
| 0.0 to 4.8 s | 1–2 | First drop | A solo gold marble drops from the center chute, tracing glowing parabolas down all seven rows and ringing the bottom resonator | `Gmaj9` → `Em9`, crisp undercut-vibraphone pin chimes over a bouncy pizzicato cello-register bass |
| 4.8 to 12.0 s | 3–5 | Canon | Turquoise, coral and ivory marbles join in staggered 1.5-beat canons, weaving interlocking trails across the diamond grid | `Cmaj9` → `D6/9` → `Gmaj9`, stereo-panned arpeggios, soft clockwork escapement ticks and airy pad |
| 12.0 to 19.2 s | 6–8 | The cascade | Up to five colored marbles dance simultaneously across the pegboard, sending overlapping chime ripples across the brass pins | `Em9` → `Cmaj9` → `Am9`, full polyrhythmic vibraphone & marimba shower |
| 19.2 to 24.0 s | 9–10 | Return to one | The shower thins back to a final gold marble as the left-side chain lift delivers the next marble to the top hopper | `D9sus4` → `Gmaj9`, resolving cleanly across the loop seam into bar 1 |

## Play it

Copy [brass-cascade.rwl](brass-cascade.rwl) into Lab Player's `artworks/` folder and relaunch, or drop it onto the open player. It is listed under **Vertical**. Turn on **Follow** to trace each visual and musical technique to its lines of code as the piece plays. Press **G** to preview the phone safe zones for YouTube Shorts and Reels — the entire pegboard and resonator rack sit cleanly inside the safe area.

To export frames and sound for short-form video, run from the `player/` folder into a new, empty directory:

```sh
./lab-player -export ../brass-cascade/brass-cascade.rwl brass-cascade-frames
```

That writes 720 PNG frames at 1080 × 1920 (the 540 × 954 grid scaled cleanly at 2× and centered with 6 pixels of background above and below), `audio.wav`, and `export.txt`.

## Run it or make a seeded variant

You need Python 3.10 or newer. Everything uses only the Python standard library — no external dependencies, no network access.

```sh
python pack.py                       # builds brass-cascade.rwl in this folder (~1 minute)
python pack.py --seed 42 custom.rwl  # build a variant with different marble paths
python sound.py                      # writes brass-cascade.wav (24 s stereo @ 48 kHz)
python score.py                      # prints the composed marbles and bounce count
python cascade.py 420                # previews frame 420 (of 720) in a 24-bit UTF-8 terminal
```

`pack.py` writes only the single `.rwl` archive with fixed ZIP timestamps, so running it with the same flags produces byte-for-byte identical output. `sound.py` writes only the WAV file named by `--out` (default `brass-cascade.wav`).

## Where to look in the code

- `score.py`: the single timeline shared by pictures and sound. `COL_MIDI` tunes the eleven columns left-to-right on G major pentatonic, `arc_pos()` solves exact projectile parabolas between pins in 0.30 s (9 frames), and `compose()` lays out the 22-marble four-act schedule.
- `sound.py`: the 48 kHz stereo synthesizer. `pin_chime()` models an undercut vibraphone bar (`1×` fundamental with gentle motor-vane tremolo + `4×` second bending mode), `resonator_hit()` adds the warm octave-down marimba catch, `pizzicato_bass()` and `escapement_tick()` drive the 100 BPM groove, and `schroeder_reverb()` primes its comb and all-pass filters from the loop tail so there is no seam.
- `cascade.py`: the 60 × 53 Braille-dot renderer. `draw_pegs_and_rings()` lights up struck brass pins with expanding circular chime ripples, `draw_marbles()` draws 7-step fading parabolic comet trails, `draw_resonators()` scales six bottom tubes from low to high, and `draw_frame_and_lift()` animates the periodic left-side chain lift.
- `pack.py`: assembles `brass-cascade.rwl` and its sixteen `Follow` markers.

## The physics and sound in it

- **Exact ballistic arcs:** To travel from pin $(x_0, y_0)$ to pin $(x_1, y_1)$ in time $T$ under constant gravity $g$, the launch velocity is $v_x = (x_1 - x_0)/T$ and $v_y = (y_1 - y_0 - \tfrac{1}{2}gT^2)/T$. Every bounce is a true parabola that lands on an exact musical eighth note.
- **Galton-board lattice:** Each row shifts half a pitch spacing left or right, so every bounce is a binary left/right step (like a Galton quincunx), turning a simple random walk into a melodic contour across the tuned columns.
- **Undercut vibraphone bars:** Straight metal bars have an inharmonic first overtone near $2.76\times$ the fundamental. Instrument makers mill an arch out of the underside of vibraphone and marimba bars to pull that second bending mode to exactly $4.0\times$ (two octaves up), giving `pin_chime()` its clean, bell-like ring.

## Techniques to look up

Projectile motion, Galton board (quincunx), undercut bar bending modes, vibraphone motor-vane tremolo, wavetable synthesis, pizzicato envelope shaping, Braille-dot sub-pixel rendering, 4×4 Bayer ordered dithering, equal-power panning, circular wrap-around Schroeder reverb, and soft clipping with `tanh`.

## Numbers

| | |
|---|---|
| Grid | 60 × 53 cells, 540 × 954 pixels, exports at exact 2× (1080 × 1908) inside 1080 × 1920 |
| Loop | 720 frames at 30 fps = 24.0 s, ten bars at 100 BPM (22 marbles, 176 bounces) |
| Decoded cells | 60 × 53 × 720 × 5 B = 10.9 MiB (45% of the v0.3.1 24 MiB limit) |
| Audio | 1,152,000 stereo pairs = exactly one loop; peak −1.0 dBFS |
| Package | about 4.7 MB, 7 files, 16 Follow markers |

## License

MIT License, Copyright (c) 2026 Rari-One. Original code, artwork and music use the repository's [MIT license](../LICENSE).

Made with: Gemini (Google), using Antigravity
