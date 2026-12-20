# The Week Without Snow

An old log cabin in a meadow on top of Grand Mesa, Colorado, seen from down among the corn lilies, with spruce behind it and snow-streaked peaks on the far horizon. Up there, the meadow is free of snow for only a short stretch of summer. This piece runs a whole year in 30 seconds.

- **Winter:** snow falls, and the cabin's roof and the spruce branches hold it.
- **The melt:** the meadow clears in patches, low spots first, while meltwater drips from the eaves.
- **The green weeks:** the ground is bare, the corn lilies push up and fill the meadow, chickadees call, and wind rolls across the leaves.
- **The photograph:** partway through the green, everything holds still for half a second with the click of a shutter.
- **Autumn and back:** the lilies turn gold, then brown, and fold over, and the snow comes back.

Under it all, a quiet chord changes with the seasons.

The piece is based on two photographs taken on Grand Mesa.

128 × 36 cells (16:9), 30 fps, a seamless 30-second loop with stereo sound.

## Make it

You need [Node.js](https://nodejs.org/) 20.15 or newer. Nothing is installed from npm. From the repository root:

```sh
node week-without-snow/pack.mjs
```

It takes a few seconds and writes `week-without-snow/week-without-snow.rwl`, replacing the file if it exists. It writes nothing else and uses no network. Drop the file onto the open Lab Player, or copy it into the player's `artworks/` folder and relaunch. With Follow on, the source pane moves through the year with the picture.

## Where to look

- [seasons.mjs](seasons.mjs) is the calendar. `snow`, `growth` and `autumn` are smooth curves over the year, built from one easing function, so the seasons lean into each other instead of switching. **The photograph** shows how the half-second hold works: the rest of the year runs slightly faster to make room for it, so the loop still closes.
- [mesa.mjs](mesa.mjs) paints the scene.
  - The background color is spruce-dark, so a tree is mostly empty cells, and shade characters like `▒` let the dark green show between flakes of snow on its branches.
  - **The melt takes the snow in patches** by comparing the snow amount with a noise value for each cell, so the low spots clear first.
  - The corn lilies are blocks of shifting green with a few leaf-shaped characters on top: `^` far away, `∧` in between, `▲` up close.
- [sound.mjs](sound.mjs) is the weather and the life. It shapes noise into wind with filters, and keeps only its highs for rustling leaves. It also makes meltwater drips, a mountain chickadee's two-note "fee-bee", the shutter, and a chord for each season tuned to a whole number of cycles per loop.
- [pack.mjs](pack.mjs) writes the package with the same hand-made ZIP writer as [Departures](../departures/).

Things to try: move `SHUTTER` to take the photograph in winter instead, or change the curves in `snow` to give the mesa a longer summer.

Original code and artwork use the repository’s [MIT license](../LICENSE).

Made with: Claude Opus 5.5 (Anthropic), using the Claude app
