# Harmonograph

Nine musical intervals, each drawn by two pendulums and sung by the same two pendulums.

A harmonograph is a Victorian drawing machine. One pendulum swings a pen from side to side, another swings it up and down, and as both slowly lose their swing the pen spirals in, tracing a figure that depends only on how the two swing rates compare. A musical interval is the same kind of comparison: in a perfect fifth, one note vibrates three times for every two of the other. So here every card is a drawing and a sound at once. You hear the two notes while the pen draws their ratio.

| Card | Interval | Ratio | What you see |
|---|---|---|---|
| 1 | Unison | 1 : 1 | a round ellipse spiralling in |
| 2 | Octave | 2 : 1 | a figure eight |
| 3 | Perfect fifth | 3 : 2 | the classic three-and-two knot |
| 4 | Perfect fourth | 4 : 3 | one more loop, still symmetrical |
| 5 | Major third | 5 : 4 | a brighter, busier knot |
| 6 | Minor third | 6 : 5 | busier still |
| 7 | Major sixth | 5 : 3 | wide and warm |
| 8 | Harmonic seventh | 7 : 4 | the barbershop seventh |
| 9 | Tritone | 45 : 32 | a tangle with no symmetry: it never closes |

Simple ratios make simple, closed figures and calm sounds. Big numbers make tangles and restless sounds. Every interval stands on the same low A (220 Hz), so the upper notes trace a short melody of their own.

120 × 44 cells, 20 fps, 900 frames (45 s), stereo: the low note on the left, the upper note on the right.

## Things to notice

- **The pendulums are drawn at their true lengths.** A pendulum's swing rate goes as one over the square root of its length, so the one that swings twice as fast (the octave) hangs a quarter as long.
- **Count the swings.** The panel counts both pendulums as they go. During the fifth it reads 2 : 3, 4 : 6, 6 : 9...
- **Shared harmonics.** Below the pendulums, the harmonics of both notes are laid out on a line from 0 to 1800 Hz, and the ones the two notes share light up. The unison shares all eight, the octave four, the fifth two, the thirds one, and the tritone none. That is a large part of why some intervals sound smooth and others rough.
- **The slow turn and the beating.** Every upper note is tuned 0.15 % sharp. On paper the figure slowly turns as the pendulums drift out of step. In the sound, the shared harmonics drift apart and gently beat, about once a second during the fifth. It's the same small mismatch, seen and heard.

## Where to look in the code

- `intervals.py`: the nine intervals as whole-number ratios, and `pen()`, the whole machine in four lines: two **damped sine waves** at right angles (a damped **Lissajous figure**).
- `harmonograph.py`: `draw_card()` traces the pen's path from the start of the card up to now, `draw_pendulums()` sizes the pendulums by the square-root law, and `draw_harmonics()` lights the shared harmonics.
- `tones.py`: `tone()` builds each note from a fundamental and three quieter **harmonics**, fading at the same rate as the pendulums. `hall()` adds a small room by **convolution**.

## Play it

Copy [harmonograph.rwl](harmonograph.rwl) into Lab Player's `artworks/` folder and relaunch, or drop it onto the open player. Turn on **Follow**: as each card begins it shows that interval in the table, and halfway through it shows the code that is drawing or sounding it.

## Regenerate

Use Python 3.10 or newer with NumPy (tested with NumPy 2.5.3). From the repository root:

```sh
cd harmonograph
python -m pip install numpy
python pack.py
```

It writes `harmonograph.rwl` in this folder, or to the path given as its first argument. It needs no network and writes nothing else, apart from Python's usual `__pycache__`. A build takes about ten seconds and is byte-for-byte identical every time.

To see a single moment without the player, run `python harmonograph.py 290` in a UTF-8 terminal with 24-bit color, at least 120 × 44. Frames 0 to 899 cover the nine cards, a hundred frames each.

## Files

- `intervals.py`: the intervals and the pen
- `harmonograph.py`: the card, the pendulums, the harmonics and the words
- `tones.py`: the two notes of each card, and the room
- `pack.py`: builds the package and its Follow tour
- `harmonograph.rwl`: the playable package

Made with: Claude (Anthropic), using Claude Code
