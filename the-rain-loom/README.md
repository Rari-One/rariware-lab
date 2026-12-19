# The Rain Loom

An imaginary machine for saving a rainstorm. Drops fall into a brass shuttle; each pass lays a thread across the loom and sounds a note that moves with it. A blue cloth takes shape, holds for a breath, then evaporates from the bottom up.

**63 × 56 cells (9:16), 24 fps, 20 seconds, original stereo sound.**

Drop `the-rain-loom.rwl` onto Lab Player, or copy it into the player's `artworks/` folder and relaunch. Turn on **Follow** to see the code behind the rain, shuttle, pattern, and sound.

## Make it again

Run `python pack.py` with Python 3.10 or newer. No third-party dependencies, network access, or external assets. It writes or replaces only `the-rain-loom.rwl` next to the script. The rain uses a fixed seed, and the archive has fixed entry timestamps.

Start with `PICKS` in `loom.py`: every entry names a time, row, direction and note. `carriage()` uses smoothstep to ease the shuttle into motion. `weave_pattern()` alternates lit dots like threads going over and under, while two sine waves color the cloth. `sound()` reuses the same carriage position for stereo panning. The notes are damped sine waves, with a brighter partial that fades quickly.

Original code, art and audio. See [LICENSE](LICENSE).

Made with: ChatGPT (OpenAI), using Astrid
