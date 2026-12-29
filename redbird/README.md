# Redbird

A small red bird wakes on its branch before dawn, hops in time to the music and then takes off. It flies over hills, villages and pine woods while the sun crosses the sky, and lands back on the same oak at nightfall. The sound is a warm, chiptune-flavored groove: a soft pad, a round bass, a gentle kick, hats and a shaker, and a sparse plucked melody.

The picture and the sound come from one score. The bird hops on each beat and beats its wings on the kick. Every melody note leaves a spark in the air behind it. The equalizer under the scene follows the notes as they sound.

Inspired by a cardinal at a winter feeder, which hops around as though it hears a beat nobody else can.

120 × 44 cells, 24 fps, 504 frames: one 21-second loop with stereo sound. That is 10 bars at 122 beats per minute, plus a short tail in which the last notes ring out.

## What to watch and listen for

| Time | Bar | What you see | What you hear |
|---|---|---|---|
| 0 to 2 s | 1 | Before dawn. The bird hops on its branch, once per beat | The pad fades in; hats start halfway through the bar |
| 2 to 4 s | 2 | Take-off. The hills begin to slide past, near ones faster than far ones | The groove arrives: kick, bass, shaker and the first melody notes |
| 4 to 16 s | 3 to 8 | Sunrise, midday, golden hour. Sparks trail the bird, one per melody note | The four-chord progression comes round twice |
| 16 to 20 s | 9 to 10 | Dusk. Windows and lamps light up, and the bird glides home | The melody's answer, then one long note on the home chord |
| 20 to 21 s | tail | Night. The bird settles and closes its eyes | The last notes ring out and fade to silence |

Then the loop starts again. The world is a ring, so the last frame leads straight into the first.

## Play it

Copy [redbird.rwl](redbird.rwl) into Lab Player's `artworks/` folder and relaunch, or drop it onto the open player. Turn on **Follow** to see, as each part of the loop plays, the code that draws or sounds it.

## Make your own variant

Use Python 3.10 or newer. The pictures need only the standard library. The sound needs NumPy, tested with `numpy==2.5.3`. From this folder:

```sh
python -m pip install numpy==2.5.3
python synth.py                               # writes redbird.wav
python synth.py --progression macro --out macro.wav
python synth.py --seed 9 --bpm 118 --intensity sparse --bars 8 --out calm.wav
python pack.py                                # writes redbird.rwl
```

`synth.py` writes one 48 kHz, 16-bit stereo WAV file, to `redbird.wav` or the path you give with `--out`. It takes about two seconds. `pack.py` takes the same flags and writes `redbird.rwl`, or the path you give as its last argument. It takes about fifteen seconds. Neither script uses the network, and neither writes anything else apart from Python's usual `__pycache__`. The same flags always give byte-for-byte the same file.

| Flag | Default | What it changes |
|---|---|---|
| `--seed` | 122 | The melody, the hat accents and the landscape |
| `--bpm` | 122 | The tempo. One bar lasts 240 ÷ bpm seconds |
| `--progression` | journey | The chords, one per bar. See the list below |
| `--intensity` | full | `sparse` drops the shaker and the backbeat tap, halves the kicks and thins the melody and bass |
| `--bars` | 10 | Bars of music before the tail |

| Progression | Key | Chords |
|---|---|---|
| journey | D | Dmaj7, Bm7, Gmaj7, Asus4 |
| macro | C | Am, F, C, G |
| lantern | F | Gm7, C7, Fmaj7, Dm7 |
| dawn | E | Amaj7, G#m7, F#m7, E |
| harbor | G | G, D/F#, Em7, Cadd9 |

To add a progression, add a line to `PROGRESSIONS` at the top of `score.py`. The defaults live in `DEFAULTS` just above it.

This packer retains the 900-frame limit for v0.3.1 compatibility. If you ask `pack.py` for more bars than that holds, it stops and tells you. `synth.py` has no such limit.

To see one frame in a UTF-8 terminal with 24-bit color, at least 120 × 44:

```sh
python redbird.py 240
```

## Where to look in the code

- `score.py`: the whole piece as a list of events, with no sound in it. `compose()` lays out the chords, melody, bass and drums. `voice_lead()` picks each chord's notes so the pad moves as little as possible. The melody is a seeded two-bar motif. It walks up and down the key's major pentatonic scale, and its notes on strong beats snap to the chord underneath.
- `synth.py`: the sound. `additive()` builds tones from sine waves. `pad()`, `pluck()`, `bass()` and `kick()` are the instruments. `noise_hit()` makes the hats, the shaker and the tap from seeded noise. `duck()` makes the pad dip on each kick. `room()` and `convolve()` are the reverb, and `render()` mixes everything and fades the end to silence.
- `redbird.py`: the pictures. `Journey.__init__` sets up the camera, the ring-shaped world and the scenery. `draw_bird()` makes the hops and wing beats, `draw_sparks()` follows the melody, and `band_levels()` drives the equalizer from the score instead of from the audio.
- `pack.py`: builds the `.rwl` package and its Follow markers.

## Techniques to look up

Additive synthesis, detuned chorus, a pitch-swept kick drum, a first-difference high-pass filter, sidechain ducking, a ping-pong delay, convolution reverb with a synthetic impulse response, equal-power panning, voice leading, the major pentatonic scale, value noise, parallax scrolling, eighth-block and Braille dot drawing, and ordered dithering.

## Numbers

| | |
|---|---|
| Grid | 120 × 44 cells |
| Loop | 504 frames at 24 fps = 21.0 s |
| Decoded cells | 120 × 44 × 504 × 5 B = 12.7 MiB (53% of the v0.3.1 24 MiB limit) |
| Audio | 1,008,000 stereo pairs = exactly one loop; peak −1 dBFS, average about −17 dBFS |
| Package | about 5.7 MB, 8 files |

## License

MIT License, Copyright (c) 2026 Rari-One. Original code, artwork and music use the repository's [MIT license](../LICENSE).

Made with: Claude Opus 5.5 (Anthropic), using Claude Code
