# The Cartographer's Sky

On a lamplit desk beneath a night window, a quill charts the sky. Twenty stars are plotted one by one, each answered by its twin outside and by a soft celesta note. The quill then inks them into three invented constellations: the Kite, the Sailboat and the Crown. Each one adds an instrument. The finished chart glows, lifts off the desk and settles exactly over the real stars, which blaze together for six seconds. Then the chart drifts home and its ink fades, ready to begin again.

**Loop length:** 60 seconds (1,800 frames at 30 fps), seamless.

| Time | What you see | What you hear |
| --- | --- | --- |
| 0:00–0:03 | Empty chart, flickering oil lamp, drifting stars | Warm pad, two quiet notes |
| 0:03–0:21 | The quill plots stars as ✧ and ☆ | One celesta note per star |
| 0:21–0:39 | The Kite, the Sailboat and the Crown are inked | Harp, then cello, then strings and flute |
| 0:39–0:45 | The chart glows and rises into the window | Rising harp run and swell |
| 0:45–0:51 | Chart and sky line up; stars open as ★ ✦ ✴ ❖ | Bell chord and melody |
| 0:51–1:00 | The chart returns and the ink fades | The music settles back |

## Format

- Grid: 160 × 45 cells (1440 × 810 native, exact 16:9)
- 1,800 frames at 30 fps
- Audio: original synthesized score, 48 kHz stereo Ogg Vorbis
- Needs Lab Player v0.4.0 or newer. v0.3.1 cannot open it.

## Play

Choose The Cartographer's Sky in the [v0.4.0 showcase](../player/README.md#open-the-player), or drop `the-cartographers-sky.rwl` onto the player. Leave Follow on to see the code behind each moment.

## Rebuild

Requires Python 3.10+ with NumPy (tested with Python 3.13.5 and numpy 2.5.5) and FFmpeg with libvorbis (tested with 7.1.6). NumPy does the drawing and synthesis. Everything runs offline.

```sh
cd the-cartographers-sky
python sound.py cartographer.wav
ffmpeg -i cartographer.wav -map_metadata -1 -c:a libvorbis -q:a 6 \
  -fflags +bitexact -flags:a +bitexact cartographer.ogg
python pack.py --audio cartographer.ogg
rm cartographer.wav cartographer.ogg
```

`pack.py` replaces `the-cartographers-sky.rwl` only after the new archive is built and checked against the 24 MiB limit. In the same environment the result is identical byte for byte. Run `python score.py` to print the timeline, or `python cartographer.py 1440` to print one frame as text.

## Where to look

- `score.py`: the shared timeline. `CONSTELLATIONS` holds the shapes, `build()` turns them into timed events, and `chart_origin()` moves the chart with smootherstep easing.
- `cartographer.py`: `stroke_cells()` draws lines with half blocks, `sparkle()` adds rays around star glyphs, and `sky_copies()` closes the loop of the drifting sky.
- `sound.py`: additive synthesis for each instrument, `Bus.add()` wraps notes around the loop, and `circular_reverb()` wraps the reverb tail with an FFT.

A Lab piece has one background colour, and it shows around every glyph. So the chart is drawn as a night-dark star plate inside a parchment scroll, sharing the sky's indigo.

Made with: Winnie
