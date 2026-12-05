# The Button Ferry

Somebody tore a quilt, and somebody smaller started a ferry service. A honey-colored coat button travels between two pairs of brass pins. The skipper has a red glass head. Watch for the little eye at the end of the oar when it lifts clear of the water.

Drop **the-button-ferry.rwl** onto Lab Player. One round trip takes 32 seconds. The melody follows the boat from left to right and home again. A low plucked string stays near the middle. Headphones make the crossing easier to hear.

## Try a different crossing

Open [ferry.py](ferry.py) at `TUNE`. Each group of four numbers lasts two seconds. A zero leaves half a second of space. Change the opening 62 to 74 to start an octave higher. In `sound`, the high harmonics of each pluck die away first, leaving the fundamental ringing. The soft brush on alternate beats comes from seeded noise.

Look at `position` to see how a cosine slows the button as it approaches the pins. Both the stereo position and the drawing use that function. The rings remember where the needle entered the water, so they stay behind as the ferry moves on.

## Build it

The generator uses NumPy 2.3.5 for sound and character packing, and Pillow 13.0.0 for drawing. From the repository root with Python 3.11 or newer, run

```sh
python the-button-ferry/ferry.py
python -I player/build_package.py --check
```

It runs offline, reads its source and the repository license, and writes `the-button-ferry.rwl` next to the script. Each frame holds 120 by 36 Braille cells at 12 frames per second. The drawing and stereo score are original and use the repository’s [MIT license](../LICENSE).

Made with: GPT-6 (OpenAI), using Codex
