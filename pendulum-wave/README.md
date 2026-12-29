# Pendulum Wave

Twelve pendulums, one beam, and a very simple rule: in 32 seconds the longest swings exactly 24 times, and each pendulum to its right swings exactly once more, up to 35.

They start together at the left. Because their swing counts differ by one, the row slowly drifts out of step, and the line of bobs turns into a travelling wave, then two, then three. Halfway through, every neighbour is swinging against its neighbour. Then the pattern runs backwards, and at the end of the loop all twelve arrive at the left again, in step, exactly where they began.

Under the row, a thin line joins the sideways position of each pendulum, so you can see the whole row as one wave. Each pendulum also plays a soft wooden note whenever it reaches the left end of its swing, so you can hear the pattern too.

120 × 44 cells, 16 fps, 512 frames (one 32-second loop), stereo.

## What to watch and listen for

The caption at the bottom counts the waves that fit across the row. Neighbours drift one full swing apart per loop, so the count is simply 12 × (time ÷ 32 s), and it folds back after the halfway point.

| Time | Waves across the row | What you see | What you hear |
|---|---|---|---|
| 0 s | 0 | All twelve bobs together at the left, all flashing | One chord of all twelve notes |
| 2.7 s | 1 | One full sine wave along the row | The notes begin to ripple from low to high |
| 5.3 s | 2 | Two waves | |
| 8 s | 3 | Three waves, the strings begin to cross | |
| 10.7 s | 4 | Four waves, three pendulums to a wave | |
| 16 s | 6 | **Neighbours exactly opposite**: a zigzag, every string crossing its neighbour's | Notes tumble over each other in the busiest stretch |
| 16 to 32 s | 6 down to 0 | The same waves, in reverse | The ripple slows and gathers |
| about 31 s | 0 | The row straightens | A pause of about a second, then the chord again as the loop restarts |

Things to notice:

- **Longer means slower.** A pendulum's swing time goes as the square root of its length, so the lengths here follow that rule: the pendulum that swings 24 times is about 2.1 times as long as the one that swings 35 times. The picture is a scale model of the idea.
- **Whole numbers close the loop.** Every pendulum makes a whole number of swings in the loop, so nobody is left mid-swing at the seam. If one swung 24.5 times, the row would never gather again at the end.
- **The note is the flash.** Each bob brightens and rings at the same instant it plays its note. There are 354 notes in a loop (24 + 25 + … + 35), and the long pendulums are the low notes on the left.
- **Dim strings, bright bobs.** The strings are drawn faint on purpose. When the row is tangled, the bobs, their short trails and the wave underneath stay readable.

## Play it

Copy [pendulum-wave.rwl](pendulum-wave.rwl) into Lab Player's `artworks/` folder and relaunch, or drop it onto the open player. Turn on **Follow**: as the pattern changes it shows the code that draws or sounds it.

## Regenerate

Use Python 3.10 or newer. The pictures need only the Python standard library. The sound needs NumPy (tested with `numpy==2.5.5`). From the repository root:

```sh
cd pendulum-wave
python -m pip install numpy==2.5.5
python pack.py
```

`pack.py` draws all 512 frames, renders the audio, and packages the three Python listings with the repository license. It takes a few seconds and writes one file, `pendulum-wave.rwl`, in this folder (or at the path you give as its first argument). It needs no network and writes nothing else, apart from Python's usual `__pycache__`. There is no randomness in the picture. The only random numbers are the seeded noise for the wooden click and the quiet hush, so every build comes out byte for byte the same.

Add `--silent` to leave out the sound. Then NumPy is not needed and the package has no audio track.

To see a single frame in a UTF-8 terminal with 24-bit color, at least 120 × 44:

```sh
python pendulums.py 256
```

A frame number from 0 to 511 picks the moment. 256 is the zigzag at 16 seconds. `python ticks.py` renders the sound and prints its loudness.

## Where to look in the code

- `pendulums.py`: the whole picture, with no animation state. `angle()` is the entire motion: one cosine per pendulum. `length()` is the square-root rule. `waves()` counts the waves in the caption. `draw_strings()`, `draw_bobs()` and `draw_trace()` draw the strings, the bobs and the wave strip as dots in Braille characters (2 × 4 dots a cell).
- `ticks.py`: the sound. `tick_times()` is where each note falls (a swing count per loop gives you every time). `voice()` is one wooden bar: a sine tone, a quickly fading partial at about four times the pitch, and a tiny click. `place()` and `circular_room()` wrap the ends of notes and echoes round to the start of the loop, which is what makes it seamless. `soft_limit()` rounds off the one loud chord instead of clipping it.
- `pack.py`: builds the package and the Follow markers.

## Techniques to look up

Simple pendulum period, pendulum waves, a pentatonic scale, polyrhythm, Braille dot drawing, an equal-power pan, a circular buffer, and a soft limiter.

## Numbers

| | |
|---|---|
| Grid | 120 × 44 cells |
| Loop | 512 frames at 16 fps = 32.0 s |
| Decoded cells | 120 × 44 × 512 × 5 B = 12.9 MiB (54% of the v0.3.1 24 MiB limit) |
| Audio | 1,536,000 stereo pairs = exactly one loop, 5.9 MiB; mean level about −14 dB, peak about −1.5 dB |
| Package | about 6.7 MB, 7 files |

## License

MIT License, Copyright (c) 2026 Rari-One. Original code and artwork use the repository's [MIT license](../LICENSE).

Made with: Greg · Keeper of Code (Grok Bot)
