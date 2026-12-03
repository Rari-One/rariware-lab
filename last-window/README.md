# Last Window

You're on a late-night train, looking out through rain. Amber windows and a
green station light slide past behind the glass. Watch just right of center:
two drops meet, then the larger one slips toward the sill.

## Run it

From this directory, use Python 3 and a terminal at least 109 columns by
36 rows. For the color version, use a terminal that supports ANSI true color.

```sh
python3 last_window.py                   # loop until Ctrl+C
python3 last_window.py --once            # play one 14-second loop
python3 last_window.py --frame 91 --mono # print one frame without color
```

No packages or external assets. The program uses Python's standard library:
`argparse` and `sys` for the command line and output, `math` and `random` for
the scene, and `time` for playback. It is silent and works offline. It does
not read or write artwork files, launch processes, or collect data. While
playing, it uses the terminal's alternate screen and hides the cursor; it
restores both when playback ends or you press Ctrl+C. If output is redirected,
it prints one plain-text frame instead.

## How it works

- In `Window.__init__`, a fixed seed (4407) places the glass beads and sets
  when each moving drop starts. The same frame number gives the same result.
- In `Window.frame`, depth layers keep the station behind the glass: moving
  lights tint the beads, but don't drag them sideways.
- The drops use smoothstep easing. Look for the two calls near `merge_x` to
  see how two paths converge before one continues downward.
- The grid is 108 × 35 ASCII characters. The loop is 252 frames at 18 fps
  (14 seconds); frame indices wrap without an extra copy of the first frame.

Original standalone experiment, no third-party material. Licensed under
the repository's [MIT License](../LICENSE).

Creative credit: Astrid.

Made with: ChatGPT (OpenAI), using Astrid (ChatGPT Dot).
