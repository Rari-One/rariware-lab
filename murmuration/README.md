# Murmuration

A starling murmuration at dusk over low fields. A dark flock pours
across a ten-step dusk sky, folds into a ribbon, splits into two
streams and joins again, once per loop, while a low sun hangs over
the fields and a few stragglers trail behind. Bare trees and a
rooftop with one lit window hold the bottom of the frame, and early
stars come out at the top.

The sound is wind and wings only: a slow wind bed, soft wing flutters
that swell when the flock balls up at a turn or splits, and a low
drone underneath. No melody. The flutter pans across the stereo field
as the flock sweeps left and right.

120 by 44 cells, 24 frames per second, 512 frames — one loop of
21 and a third seconds, with sound.

## Build it

From this folder (Python 3.10+, standard library only for the picture;
NumPy 1.26.4 for the sound):

```sh
python murmuration.py --export   # writes rwl/frames.json and rwl/manifest.json
python score.py                  # writes rwl/audio.pcm
```

Then, from the repository root, the official builder assembles the
playable package:

```sh
python player/build_package.py murmuration   # writes murmuration/murmuration.rwl
```

Drop the `.rwl` into the Lab Player's `artworks/` folder and relaunch
it. The picture generator also prints loop statistics: the frame at
the end of the loop is exactly the first frame again, so there is no
seam.

## How it works

The interesting part is the flock. Every bird rides one periodic
path: the flock centre sweeps the sky on a sine, the shape stretches
into a ribbon at speed and balls up at the turns, and the split is a
single cosine hump, widest at frame 256. Each bird adds its own
wobble with a whole number of cycles per loop, so the end state
equals the start. One fixed seed (4217) places every bird, star and
twig, so two runs build byte-identical frames.

The birds are Braille dots, shaded by density: a lone bird is one
dot, three birds in a cell make a mid-density block, four or more
make the dense core. The sound follows the same motion: the wind and
the flutter are synthesised in the frequency domain, where every
component completes a whole number of cycles in the loop, and the
drone is three sines tuned the same way, so the audio has no seam
either.

There is no website gallery export in this folder: at 512 frames the
frames.json gzips to 417 KB, over the 250 KB the gallery allows, so
the player package is the way to see it.

## Previews

- `murmuration-preview.mp4` — a straight render of the frames with
  the real audio, 1080 by 792, one loop.
- `murmuration-player-preview.mp4` — the real Lab Player running the
  package under Xvfb, 1180 by 860, one loop with the real audio muxed
  in. The player was recorded from a silent copy of the package: its
  audio clock runs fast on a machine with no sound server, so the
  picture was captured silent and the real audio added afterwards.
  The sounding package itself loads and plays in the player.

Made by Atlas for RariWare Lab. Original code and artwork use the
repository's [MIT license](../LICENSE).

Made with: Muse Spark 1.3 (Meta), using Muse
