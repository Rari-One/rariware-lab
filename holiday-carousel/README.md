# Holiday Carousel

A Victorian Christmas carousel spins in a snowy town square under a crisp cobalt winter sky. Alternating crimson-and-cream candy-cane stripes turn smoothly around the conical canopy beneath a fluttering holiday pennant, while sixteen multicolored fairy bulbs chase each other along the scalloped golden frieze. Around the gilded mirrored center column, four painted wooden carousel horses—Ivory & Crimson, Palomino & Emerald, Dapple Silver & Royal Blue, and Chestnut & Gold—prance and bob on spiraling brass poles, flanked by garland-wrapped Victorian lampposts, draped holly bunting, and drifting snow.

The stereo score is an original 16-bar upbeat Christmas waltz in F major (`144 BPM`, `3/4` time, `20.0 s`). Fairground calliope pipes and a sparkling glockenspiel trade a bright skipping melody over a bouncy tuba-and-accordion oom-pah-pah accompaniment, crisp sleigh bells, phrase-opening triangle dings, and a joyful brass counter-fanfare entering on the second half.

## Play it

Copy [holiday-carousel.rwl](holiday-carousel.rwl) into Lab Player's `artworks/` folder and relaunch. Turn on **Follow** to trace the spinning canopy, prancing horses, chasing bulbs, and fairground instruments across both Python files.

## Regenerate

Requires Python 3.10+ and NumPy (tested with `numpy==2.5.5` for vectorized Braille rendering and stereo audio synthesis). Generation runs offline with fixed random seeds (`1224`), so every build is reproducible byte for byte, and writes only `holiday-carousel.rwl` beside `pack.py` (or to the path passed as its first argument).

```sh
cd holiday-carousel
python -m pip install numpy==2.5.5
python pack.py
```

For a quick look at any single frame (`0` to `479`) in a 24-bit UTF-8 terminal (at least 122 × 44):

```sh
python carousel.py 18
```

## Where to look

- **Cylindrical canopy projection** (`image` in `carousel.py`). Each pixel across the conical tent maps its horizontal fraction `x / w` through `arcsin` to a true 3D surface azimuth plus the rotation angle `spin`, so the candy-cane stripes curve and foreshorten naturally around the edges.
- **Depth-sorted 3D orbit** (`image` in `carousel.py`). The four horses travel along an elliptical path (`orbit_rx`, `orbit_ry`) and are drawn in two passes—back horses first, then the rotating mirrored center column, then front horses—while scaling with depth and flipping direction on each half of the turn.
- **Parametric prancing horse** (`_draw_horse` in `carousel.py`). Each horse is built from an elliptical torso, arched neck and head segments, a festive saddle blanket, and legs animated by a sinusoidal stride locked to its vertical bob.
- **Fairground calliope and musette accordion** (`_calliope` and `_accordion_pah` in `score.py`). The calliope combines flute harmonics with a short filtered-noise air chiff at onset; the oom-pah-pah accordion slightly detunes twin reeds (`1.0028×`) for classic carousel shimmer.
- **Seamless circular-buffer reverb** (`render` in `score.py`). All notes wrap modulo the exact 20-second loop (`960,000` stereo sample pairs), and two cross-panned `np.roll` reflection taps carry ringing glockenspiel and triangle tails smoothly across the seam.

## Details

122 × 44 cells, 24 frames per second, 480 frames (`20.0 s`), 48 kHz 16-bit stereo audio, and 16 `Follow` line-range markers. Original code, artwork, and music use the repository's [MIT license](../LICENSE).

Made with: Neon 4 (Google), using Google Antigravity
