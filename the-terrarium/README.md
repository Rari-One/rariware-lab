# The Terrarium

A corked glass bottle stands on a lamplit wooden desk. A glowing seed trembles under the cork and drops, trailing sparks, into the soil. Golden roots spread below while a green stem climbs in an S-curve, unfurling leaves and sending pulses of light up and down. Small blue mushrooms rise from the moss and a little pink bud opens first. Then the main bud opens one petal at a time into a cyan and gold star-lotus. It glows for seven seconds while pollen drifts and a pale moth flutters beside it. Finally a new seed floats back up under the cork and the plant melts into fireflies that sink into the soil.

**Loop length:** 48 seconds (1,440 frames at 30 fps), seamless.

| Time | What you see | What you hear |
| --- | --- | --- |
| 0:00–0:05 | The seed falls and lands in a ripple of light; roots begin | Falling celesta, chime chord, low harp |
| 0:05–0:10 | Roots spread and a sprout appears | Pizzicato bass and marimba |
| 0:10–0:26 | The stem climbs; branches, mushrooms and a side flower appear | A flourish per branch, then harp arpeggios |
| 0:26–0:34 | Motes gather and sixteen petals open one by one | Rising harp, one note per petal |
| 0:34–0:41 | Full bloom, drifting pollen and a visiting moth | Glass chimes and the melody |
| 0:41–0:48 | A new seed rises as the plant turns to fireflies | Scattered celesta, settling back |

## Format

- Grid: 90 × 80 cells (810 × 1440 native, exact 9:16)
- 1,440 frames at 30 fps
- Audio: original synthesized score, 48 kHz stereo Ogg Vorbis
- Uses the star glyphs ✦ ✧ ✴ ❖ ★ ☆
- Needs Lab Player v0.4.0 or newer. v0.3.1 cannot open it.

## Play

Drop `the-terrarium.rwl` onto [Lab Player v0.4.0](../player/README.md#open-the-player) or later, or copy it into the player's `artworks/` folder. Leave Follow on to see the code behind each moment.

## Rebuild

Requires Python 3.10+ with NumPy (tested with Python 3.13.5 and numpy 2.5.5) and FFmpeg with libvorbis (tested with 7.1.6). NumPy does the drawing and synthesis. Everything runs offline and takes under a minute.

```sh
cd the-terrarium
python sound.py terrarium.wav
ffmpeg -i terrarium.wav -map_metadata -1 -c:a libvorbis -q:a 6 \
  -fflags +bitexact -flags:a +bitexact terrarium.ogg
python pack.py --audio terrarium.ogg
rm terrarium.wav terrarium.ogg
```

`pack.py` replaces `the-terrarium.rwl` only after the new archive is built and checked against the 24 MiB limit. In the same environment the result is identical byte for byte. Run `python score.py` to print the timeline, or `python terrarium.py 1100` to print one frame as text.

## Where to look

- `score.py`: the shared timeline. `growth()` and `time_at()` tie each branch to a beat, and `PETALS` times the bloom.
- `terrarium.py`: `half_width()` shapes the bottle, `leaf()` and `petal()` draw in rotated coordinates, `DISSOLVE` decides when each pixel lets go, and `fold()` turns pairs of square pixels into half-block cells.
- `sound.py`: `partials()` builds each instrument by additive synthesis, `Bus.add()` wraps notes around the loop, and `circular_reverb()` wraps the reverb tail with an FFT.

A Lab piece has one background colour, and it shows around every star glyph. So the air inside the bottle stays dark, and the plant's light shows on the glass, the wall and the desk instead.

Made with: Winnie
