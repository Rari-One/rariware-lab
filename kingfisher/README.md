# Kingfisher

A kingfisher spends one day on a branch over a river pool, from the first light to the first stars. It bobs on every beat while dew drips from the leaves above, one drop for every note of the melody. Halfway through, it dives straight down, snatches a fish, bursts back out and knocks the fish against the branch before swallowing it. At dusk the notes turn into fireflies. The sound is a bright chiptune groove: a soft pad, a bouncing triangle bass, a kick, hats and a finger snap, and a 25% pulse-wave melody, with sweeps, splashes and a call for the hunt.

The picture and the sound come from one score. Each dew drop lands on the pool exactly when its note sounds, and its ripple runs out across the surface. Low notes drip near the trunk and high notes far out over the water, and the sound is panned the same way. The thirty reeds on the riverbed are an equalizer, driven by the notes as they sound.

Made for a tall screen: 60 × 53 cells, 30 fps, 750 frames. One 25-second loop with stereo sound: 12 bars at 120 beats per minute, plus a one-second tail in which the last notes ring out.

## What to watch and listen for

| Time | Bar | What you see | What you hear |
|---|---|---|---|
| 0 to 2 s | 1 | Before dawn. The bird wakes on its branch | The pad fades in; hats start halfway through the bar |
| 2 to 10 s | 2 to 5 | Sunrise. The bird bobs on every beat; dew drips and rings out on the pool | The groove arrives: kick, snap, bass and the melody. A call at 3.75 s |
| 10 to 12 s | 6 | The dive. A crouch, then straight down into the water and onto a fish | The beat drops out. A falling sweep, a splash, a gulp underwater |
| 12 to 14 s | 7 | Back out of the water and up to the branch with the fish | A rising sweep, a second splash, and the groove returns |
| 14 to 16 s | 8 | The bird knocks the fish against the branch, once per beat | Four woodblock knocks on the beat |
| 16 to 22 s | 9 to 11 | It swallows the fish and calls. Golden hour, sunset, dusk. The notes become fireflies | The melody's last phrases |
| 22 to 25 s | 12 and tail | Night. The bird closes its eyes | One long note on the home chord, then silence |

Then the loop starts again. The last frame of night leads straight into the first frame before dawn, and every fish is back where it started.

## Play it

Copy [kingfisher.rwl](kingfisher.rwl) into Lab Player's `artworks/` folder and relaunch, or drop it onto the open player. It is listed under **Vertical**. Turn on **Follow** to see, as each part of the loop plays, the code that draws or sounds it. Press **G** to see the areas short-form video apps cover.

## Make your own variant

The terminal still uses only the standard library. To rebuild the sound or the package, use Python 3.12 or newer and the tested NumPy version below. From this folder:

```sh
python -m pip install numpy==2.5.3
python synth.py                               # writes kingfisher.wav
python synth.py --key millpond --out millpond.wav
python synth.py --seed 4 --bpm 112 --out slower.wav
python pack.py                                # writes kingfisher.rwl
```

`synth.py` writes one 48 kHz, 16-bit stereo WAV file, to `kingfisher.wav` or the path you give with `--out`. It takes about two seconds. `pack.py` takes the same flags and writes `kingfisher.rwl`, or the path you give as its last argument. It takes about fifteen seconds. Neither script uses the network, and neither writes anything else apart from Python's usual `__pycache__`. The same flags give byte-for-byte the same file when rebuilt in the same Python and NumPy environment.

| Flag | Default | What it changes |
|---|---|---|
| `--seed` | 31 | The melody's rhythm cells and contour, and the hat accents |
| `--bpm` | 120 | The tempo. One bar lasts 240 ÷ bpm seconds, and the whole story speeds up or slows down with it |
| `--key` | riverbank | The key and its four chords. See the list below |
| `--bars` | 12 | Bars of music before the tail. At least 10, so the story fits |

| Key | Tonic | Chords |
|---|---|---|
| riverbank | G | Gmaj7, Em7, Cmaj7, D6 |
| millpond | A | A, F#m7, Dadd9, Esus4 |
| estuary | E♭ | Cm7, A♭maj7, E♭maj7, B♭6 |

To add a key, add a line to `KEYS` near the top of `score.py`. This packer retains the v0.3.1 limit of 900 frames, so at 30 fps it can generate a loop up to 30 seconds. If you ask `pack.py` for more, it stops and tells you.

To see one frame in a UTF-8 terminal with 24-bit color, at least 60 × 53:

```sh
python kingfisher.py 345
```

## Where to look in the code

- `score.py`: the whole piece as a list of events, with no sound in it. `story()` says on which beat the bird dives, catches, surfaces and knocks its fish. `compose()` lays out the chords, melody, bass, drums and the sounds of the hunt. The melody strings together seeded rhythm cells and shapes each two-bar phrase into an arch over the major pentatonic scale.
- `synth.py`: the sound. `pulse()` and `triangle()` build band-limited waves from their Fourier series. `lead()`, `pad()`, `bass()` and `kick()` are the band; `dive()`, `rise()`, `splash()`, `bloop()`, `chirp()` and `knock()` are the hunt. `echo()` is a ping-pong delay, `duck()` makes the pad dip on each kick, and `room()` is a four-line feedback delay network. `render()` mixes everything, rounds off the loudest peaks with a soft clipper and fades the end to silence.
- `kingfisher.py`: the pictures. `Day.__init__` sets up the leaves, the far bank and the fish. `draw_sky()` and `draw_water()` dither the light with shade blocks, `draw_notes()` times each drop to land on its note, `draw_bird()` follows the story, and `band_levels()` drives the reeds from the score instead of from the audio.
- `pack.py`: builds the `.rwl` package and its Follow markers.

## Techniques to look up

Fourier series of pulse and triangle waves, band-limiting, additive synthesis, detuned chorus, a pitch-swept kick drum, a first-difference high-pass filter, a moving-average low-pass filter, sidechain ducking, a ping-pong delay, a feedback delay network with a Hadamard matrix, soft clipping with tanh, equal-power panning, voice leading, the major pentatonic scale, value noise, FNV-1a hashing, ordered dithering, quadrant and eighth-block drawing, and projectile motion.

## Numbers

| | |
|---|---|
| Grid | 60 × 53 cells, 540 × 954 pixels, centered at 2× in the 1080 × 1920 export |
| Loop | 750 frames at 30 fps = 25.0 s, twelve bars at 120 BPM plus a 1 s tail |
| Decoded cells | 60 × 53 × 750 × 5 B = 11.4 MiB (47% of the v0.3.1 24 MiB limit) |
| Audio | 1,200,000 stereo pairs = exactly one loop; peak −1 dBFS, average about −16 dBFS |
| Package | about 7.0 MB, 8 files |

## License

MIT License, Copyright (c) 2026 Rari-One. Original code, artwork and music use the repository's [MIT license](../LICENSE).

Made with: Grok (xAI), using Winnie
