# Doppler

You stand beside a road, seen from above. Four things go past, each faster than the last, and every wave of sound they make is drawn as a ring spreading at the speed of sound.

| Seconds | What passes | What you see | What you hear |
|---|---|---|---|
| 0–10 | A horn, standing still | Even rings | A steady 440 Hz |
| 10–26 | A car at 30 m/s (108 km/h) | Rings crowd ahead of it and spread out behind | The horn drops about 3 semitones as it passes: "neeee-owww" |
| 26–42 | A train at 55 m/s | The same, more so | A three-note horn (long, long, short, long) and wheel clicks, all bending together |
| 42–60 | A jet at Mach 1.4 | It outruns its own rings, which pile into a cone | Nothing at all, until the cone's edge reaches you as a **sonic boom**. Then the engine, twice: once leaving, once arriving backwards |

Under the map, a graph traces the pitch reaching you in semitones above or below the pitch the source really makes: a falling S for the car and train, and nothing at all for the jet until the boom. The top line gives the actual spacing of the crests ahead of and behind the source.

120 × 44 cells, 15 fps, 900 frames (60 s), stereo.

## Nothing here bends a pitch

Each source makes its sound exactly as it would standing still. The Doppler shift comes from the physics alone.

What you hear at any moment left the source a little earlier, the **retarded time** τ, when the source was somewhere else. For something moving in a straight line at speed *v*, passing at distance *d*:

```
distance the sound travelled = time it took × speed of sound
sqrt((x0 + v·τ)² + d²)       = c · (t − τ)
```

Squaring both sides gives a **quadratic equation** in τ. `retarded()` in `physics.py` solves it for every one of the 2.88 million audio samples. `sound.py` then reads the source's own sound at time τ, divides it by the distance, and pans it by the direction it came from. Everything else follows:

- **Slower than sound**, the quadratic has one answer in the past. As the source approaches, τ runs faster than your clock, so you hear its sound sped up and higher. As it leaves, slowed down and lower. The car's horn measures 541 Hz coming and 455 Hz going.
- **Faster than sound**, the quadratic has no answer at first: the sound hasn't reached you, so there is silence. Then two answers appear at once. The instant they appear is the edge of the **Mach cone**: the boom. `boom_time()` finds it by setting the quadratic's discriminant to zero: the jet is d·√(M² − 1) past the point where it was closest. After that you hear two sounds, the jet going away, and the sound it made on its approach arriving in reverse order.

The rings on the map use the same equation. Each ring left the source at some τ and has grown at 343 m/s since, so a sound reaches you exactly when its ring does.

## Where to look in the code

- `physics.py`: the four passes, `retarded()` (the quadratic), `heard()` (distance, direction and pitch ratio) and `boom_time()`.
- `sound.py`: `emitted()` makes each source's own sound: a horn note, a car horn and tyres, a train horn and rail clicks, a jet's roar. `render()` reads them through the retarded time. `boom()` is an **N-wave**, the sudden rise, steady fall and sudden return of a real sonic boom.
- `view.py`: `draw_rings()` draws every wave crest where it has spread to by now, and `pitch_curve()` traces what you hear.

## Play it

Copy [doppler.rwl](doppler.rwl) into Lab Player's `artworks/` folder and relaunch, or drop it onto the open player. Headphones help: each vehicle moves from your left ear to your right. Turn on **Follow** to see the equation at work as each pass begins.

## Regenerate

Use Python 3.10 or newer with NumPy (tested with NumPy 2.5.3). From the repository root:

```sh
cd doppler
python -m pip install numpy
python pack.py
```

It writes `doppler.rwl` in this folder, or to the path given as its first argument. It needs no network and writes nothing else, apart from Python's usual `__pycache__`. A build takes about ten seconds and is byte-for-byte identical every time.

To see a single moment without the player, run `python view.py 795` in a UTF-8 terminal with 24-bit color, at least 120 × 44. A frame number between 0 and 899 picks the moment: 270 is the car passing, 795 just after the boom.

## Files

- `physics.py`: the passes and the retarded-time equation
- `sound.py`: the sources, the boom, and how you hear them
- `view.py`: the map, the rings, the pitch graph and the words
- `pack.py`: builds the package and its Follow tour
- `doppler.rwl`: the playable package

Made with: Claude (Anthropic), using Claude Code
