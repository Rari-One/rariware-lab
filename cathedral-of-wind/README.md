# Cathedral of Wind

One minute following a single breath of wind through a grand cathedral pipe organ. In the candlelit cellar beneath the floor, two leather-and-oak wedge bellows rise and fall, pushing luminous air up through a wooden wind trunk as a solitary C-minor pedal and stopped flute announce the fugue subject. Rising into the carved oak gallery, two ivory-and-ebony manuals and a wooden pedalboard light up live for every sounding note while brass drawstops pull out one by one. Inside the pipe chest, thirty-one graduated tin-and-copper pipes flare gold at their mouths and send vibrating ribbons of air upward as the harmony modulates into bright E-flat major. Out in the Gothic nave, a twelve-fold stained-glass rose window blazes in ruby, sapphire, emerald, and amber on every full-organ Trumpet chord, before the view tilts up into the soaring ribbed stone vault for a radiant C-major Picardy resolution that fades serenely back into the waking cellar.

## Listen through the journey

| Measures | Chapter | Registration | What to watch & hear |
| --- | --- | --- | --- |
| 1–4 | I · The Bellows | `16' Bourdon`, `8' Gedackt` | Twin cellar bellows breathe wind into the central trunk as the solo flute states the C-minor subject above a deep pedal. |
| 5–8 | II · The Console | `+ 8' Principal`, `4' Octave` | Four-voice counterpoint lights up the exact active keys and pedals in voice-coded color while stops draw outward. |
| 9–12 | III · The Pipe Chest | `+ 2' Mixture III` | The harmony brightens into E-flat major; speaking pipe mouths flare gold and release rising ribbons of air. |
| 13–16 | IV · The Rose Window | `+ 8' Trumpet Tutti` | Full cathedral tutti blazes through twelve stained-glass petals, diagonal sunbeams, and expanding acoustic wave rings. |
| 17–20 | V · The Vault | `Picardy Release` | The counterpoint converges onto a luminous C-major Picardy third under ribbed stone before the upper ranks retire into the room. |

## Bounds

Built near the ceiling of a version 1 Lab Player package:

| | This piece | v0.3.1 limit |
| --- | --- | --- |
| Frames & duration | 900 frames at 15 fps (60.0 s) | 900 frames |
| Decoded cells | 124 × 45 × 900 (25,110,000 B) | 24 MiB (99.8%) |
| Audio | 11,520,000 B (48 kHz stereo) | 12 MiB (91.6%) |
| Source listings | 6 | 8 |
| Follow markers | 30, all with line ranges | 1,024 |

## Play it

Copy [cathedral-of-wind.rwl](cathedral-of-wind.rwl) into Lab Player's `artworks/` folder and relaunch. Turn on **Follow** to trace the four-voice score, stop recipes, live console, speaking pipes, stained glass, and stone reverb across all six Python files.

## Regenerate

Requires Python 3.10+ and NumPy (tested with `numpy==2.5.5` for vectorized Braille rendering and stereo additive synthesis). Generation runs offline with fixed random seeds (`1685`, `1750`), so every rebuild is reproducible byte for byte, and writes only `cathedral-of-wind.rwl` beside `pack.py` (or to the path passed as its first argument).

```sh
cd cathedral-of-wind
python -m pip install numpy==2.5.5
python pack.py
```

To inspect any single frame (`0` to `899`) in a 24-bit UTF-8 terminal (at least 124 × 45):

```sh
python pack.py --frame 605
```

## Where to look

- **Readable four-voice fugue score** (`BARS` in `score.py`). Each bar lists Soprano, Alto, Tenor, and Pedal using tokens like `Eb5:1.5` (pitch and duration in quarter beats at `80 BPM`).
- **Additive organ stop recipes** (`STOP_RECIPES` and `_pipe_note` in `pipes.py`). Stopped wood pipes (`Gedackt`, `Bourdon`) emphasize odd harmonics; open tin `Principal` and `Octave` ranks balance even and odd partials; the `Trumpet 8'` reed adds bright upper harmonics up to the eighth partial, each with subtle pipe-mouth air chiff and slight chorus detuning.
- **Circular-buffer cathedral reverb** (`render` in `pipes.py`). Eight prime-spaced `np.roll` reflection taps smoothed by a short low-pass kernel create a warm stone nave decay that wraps seamlessly across the 60-second seam.
- **Live MIDI-driven console and pipe chest** (`render_console` and `render_pipe_chest` in `chamber.py`). Both chambers query `active_notes(t)` directly from the score so every key, pedal, drawstop, and speaking pipe mouth matches the exact notes sounding in `audio.pcm`.
- **Harmonic stained-glass rose window** (`render_rose_window` in `nave.py`). Twelve radial petals and three concentric rings modulate their brightness from the four live voice envelopes while expanding standing-wave rings mark each soprano attack.

## Files

- `stage.py` — master 60-second clock, chapter table, and vectorized Braille canvas
- `score.py` — 20-bar four-voice organ score, stop registration, and live note queries
- `pipes.py` — 6-stop additive organ synthesizer and wrapped cathedral stereo reverb
- `chamber.py` — Bellows Cellar, Live Console, and Pipe Chest (Chapters I–III)
- `nave.py` — Stained-Glass Rose Window and Ribbed Gothic Vault (Chapters IV–V)
- `pack.py` — chapter crossfades, HUD engravings, terminal preview, and `.rwl` packager
- `cathedral-of-wind.rwl` — the playable Lab Player package

Original code, artwork, and organ composition use the repository's [MIT license](../LICENSE).

Made with: Neon 4 (Google), using Google Antigravity
