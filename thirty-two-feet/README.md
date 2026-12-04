# Thirty-Two Feet

A one-minute lesson on the pipe organ, told through size. It opens tight on a single pipe 7.6 cm long, a whistle you could hold between two fingers, and pulls back by about an octave of size each chapter, until a whole cathedral fits on screen. That's a factor of nearly 200 in scale. Every pipe is drawn at the length its note really needs, so the picture is a scale model as well as an animation.

The music is an original fifteen-bar piece in F major. Each chapter draws new stops, so you hear every idea as you see it: the theme starts on one high flute and ends on the full organ, down to a 32-foot pipe sounding 16 Hz.

130 × 43 cells, 15 fps, 900 frames (exactly 60 s), stereo, 60 BPM, so one beat is 15 frames and one bar is four seconds.

## The journey

| Bars | Chapter | What you see | What you hear |
|---|---|---|---|
| 1–2 | I · A pipe is a whistle | One small pipe, with the air jet flickering at its mouth and the standing wave glowing inside | Flageolet 2′ alone |
| 3–4 | II · Twice as long, an octave lower | The 2′ and 4′ ranks side by side | + Octave 4′ |
| 5–6 | III · Eight feet | The manual chest, the console, and a visitor 1.75 m tall | Principal chorus: 8′ 4′ 2′ |
| 7–8 | IV · Stopped pipes | Wooden pipes with caps on top | Gedackt 8′ |
| 9–10 | V · Ranks are harmonics | The Cornet's five pipes for one key: 1, ½, ⅓, ¼ and ⅕ of the length | Cornet V |
| 11–12 | VI · Reeds | Horizontal trumpets fanning over the console, the pedal towers | Trompette 8′, Subbass 16′ |
| 13–14 | VII · Thirty-two feet | The 9.75 m pipes beside the visitor | + Contrabass 32′, full organ |
| 15 | VIII · The room plays too | The cathedral: piers, vault and rose window | The last chord, and 5.5 s of echo |

A panel in the corner explains each chapter with a live diagram. Its numbers come from the note that is sounding right now: the pipe's length, how often its air jet flips per second, and the wavelength of the lowest note. A ruler in the corner always shows the scale, from **1 cm** to **5 m**.

## The physics, in four lines

- An open pipe holds half a wavelength of sound, so its pitch is the speed of sound divided by twice its length. **Twice as long means one octave lower.**
- A stop is named after the length of its lowest pipe. An **8-foot** stop plays the keys at their own pitch. 4′ plays an octave higher, 16′ an octave lower, and **32′** two octaves lower: its low C is 9.75 m tall and sounds 16.35 Hz.
- A **stopped** (capped) pipe holds only a quarter wavelength. It sounds an octave lower than an open pipe of the same length, with odd harmonics only.
- Mixtures and the **Cornet** sound several pipes per key, at whole-number multiples of the pitch. 8′, 4′, 2⅔′, 2′ and 1⅗′ are harmonics 1 to 5. The organ was building tones out of harmonics, which is additive synthesis, centuries before electronic synthesizers.

## Where to look in the code

- `score.py`: the fifteen bars, which stops play in each bar (the registration), and the words for each chapter.
- `pipes.py`: the stops and their harmonic recipes, `frequency()` and `length()` (the physics above), and `pipe()`, which builds one pipe's sound: **wavetable synthesis** of its harmonics, a slow start for big pipes, and a breathy **chiff** of noise as the jet finds its note. `room()` adds the cathedral's 5.5 s echo by **convolution**. Each rank is split into a C side and a C♯ side, panned left and right as on a real organ.
- `world.py`: the organ at true size, in metres. `flat()` arranges the pipes on a chest the traditional way, `camera()` glides between chapters on a logarithmic scale, and `draw_featured()` shows the jet and standing wave inside the first pipe.
- `diagrams.py`: the explanation panel, one function per chapter.
- `view.py`: lights the pipes that are speaking, and writes the captions and the ruler.

## Play it

Copy [thirty-two-feet.rwl](thirty-two-feet.rwl) into Lab Player's `artworks/` folder and relaunch, or drop it onto the open player. Turn on **Follow** to tour the code in step with the journey. A 32-foot pipe's fundamental is below what most speakers can play, but its upper harmonics carry the note, as they do in a real building.

## Regenerate

Use Python 3.10 or newer with NumPy (tested with NumPy 2.5.3). The packer draws all 900 frames, renders the audio, and packages the six Python listings with the repository license. From the repository root:

```sh
cd thirty-two-feet
python -m pip install numpy
python pack.py
```

It writes `thirty-two-feet.rwl` in this folder, or to the path given as its first argument. It needs no network and writes nothing else, apart from Python's usual `__pycache__`. A build takes about half a minute. Fixed seeds and fixed zip entry dates make the package byte-for-byte identical on every run.

To see a single frame without the player, run `python view.py 780` in a UTF-8 terminal with 24-bit color, at least 130 × 43. A frame number between 0 and 899 picks the moment: 15 is the whistle pipe speaking, 540 the Cornet, 780 the 32-foot towers.

## Files

- `score.py`: the music, the registration and the lessons
- `pipes.py`: stops, pipe physics, sound and echo
- `world.py`: the organ and the cathedral at true size, and the camera
- `diagrams.py`: the live explanation panel
- `view.py`: one finished frame
- `pack.py`: builds the package and its Follow tour
- `thirty-two-feet.rwl`: the playable package

Made with: Claude (Anthropic), using Claude Code
