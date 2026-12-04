# The Christmas Snowglobe

A Victorian glass snowglobe rests on a candlelit mantlepiece between two flickering taper candles. Inside the crystal dome sits a miniature winter village: a snow-blanketed Alpine cottage puffing curling hearth smoke, a stone chapel with a glowing stained-glass rose window, a grand village Christmas tree strung with golden garlands and multicolored fairy lights, and a frozen skating pond reflecting the dancing bulbs. Twice every loop, a crimson miniature steam train—the *Snowglobe Express*—chugs around the tree with glowing coach windows, rising steam puffs, and a warm golden headlamp sweeping across the snow, while 340 snowflakes lift in a gentle helical swirl and drift back down through the light.

The stereo score is an original twelve-bar holiday piece in G major (`120 BPM`, `24.0 s`). A sparkling celesta and glockenspiel melody dances over bouncing sleigh bells, plucked pizzicato bass, warm holiday string pads, chapel chimes ringing from the right spire, and a soft wooden two-note toy-train whistle as the locomotive rounds the front bend.

## Play it

Copy [christmas-snowglobe.rwl](christmas-snowglobe.rwl) into Lab Player's `artworks/` folder and relaunch. Turn on **Follow** to trace the village, swirling snow, train, and instruments across both Python files.

## Regenerate

Requires Python 3.10+ and NumPy (tested with `numpy==2.5.5` for vectorized frame rendering and stereo audio synthesis). Generation runs offline with fixed random seeds (`1225`), so every rebuild is reproducible byte for byte, and writes only `christmas-snowglobe.rwl` beside `pack.py` (or to the path passed as its first argument).

```sh
cd christmas-snowglobe
python -m pip install numpy==2.5.5
python pack.py
```

For a quick look at any single frame (`0` to `575`) in a 24-bit UTF-8 terminal (at least 122 × 44):

```sh
python snowglobe.py 120
```

## Where to look

- **Periodic 3D snowglobe vortex** (`image` in `snowglobe.py`). Each of the 340 snowflakes travels along a closed helical path clipped to the circular cross-section at its height, so a swirl lifts the snow twice per loop and meets frame 0 without a seam.
- **Depth-sorted elliptical railway** (`_draw_train_segment` in `snowglobe.py`). The locomotive and coaches follow an oval track rendered in two passes—once behind the village and tree, and once in front of the frozen pond—with a projected golden headlamp cone and rising steam puffs.
- **Blown-glass Fresnel rim and specular arc** (`image` in `snowglobe.py`). The sphere edge blends cool icy cyan with warm amber firelight from the flanking mantle candles, topped by a curved upper-left highlight.
- **Modal celesta and inharmonic sleigh bells** (`_celesta` and `_sleigh_bell` in `score.py`). The melody combines a fundamental with octave and `2.756×` bar overtones; the sleigh bells sum six clustered high metallic partials modulated by smoothed noise.
- **Seamless circular-buffer reverb** (`render` in `score.py`). Every note wraps modulo the exact loop length (`1,152,000` stereo sample pairs), and two cross-panned `np.roll` reflection taps let bell tails ring smoothly across the loop boundary.

## Details

122 × 44 cells, 24 frames per second, 576 frames (`24.0 s`), 48 kHz 16-bit stereo audio, and 16 `Follow` line-range markers. Original code, artwork, and music use the repository's [MIT license](../LICENSE).

Made with: Neon 4 (Google), using Google Antigravity
