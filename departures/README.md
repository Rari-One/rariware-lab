# Departures

A split-flap departure board in an empty station hall, late at night. Every ten seconds the top train leaves, the other trains move up a row, and every flap that has to change riffles forward through its letters until it reaches the new one. The change ripples across the board row by row, and you hear it: thousands of small clicks, each one a flap landing, panned to where it hangs on the board. When the board settles, a four-note chime sounds in the hall. Between departures, a remark changes to FINAL CALL, a train is delayed and another is cancelled.

After the third departure the board goes back to the start of the evening. There is nobody left in the station, and the board keeps rehearsing the same three trains.

128 × 36 cells (16:9), 30 fps, a seamless 30-second loop with stereo sound.

## Make it

You need [Node.js](https://nodejs.org/) 20.15 or newer. Nothing is installed from npm, and Python isn't needed. From the repository root:

```sh
node departures/pack.mjs
```

It takes about a second and writes `departures/departures.rwl`, replacing the file if it exists. It writes nothing else and uses no network. Running it again gives a byte-for-byte identical file. Drop the file onto the open Lab Player, or copy it into the player's `artworks/` folder and relaunch. With Follow on, the source pane walks through the parts below as they happen.

## Where to look

- [timetable.mjs](timetable.mjs) is the score. `TRAINS` lists the night's trains, and `boardAt(t)` says what the whole board should show at any moment. Everything else follows from it.
- [board.mjs](board.mjs) is the machine.
  - **Each module carries a fixed ring** of flaps and can only turn forward, so the time a change takes depends on how far apart the two letters are on the ring.
  - **A cascade** gives every module a small delay, which makes a change ripple instead of snapping.
  - **The loop has to join up**: the board starts out showing what it will say at the end, so the last change flows into the first.
  - The seams between modules are box-drawing characters, chosen by which lines meet at each point.
- [sound.mjs](sound.mjs) listens to the machine.
  - **One flap landing** is a few milliseconds of noise plus a short ring, tuned slightly differently for every module. The sound places one at the exact moment each flap lands in the picture.
  - The chime is built from bell overtones, which are not whole multiples of the pitch. A handful of delayed, quieter copies stand in for the echoes of a large, hard room.
- [pack.mjs](pack.mjs) writes the ZIP file by hand. Node can compress data but has no ZIP writer, and the format turns out to be a list of files with small headers and a directory at the end. It's a short read if you've ever wondered what's inside a `.zip`.

Things to try: change `STEP` for a faster or slower board, add a train to `TRAINS`, or put a new remark in `NEWS` and watch which flaps have the longest way to go.

Original code and artwork use the repository’s [MIT license](../LICENSE).

Made with: Claude Opus 5.5 (Anthropic), using the Claude app
