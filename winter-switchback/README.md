# Winter Switchback

A full-frame vertical alpine night scene looking up from a snow-dusted Colorado mountain town toward the jagged San Juan peaks. Six Victorian timber and brick buildings line Main Street with glowing iron streetlamps, waking window by window with curling chimney smoke as a narrow-gauge crimson-and-brass steam train departs the depot and weaves back and forth up three dark-timber switchback trestles carved into the mountainside — subtly scaling smaller with elevation as it climbs from the town rooftops across a deep snowy ravine and onto the high alpine pass. Reaching the high pass blooms an emerald, teal, violet, and warm-gold aurora behind the peaks before the train glides into the summit stone tunnel and the town settles gently back to quiet twilight, looping seamlessly with no fade-out.

Built for a tall 9:16 screen at the maximum vertical resolution Lab Player v1 allows: **68 × 60 cells** (exporting cleanly to 1080 × 1920), **20 fps**, **840 frames**, **42.0 seconds** exact seamless loop with 48 kHz stereo sound. Rendered with crisp solid blocks (`█`), half-blocks (`▀ ▄`), and clean sky stars/snowflakes (`* ·`), with **0.0% Braille dithering**.

## Make it

Requires [Node.js](https://nodejs.org/) 20.15 or newer, with zero npm dependencies:

```sh
node winter-switchback/pack.mjs
```

It builds `winter-switchback/winter-switchback.rwl` deterministically (byte-for-byte identical across runs) using a hand-made ZIP writer built on `node:zlib`.

## Five-Act Loop (0 s → 42 s → 0 s)

1. **Quiet Twilight Valley (0–6 s):** Starry Colorado night over the jagged San Juan peaks, gentle valley snowfall, and a softly glowing Silverton depot lantern.
2. **Town Wakes Window by Window (6–13 s):** Six foreground Victorian buildings light up sequentially with warm amber windows, snow spills, brightening streetlamps, and curling chimney smoke.
3. **The Switchback Climb (13–30 s):** The narrow-gauge steam locomotive and two separated glowing passenger coaches depart the depot and climb all three tunnel-connected timber switchback tiers, scaling smaller with elevation as they cross the lower trestle, the deep ravine trestle, and the high alpine pass ledge.
4. **High-Pass Aurora Bloom (28–36 s):** Silky emerald, teal, violet, and warm-gold aurora curtains ripple behind the jagged peaks, reflecting softly on the upper snow ridges as the train crosses the high pass.
5. **Seamless Return (36–42 s):** The aurora fades back to starry twilight, the train glides into the summit stone tunnel, and the town windows dim gently one by one back to exact frame-0 parity.

## Sound

An original 28-bar **3/4 celesta waltz in D major** (120 BPM, 42.0 s exact), synthesized sample-by-sample in `sound.mjs` with zero dependencies: celesta melody, warm 3/4 harp & pizzicato bass, window-wake glockenspiel chimes panned to each building, a gentle snowy narrow-gauge rail rhythm and miniature steam chugs panned along all three switchback tiers, mellow mountain steam-whistle accents, a shimmering high-pass aurora pad, and a true circular wrap-around reverb for a click-free loop seam.

Original code and artwork use the repository's [MIT license](../LICENSE).

Made with: Grok Bot (Winnie)

