# Leadlight

A stained-glass window that moves, made for a phone held upright. The sky is one wheel of colored glass that turns once a minute, carrying the sun up from dawn and the moon up from dusk. A small boat with a red sail rocks on ten bands of glass water. At noon a whale passes underneath. At midnight it leaps over the boat, in front of the moon.

The music is a boat song for glass harmonica and harp, and the border plays it for you. The left edge lights up for the harp, the right edge for the tune. Higher notes light higher tiles.

Sixty seconds, 90 × 80 cells, 30 frames per second, with sound. It loops without a seam.

## Watch it

Leadlight needs **Lab Player v0.4.0 or later**. Choose Leadlight in the [v0.4.0 showcase](../player/README.md#open-the-player), or drop `leadlight.rwl` onto the open player. The earlier v0.3.1 release cannot open this piece. Leave **Follow** on to see the code behind each moment.

## The idea worth stealing

A Lab Player cell holds one character in one color, over one background color that the whole piece shares. Stained glass has the same rule: each pane is a single color, and the gaps are dark lead. So the background *is* the lead, and every character is a piece of glass.

`fit` in [glass.py](glass.py) makes the lines thin. The picture is painted at 360 × 640 samples, so each cell covers a small 4 × 8 tile. For each tile, `fit` tries every block character (`▇`, `▌`, `▙` and so on) and keeps the one whose shape and best color come closest. This is least-squares matching, and it draws lines much thinner than a cell.

Other things to look for:

- **The sky** (`paint_sky`): a polar grid. Turning the whole wheel once makes the loop seamless for free.
- **The whale** (`paint_whale`): its body follows the path its nose has already taken, so it arches over a leap without any animation of its own. Panes are cut in body coordinates and bend with it.
- **The waves** (`wave_top`): traveling sines with a whole number of cycles per loop.
- **The clock** ([score.py](score.py)): the splash lands on bar 20 because the picture and the music read the same numbers. For the leap, the harmony steps outside its key to B flat major, and D major catches it.

## Build it yourself

You need Python 3.10 or newer, [NumPy](https://numpy.org/) for the array math (tested with 2.5.3) and `ffmpeg` with `libvorbis` to compress the sound. Everything runs offline. From this folder:

```sh
python sound.py soundtrack.wav
ffmpeg -i soundtrack.wav -map_metadata -1 -c:a libvorbis -q:a 6 -fflags +bitexact -flags:a +bitexact soundtrack.ogg
python pack.py soundtrack.ogg
```

The last step draws 1,800 frames, which takes about five minutes, and writes `leadlight.rwl` here. It works on a temporary copy and replaces an earlier package only after the new one passes its checks. It reads the repository's `LICENSE` from the folder above. Delete the two soundtrack files afterward.

To draw one still, name a second and a file: `python glass.py 46.6 still.ppm`. To hear only the music, play `soundtrack.wav`.

Made with: Claude Opus 5.6 (Anthropic), using the Claude app
