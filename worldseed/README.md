# Worldseed

A 60-second vertical cosmic life-cycle journey crafted for **Lab Player v0.4** (`90 × 80` HD vertical cells, `1,800` frames at `30 fps`, compressed Ogg Vorbis stereo audio, and v0.4 procedural celestial glyphs `✦ ✧ ✴ ❖ ★ ☆`).

From a single pulsing seed resting between rune-carved standing stones, a braided ancient world-tree grips the mossy earth, sends glowing sap pulses up its trunk on every heartbeat, unfurls swaying willow-light vines and perched lantern shrines, breaks through a golden-lit cloud sea and aurora curtains, and cradles a rotating 3D spiral galaxy in its chalice crown. At **34.50 s**, after a `0.45 s` breath of silence, its crown tips burst into luminous star-blossoms reaching into the spiral arms. Then, in **Act V (42.0–51.0 s)**, the music strips back to solo cello and weeping harp as the crown turns from emerald-gold to autumn amber, rose-ember, and silver-ash, shedding drifting stardust embers upward. At **51.00 s**, one final resonant rebirth pulse shatters the last ash wisps and births a new falling star-seed that plunges back into the quiet sanctuary to begin the cycle anew.

## Six Acts, One 60-Second Cycle

| Act | Time | What you see | What you hear |
| :--- | :--- | :--- | :--- |
| **I. The Awakening Seed** | `0:00–0:09` | Mossy sanctuary, rune monoliths, pulsing seed (`❖`), flared buttress roots | Felt sub-bass heartbeat, Dmaj9 → Bm9 → Gmaj9 strings, intimate horn call |
| **II. The Rising Spire** | `0:09–0:21` | Braided double-helix trunk, beat-synced sap pulses, willow-light vines, lantern shrines, spirit-moths | Driving 8th-note stereo harp/celesta ostinato, pitched frame drums, rising horn motif |
| **III. Piercing the Cloud Sea** | `0:21–0:30` | Volumetric silver-gold cloud sea, gossamer aurora curtains, celestial hero stars (`★ ☆ ✦ ✧`) | Octave-doubled horn + violin + glockenspiel lead, `"oh" → "ah"` vowel-formant choir |
| **IV. The Cosmic Bloom** | `0:30–0:42` | Curved chalice crown cradling a 3D 3-arm spiral galaxy & ringed planet; `0.45 s` breath pull at `34.05 s`; double shockwaves & crown-tip star-blossoms (`❖ ✦ ✴`) at `34.50 s` | Crescendo timpani roll (`32.25–34.02 s`) → breath hush → triumphant `D6` supernova bloom |
| **V. The Golden Withering** | `0:42–0:51` | Crown & canopies shift emerald → autumn amber → rose-ember → silver-ash; star-blossoms detach and drift upward into stardust; one last ember glows at the chalice heart | Percussion drops away to an intimate solo cello elegy, sparse harp teardrops, fading `"oo"` choir |
| **VI. Final Pulse & Rebirth** | `0:51–1:00` | Hushed inhale at `50.65 s` → expanding golden-cyan Rebirth Pulse at `51.00 s` births the new Worldseed; comet plunges back to the mossy sanctuary on frame `0` | Deep final heartbeat + crystalline bell-chord halo (`51.00 s`), stardust harp glissando, tender descending lullaby |

## How to Run

