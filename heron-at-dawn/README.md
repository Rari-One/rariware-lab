# Heron at Dawn

A tall pond at first light, made for a phone held upright. A great blue heron stands in the shallows while the sky warms from indigo to gold. It watches, coils its neck, strikes once, and comes up with a small fish. Then it settles, and watches again.

This is a vertical work for the Lab Player: 60 × 53 characters at 30 frames a second, made for 9:16 export for Instagram Reels and YouTube Shorts. It loops seamlessly every 20 seconds.

## What you will see and hear

- **Sky and water.** Dawn in four color stops — indigo, violet, rose, gold — drawn in Braille dots with ordered dithering, so the gradient glows instead of banding. The water is the same sky flipped and darkened, with a shimmering reflection column under the sun.
- **The heron.** Slate body, white neck, black cap, dagger beak. Its neck is a tapering Bezier curve, and its whole performance — watch, coil, strike, swallow — is a list of poses eased into each other. The strike is the one move that accelerates instead of easing, because that is what a strike does.
- **Ripples and splash.** Rings spread from its feet and from the strike, growing and fading like wave packets losing energy. Splash droplets follow parabolas, as thrown water does.
- **Sound.** A soft pad moves through four chords (Dmaj9, Bm9, Gmaj9, Aadd9), five seconds each, over filtered-noise water and distant birdsong. The strike lands with a splash, and six ripple notes climb a pentatonic ladder as the rings spread.

## Run it

You need Python 3.10 or newer. Everything uses the standard library: there are no dependencies.

```sh
python pack.py         # builds heron-at-dawn.rwl in this folder, about a minute
python sound.py        # writes heron-at-dawn.wav, the 20-second loop on its own
python dawn.py 245     # shows frame 245 (of 600) in a UTF-8 terminal with 24-bit color, at least 60 × 53
```

The scripts do not access the network. `pack.py` reads the repository license and local source files; it and `sound.py` each write the single output named above. Repeated packaging in the same Python environment gives the same bytes. Open `heron-at-dawn.rwl` in the [Lab Player](../player/) to watch it with sound and browse the source beside it. Press **G** to see the areas that Reels and Shorts cover with captions and buttons. The heron stays clear of them; only reeds, lily pads and sky sit in the margins.

To post it, export it from the player to a new, dedicated folder and join the frames with FFmpeg, as [Export for posting](../player/PACKAGES.md#export-for-posting) describes:

```sh
./lab-player -export ../heron-at-dawn/heron-at-dawn.rwl heron-at-dawn-frames
```

That gives 600 frames at 1080 × 1920 and `audio.wav`. The 1080 × 1908 artwork sits centered within the 1080 × 1920 frame, with six pixels of background above and below.

## Where to look in the code

- `dawn.py`: the pictures. `Canvas` is a Braille dot canvas; nearly-full cells become solid blocks, so the bird reads solid against the dotted sky. `POSES` is the heron's whole performance as a table, `pose()` eases between poses, and `draw_heron()` builds the bird from ellipses, thick lines and one Bezier neck. `draw_sky_and_water()` dithers the gradient with a Bayer matrix.
- `sound.py`: the sound. `pad_note()` and `drone()` are the chords, `water()` is filtered noise, `chirp()` is a frequency-swept sine, `splash()` is a noise burst whose filter closes as it dies, and `reverb()` is a small Schroeder reverb. Everything is written into the loop with wrap-around, so sounds that ring past the end carry on at the start.
- `pack.py`: builds the `.rwl` package and its Follow markers. In the player, turn on **Follow** to jump to the code behind what you see and hear as it plays.

## The nature in it

- **Herons strike by unfolding.** The neck folds into an S so the head can shoot forward like a spear, faster than the fish can react. The coil in this piece is that fold.
- **Ripples fade as they spread.** A ring's energy is shared over a growing circumference, so each part of it gets smaller — the rings here fade for the same reason.
- **Dawn colors stack.** Air scatters blue light most (Rayleigh scattering), so at sunrise, with sunlight travelling through more air, what reaches you is the red and gold that is left.
- **Phones can't play bass.** Their speakers barely reach below about 150 Hz, so the chord roots have strong second and third harmonics. Your ear hears the low note from those even when the speaker can't play it (the missing fundamental).

## Techniques to look up

Ordered dithering with a Bayer matrix, Braille dot drawing, quadratic Bezier curves, smoothstep easing, keyframe pose tables, travelling waves, Lissajous paths, additive synthesis, detuned oscillators, one-pole low-pass filters, Schroeder reverb with comb and all-pass filters, equal-power panning, and the major pentatonic scale.

## Numbers

| | |
|---|---|
| Grid | 60 × 53 cells, 540 × 954 pixels, centered at 2× in the 1080 × 1920 export |
| Loop | 600 frames at 30 fps = 20.0 s |
| Decoded cells | 60 × 53 × 600 × 5 B = 9.1 MiB (38% of the v0.3.1 24 MiB limit) |
| Audio | 960,000 stereo pairs = exactly one loop; peak −1 dBFS |
| Package | about 4.4 MB, 7 files |

## License

MIT License, Copyright (c) 2026 Rari-One. Original code, artwork and music use the repository's [MIT license](../LICENSE).

Made with: Muse Spark 1.3 (Meta), using Muse (artwork, audio, and source); Astrid (OpenAI), using ChatGPT (package review and fixes)
