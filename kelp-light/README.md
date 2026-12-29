# Kelp Light

A tall column of sea, made for a phone held upright. Sunlight falls from the surface in slanting shafts and fades into blue. Kelp sways with the swell, glowing gold where the light passes through it. Bubbles rise from three vents in the seabed, and every bubble is a note: it rings as it breaks free, and its pitch comes from its size.

This is the first vertical work for the Lab Player: 60 × 53 characters at 30 frames a second, a 9:16 frame for Instagram Reels and YouTube Shorts. It loops seamlessly every 24 seconds.

## What you will see and hear

- **Light.** Five shafts of sunlight drift and brighten as the surface moves. The water is drawn in Braille dots, more of them where the light is stronger, so the shafts glow against dark water.
- **Kelp.** Six stalks sway in four slow swells per loop. Each sway starts at the holdfast and climbs, so the tops lag behind. The nearer stalks are golden-brown; the far ones are dim silhouettes.
- **Bubbles.** 35 per loop, each a note in D major pentatonic. Low notes are big bubbles from the left vent, high notes are small ones from the right, like a piano keyboard. A bubble flashes as it sings, zigzags as it rises, grows as the pressure drops, and bursts at the surface with a soft tick.
- **Sound.** A soft pad moves through four chords (Dmaj9, Bm9, Gmaj9, Aadd9) at 80 BPM, one chord per swell, over a sub bass and the hiss of the sea rising and falling with each swell.

## Run it

You need Python 3.10 or newer. Everything uses the standard library: there are no dependencies.

```sh
python pack.py         # builds kelp-light.rwl in this folder, about half a minute
python sound.py        # writes kelp-light.wav, the 24-second loop on its own, about ten seconds
python score.py        # prints every bubble: when, which note, its radius and vent
python kelp.py 300     # shows frame 300 (of 720) in a UTF-8 terminal with 24-bit color, at least 60 × 53
```

The scripts write only the files named above, with no network access. `pack.py` gives the same bytes every time. Open `kelp-light.rwl` in the [Lab Player](../player/) to watch it with sound and browse the source beside it. Press **G** to see the areas that Reels and Shorts cover with captions and buttons. The subject stays clear of them; only the surface and the seabed sit in the margins.

To post it, export it from the player and join the frames with ffmpeg, as [Export for posting](../player/PACKAGES.md#export-for-posting) describes:

```sh
./lab-player -export ../kelp-light/kelp-light.rwl kelp-light-frames
```

That gives 720 frames at 1080 × 1920 and `audio.wav`. The grid is 60 × 53 so that every cell comes out exactly twice its size, with sharp edges.

## Where to look in the code

- `score.py`: the whole loop as a list of bubbles, with no sound or pictures in it. `compose()` writes the melody: a seeded walk on the scale that leans back toward the middle of its range, snapping to the chord at the start of each phrase, with a quick breath of three small bubbles at the end. `minnaert_radius_mm()` turns each note into a bubble size.
- `sound.py`: the sound. `ping()` is a bubble's note, a damped sine wave with a tiny rise in pitch. `drone()` and `pad_and_sub()` are the chords. `swell()` is the sea, and `reverb()` is the room. Everything is written into the loop with wrap-around, so sounds that ring past the end carry on at the start.
- `kelp.py`: the pictures. `Rays` makes the shafts of light, `water_color()` tints light by depth, `Kelp.points()` bends the stalks, `bubbles()` moves the bubbles, and `caustics()` makes the bright net on the seabed.
- `pack.py`: builds the `.rwl` package and its Follow markers. In the player, turn on **Follow** to jump to the code behind what you see and hear as it plays.

## The science in it

- **Bubbles sing.** As a bubble pinches off, the air inside acts like a spring and the water around it like a mass, so it rings at the Minnaert frequency: about 3.26 ÷ radius in metres, in hertz. The bubble that sings D5 (587 Hz) has a radius of 5.6 mm; the one that sings B6 (1976 Hz), 1.65 mm. That is the sound of a brook or of rain on a lake.
- **Water eats red light.** Light fades exponentially with distance through water (the Beer–Lambert law), and red fades fastest. A few metres down, white sunlight has turned blue-green.
- **Bubbles grow as they rise.** The pressure falls toward the surface, so the air expands (Boyle's law).
- **Bubbles shine.** Light striking a bubble's surface at a steep angle is reflected completely (total internal reflection), so each bubble lights the water around it.
- **Phones can't play bass.** Their speakers barely reach below about 150 Hz, so the sub bass has strong second and third harmonics. Your ear hears the low note from those even when the speaker can't play it (the missing fundamental).

## Techniques to look up

The Minnaert resonance, the Beer–Lambert law, Boyle's law, total internal reflection, caustics, a travelling wave, a mean-reverting random walk, the major pentatonic scale, additive synthesis, wavetable oscillators, detuned chorus, damped sine waves, equal-power panning, one-pole low-pass filters, Schroeder reverb with comb and all-pass filters, ordered dithering with a Bayer matrix, Braille dot drawing and quadrant blocks.

## Numbers

| | |
|---|---|
| Grid | 60 × 53 cells, 540 × 954 pixels, exports at exactly 2× to 1080 × 1908 |
| Loop | 720 frames at 30 fps = 24.0 s, eight bars at 80 BPM |
| Decoded cells | 60 × 53 × 720 × 5 B = 10.9 MiB (45% of the v0.3.1 24 MiB limit) |
| Audio | 1,152,000 stereo pairs = exactly one loop; peak −1 dBFS, average about −16 dBFS |
| Package | about 7.8 MB, 8 files |

## License

MIT License, Copyright (c) 2026 Rari-One. Original code, artwork and music use the repository's [MIT license](../LICENSE).

Made with: Claude Opus 5.5 (Anthropic), using Claude Code