### Play in Lab Player v0.4
Drop `worldseed/worldseed.rwl` onto **Lab Player v0.4** (or copy it into `artworks/` beside the player executable). Build from [source](../player/README.md#build-and-share) until v0.4 is released; the v0.3.1 download cannot load this piece. Press **G** to verify the YouTube Shorts / Reels safe-zone framing (all focal subjects stay centered inside the top `12%`, bottom `20%`, and right `12%` UI margins), and leave **Follow** on to step through all 26 source-anchored code markers across the 6 acts.

### Regenerate the Package Offline
Requires Python 3.10+ with **NumPy** and **Pillow** (tested with `numpy==2.5.5` and `pillow==13.0.0`), plus `oggenc` from `vorbis-tools` (or the [deterministic FFmpeg command](../player/PACKAGES.md#optional-sound-and-source-ranges) with `libvorbis`) for Ogg Vorbis compression:

```sh
# 1. Synthesize the 60-second 48 kHz stereo soundtrack
python worldseed/sound.py --out worldseed-tmp.wav

# 2. Compress deterministically to 48 kHz stereo Ogg Vorbis (~0.9 MiB vs ~11 MiB raw PCM)
oggenc --serial 1 -q 6 -o worldseed-tmp.ogg worldseed-tmp.wav

# 3. Render all 1,800 HD vertical frames and assemble worldseed/worldseed.rwl
python worldseed/pack.py --audio worldseed-tmp.ogg

# 4. Validate the package against Lab Player v0.4 rules
python -I player/build_package.py --check
```

Remove the temporary `worldseed-tmp.wav` and `worldseed-tmp.ogg` files afterward. Ogg Vorbis (`--audio`) is required to pack the full-quality 60-second `90 × 80` artwork within Lab Player v0.4's `24 MiB` archive ceiling (`pack.py` validates the assembled archive size before atomically replacing an existing `.rwl` file).

### Preview Individual Scripts
- `python worldseed/score.py` — inspect the 20-bar progression, melody, cello elegy, ostinato, spark, and heartbeat counts (standard library only; writes no files).
- `python worldseed/worldseed.py 1080` — render a single 24-bit ANSI frame in a UTF-8 terminal (try `420` for Act II, `1080` for Act IV's Cosmic Bloom, `1410` for Act V's Golden Withering, or `1545` for Act VI's Final Rebirth Pulse).
- `python worldseed/sound.py --out preview.wav` — render the standalone 60-second stereo soundtrack.

### Export for YouTube Shorts / Reels (1080 × 1920 @ 30 fps)
Export into an empty folder with Lab Player v0.4 (at `90 × 80` cells = `810 × 1440` native, `1080 × 1920` fills the frame with zero letterboxing):

```sh
./lab-player -export worldseed/worldseed.rwl worldseed-frames
ffmpeg -y -framerate 30 -i worldseed-frames/frame-%04d.png -i worldseed-frames/audio.wav \
  -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -shortest -movflags +faststart worldseed-short.mp4
```

## Where to Look in the Code

- **`score.py` — Single-score 6-act architecture:** `CHORDS` (20 harmonically exact bars in D major), `MELODY`, `WITHER_CELLO`, `compose_ostinato()`, `heartbeats()`, and quintic `smootherstep` easing curves (`camera_altitude`, `bloom_progress`, `wither_progress`, `star_seed_pos`) that lock picture and sound together.
- **`worldseed.py` — Hybrid Pillow + NumPy optical pipeline:**
  - `trunk_spine()` & `_build_worldtree()`: cubic-Bezier S-curve boughs, braided double-helix trunk, scalloped 5-lobe canopies, lantern shrines, 6 chalice crown arches with blooming tips, and detaching withering embers.
  - `wither_tint()`: continuous autumn palette shift (`emerald/gold → amber → rose-ember → silver-ash`).
  - `draw_vector_and_bloom()`: 2× supersampled `360 × 640` Pillow rendering with two-scale `ImageFilter.GaussianBlur` optical bloom.
  - `quantize_to_cells()`: vectorized `4 × 4` Bayer ordered dithering into `90 × 80` Braille/block cells plus priority-stamped v0.4 procedural celestial symbols (`✦ ✧ ✴ ❖ ★ ☆`).
- **`sound.py` — Vectorized orchestral & solo synthesis:**
  - `synth_choir_voice()`: additive vocal synthesis shaped by Gaussian vowel-formant resonances (`"oo"`, `"oh"`, `"ah"`).
  - `synth_solo_cello()`: woody dual-resonance solo cello voice for Act V's elegy.
  - `add_bloom_and_rebirth_pulses()`: shapes both the `34.05 s → 34.50 s` Cosmic Bloom breath/drop and the `50.65 s → 51.00 s` Final Rebirth Pulse bell halo.
  - `hadamard_fdn()`: circular 4-line Hadamard Feedback Delay Network hall reverb with 2-second pre-roll for a click-free 60-second loop seam.
- **`pack.py` — Deterministic `.rwl` builder:** fixed ZIP entry dates, `compresslevel=9`, and source-searched `Follow` markers across all 6 acts.

## Numbers
- **Grid:** `90 × 80` cells (`810 × 1440` px native, exact 9:16; exports at `1080 × 1920` with zero letterboxing)
- **Timing:** `1,800` frames at `30 fps` = `60.0 s` (`20` bars at `80 BPM`)
- **Sound:** `48 kHz` stereo Ogg Vorbis (`audio.ogg`), `2,880,000` decoded stereo sample pairs (`-1.0 dBFS` peak, seamless circular reverb seam)
- **Dependencies:** `numpy==2.5.5`, `pillow==13.0.0`, plus `oggenc` (from `vorbis-tools`) or `ffmpeg` (`libvorbis`) for Ogg Vorbis encoding when rebuilding `worldseed.rwl` (runs completely offline)

Made with: Gemini (Google), using Antigravity
