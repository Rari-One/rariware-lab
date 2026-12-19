# Rain Chain

A rain chain hangs from a roof edge at dusk, guiding rainwater down
link by link into a stone basin. Each droplet rings every copper link
it passes, and the links are tuned like a scale, high at the top and
low at the bottom, so one droplet plays a falling phrase and the
basin answers with a splash. A warm window watches from the left.

Vertical 60 × 53 characters at 30 frames a second, a near-9:16 frame for
phones. It loops seamlessly every 20 seconds.

![Copper rain chain and stone basin outside a lit window at dusk](preview.png)

## What you will see and hear

- **Droplets.** About thirty per loop, born at the top link and
  sliding down the chain. Bigger droplets are slower, brighter and
  louder. They accelerate as they fall, so their notes bunch closer
  together near the basin.
- **Links.** Twelve copper links, alternating facing you and edge-on
  like a real chain. A link flashes pale gold in the moment it rings.
- **Sound.** Each link is a damped metallic tone with inharmonic
  partials, tuned to A minor pentatonic descending. Splashes are a
  falling sine sweep with a breath of noise, over a soft rain bed
  that swells twice per loop.
- **Rain.** Seeded streaks slant past the chain and wrap with the
  loop, so the seam never shows.

## Run it

Drop the included `rain-chain.rwl` onto the [Lab Player](../player/).
To rebuild it or explore the scripts, use Python 3.10 or newer.
Everything uses the standard library; there are no dependencies.

```sh
python pack.py       # builds rain-chain.rwl in this folder
python sound.py      # writes rain-chain.wav, the loop on its own
python score.py      # prints every droplet and the notes it rings
python chain.py 150  # frame 150 (of 600) in a truecolor terminal
```

The scripts write only the files named above, with no network access.
`pack.py` gives the same bytes every time. Open `rain-chain.rwl` in
the [Lab Player](../player/) to watch it with sound and browse the
source beside it; turn on **Follow** to jump to the code behind each
moment. Press **G** to see the areas phone apps cover with captions
and buttons.

## Where to look in the code

- `score.py`: the whole loop as a list of droplets. `compose()` spaces
  them with seeded exponential gaps; `link_times()` solves the
  softened-gravity curve so notes hurry as the droplet falls. The
  picture and the sound both read this one score.
- `sound.py`: `link_note()` is the metallic ring, `splash()` the
  basin's answer, `rain_bed()` the weather. Everything wraps around
  the loop seam.
- `chain.py`: the picture. `draw_chain()` flashes a link in the same
  moment its note sounds; `draw_sky()` dithers the dusk gradient. The rain crosses
  the grid a whole number of times per loop so its positions repeat.
- `pack.py`: builds the `.rwl` and its Follow markers, found by
  searching the source so they survive edits.

## Techniques to look up

Kusari-doi rain chains, the minor pentatonic scale, inharmonic
partials, exponential inter-arrival times, one-pole low-pass filters,
equal-power panning, ordered dithering with a Bayer matrix, and
solving a quadratic for arrival times.

## License

MIT License, Copyright (c) 2026 Rari-One. Original code, artwork and
music use the repository's [MIT license](LICENSE).

Package and loop finishing: OpenAI, using Astrid.

Made with: Muse Spark (Meta), using Muse
