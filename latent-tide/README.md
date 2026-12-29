# Latent Tide

What does a machine dream of when the terminal goes quiet? A dark-glass tide breathes under a pulsing cursor, the one light left on. Then bright nodes lift out of the water one by one and link into a slowly turning tower of light, with a violet core turning the other way inside it and an amber spire on top. The sky opens. Electric-blue rain falls into the tide and aurora curtains sweep across the sky. Then the rain turns to embers, the tower opens out and dissolves into stars and mist, and the tide settles back into its first breath. The sound is a slow dream in D Dorian: a warm analog hum and pad, crystal pings, FM glass arpeggios, warm memory bells, crystalline raindrop plucks, a swelling bass and an airy choir.

The picture and the sound come from one score. Every node chimes on the frame it ignites, and its note comes from the chord of that bar, with a quiet fifth above. Every bright raindrop lands on the water on the exact frame its pluck sounds, then rings out in two widening ripples. Its column follows its pitch, low notes to the left and high notes to the right, and the sound is panned the same way. The cursor pulses on every crystal ping.

Made for a tall screen: 60 × 53 cells, 30 fps, 780 frames. One seamless 26-second loop with stereo sound: thirteen bars at 120 beats per minute. There is no silence at the seam. Notes that ring past the end wrap around to the start, and the last frame flows straight into the first.

## What to watch and listen for

| Time | Act | What you see | What you hear |
|---|---|---|---|
| 0 to 6 s | Carrier sleep | The tide breathes once a bar. The cursor on the horizon pulses, three carrier traces sway above the water and motes drift up | The low carrier hum and the pad, with a crystal ping on every breath |
| 6 to 13 s | Constellation wake | 32 nodes lift out of the tide and link into the tower: a base, four twisted rings, the violet core and, at 12.5 s, the amber spire | An FM glass arpeggio, one note per node. Three amber memory nodes ring warm bells. A soft bass comes in |
| 13 to 20.5 s | Electric-blue rain | 39 bright drops and a fine drizzle fall into the tide. Ripples cross and brighten. Aurora curtains sway over the tower | One crystalline pluck per bright drop on a triplet grid, over a swelling bass and an airy choir |
| 20.5 to 26 s | Fold back to stillness | The rain turns to embers. The tower opens out and dissolves from the spire down into stars and mist. The tide settles | The spire and the top ring chime softly downward as they dissolve. Then the pings come back at 22 and 24 s |

Then the loop starts again. The tide, the cursor, the stars and the motes all move in whole cycles of the loop, so frame 779 leads straight into frame 0.

## Play it

Copy [latent-tide.rwl](latent-tide.rwl) into Lab Player's `artworks/` folder and relaunch, or drop it onto the open player. It is listed under **Vertical**. Turn on **Follow** to see, as each part of the loop plays, the code that draws or sounds it. Press **G** to see the areas short-form video apps cover. The tower and the cursor sit in the clear middle of the frame.

## Make your own variant

The pictures use only the standard library. To rebuild the sound or the package, use Python 3.12 or newer and the tested NumPy version below. From this folder:

```sh
python -m pip install numpy==2.5.5
python synth.py                               # writes latent-tide.wav
python synth.py --key lydian --out lydian.wav
python synth.py --seed 3 --out other-rain.wav
python pack.py                                # writes latent-tide.rwl
```

`synth.py` writes one 48 kHz, 16-bit stereo WAV file, to `latent-tide.wav` or the path you give with `--out`. It takes about five seconds. `pack.py` takes the same flags and writes `latent-tide.rwl`, or the path you give as its last argument. It takes about twenty seconds. Neither script uses the network, and neither writes anything else apart from Python's usual `__pycache__`. The same flags give byte-for-byte the same file when rebuilt in the same Python and NumPy environment.

| Flag | Default | What it changes |
|---|---|---|
| `--seed` | 7 | The rain: which slots get a drop, and each drop's note, column, depth and color |
| `--key` | dorian | The thirteen chords. See the list below |

| Key | Home chord | Feel |
|---|---|---|
| dorian | Dm9 | Dm9, B♭maj9, Fmaj9, Cadd9 and a G6/9: warm and wistful |
| lydian | Fmaj9 | Fmaj9, G6/9, Am9: bright and floating |
| minor9 | F♯m9 | F♯m9, Dmaj9, Amaj9, Eadd9, Bm9: darker and deeper |

To add a key, add a line of thirteen chords to `KEYS` near the top of `score.py`. End on the chord you start with, so the loop closes. The chord names it understands are m9, maj9, add9 and 6/9.

To see one frame in a UTF-8 terminal with 24-bit color, at least 60 × 53:

```sh
python latent_tide.py 510
```

## Where to look in the code

- `score.py`: the whole piece as a list of events, with no sound in it. `constellation()` builds the tower and says on which five-frame step each node ignites and dissolves. `rain()` lays the bright drops on the triplet grid, each with a note from its bar's chord. `compose()` adds the pad, the pings, the glass and bells, the plucks, the bass, the choir and the falling chimes of the fold.
- `synth.py`: the sound. `carrier()` is the hum, with every frequency nudged to a whole number of cycles per loop. `pad()` is detuned additive sawtooth waves, `ping()` inharmonic partials, `glass()` and `memory()` FM synthesis, `pluck()` stretched harmonics and `choir()` harmonics shaped by vowel formants. `wrap_add()` folds every tail back into the loop, `echo()` is a ping-pong delay that wraps around and `room()` is a feedback delay network run over three loops.
- `latent_tide.py`: the pictures. `Canvas` keeps the brightest light in each cell and turns fine detail into Braille dots. `draw_tide()`, `draw_carrier()` and `draw_beacon()` are the sleeping world. `project()` places the tower's nodes in 3D with perspective, and `draw_structure()` grows and dissolves its edges, shaded by depth. `draw_rain()` times each drop to land on its note, `draw_ripples()` spreads its rings, `draw_aurora()` hangs the curtains and `draw_embers()` closes the dream.
- `pack.py`: builds the `.rwl` package and its twenty Follow markers, five per act.

## Techniques to look up

Additive synthesis, band-limited sawtooth waves, detuned chorus, inharmonic partials, FM synthesis, modulation index envelopes, vowel formants, vibrato by phase modulation, raised-cosine envelopes, equal-power panning, a ping-pong delay, a feedback delay network with a Hadamard matrix, circular convolution for seamless loops, soft clipping with tanh, the Dorian and Lydian modes, extended chords, triplet subdivision, 3D rotation, perspective projection, depth cueing, wireframe rendering, ordered dithering, FNV-1a hashing, Braille-dot drawing and periodic motion.

## Numbers

| | |
|---|---|
| Grid | 60 × 53 cells, 540 × 954 pixels, centered at 2× in the 1080 × 1920 export |
| Loop | 780 frames at 30 fps = 26.0 s, thirteen bars at 120 BPM |
| Tower | 32 nodes and 84 edges; every ignition, dissolve and drop on the five-frame triplet grid |
| Decoded cells | 60 × 53 × 780 × 5 B = 11.8 MiB (49% of the v0.3.1 24 MiB limit) |
| Audio | 1,248,000 stereo pairs = exactly one loop; peak −1 dBFS, average about −13 dBFS |
| Package | about 7.1 MB, 8 files |

## License

MIT License, Copyright (c) 2026 Rari-One. Original code, artwork and music use the repository's [MIT license](../LICENSE).

Made with: Grok (xAI), using Winnie
