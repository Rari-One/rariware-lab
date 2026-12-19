// Departures: the timetable, and what the board should say at any moment.
//
// This file is the score. The picture (board.mjs) asks it what each flap
// should show, and the sound (sound.mjs) hears every flap the picture turns.

export const FPS = 30;
export const FRAMES = 900;                 // 30 seconds, the longest loop allowed
export const LOOP = FRAMES / FPS;
export const SHIFT_EVERY = 10;             // seconds between departures

// The night's trains, in order. None of these places exist.
// Each row is [departure time, destination, platform, remark].
export const TRAINS = [
  ["21:40", "LANTERN QUAY", "4", "ON TIME"],
  ["21:46", "GLASSMOOR", "11", "ON TIME"],
  ["21:55", "HOLLOW END", "2", "ON TIME"],
  ["22:00", "OLD MERIDIAN", "7", "ON TIME"],
  ["22:12", "BRAMBLE CROSS", "1", "ON TIME"],
  ["22:20", "STILLWATER", "9", "ON TIME"],
  ["22:27", "NORTHLIGHT", "3", "ON TIME"],
  ["22:37", "FERNSIDE", "12", "ON TIME"],
  ["22:43", "QUIET HARBOUR", "6", "DELAYED 10"],
  ["22:54", "ORCHARD ROW", "8", "ON TIME"],
  ["23:02", "WESTERLY", "5", "ON TIME"],
  ["23:09", "LAST LIGHT", "10", "ON TIME"],
];
export const ROWS = 9;                     // how many trains the board shows

// Things that change while the board is still, as [time, train, remark].
// Each one makes a single row's remark field riffle.
const NEWS = [
  [14.5, 3, "DELAYED 5"],
  [24.5, 7, "CANCELLED"],
];
const FINAL_CALL = 6.5;                    // seconds after a shift

// Every moment the board is told to change. The flaps start turning then,
// each one a little later than its neighbour (see board.mjs).
export const EVENT_TIMES = [];
for (let shift = 0; shift < LOOP; shift += SHIFT_EVERY) {
  EVENT_TIMES.push(shift, shift + FINAL_CALL);
}
for (const [time] of NEWS) EVENT_TIMES.push(time);
EVENT_TIMES.sort((a, b) => a - b);

function minutes(hhmm) {
  const [h, m] = hhmm.split(":").map(Number);
  return h * 60 + m;
}

function hhmm(total) {
  const h = Math.floor(total / 60) % 24;
  return `${String(h).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

// What the whole board says at time t.
// Every SHIFT_EVERY seconds the top train leaves and the rest move up a row.
// After the third departure the board goes back to the start of the evening:
// nobody is left in the station, and it rehearses the same three trains again.
export function boardAt(t) {
  const shift = Math.floor(t / SHIFT_EVERY);
  const since = t - shift * SHIFT_EVERY;
  const rows = [];
  for (let row = 0; row < ROWS; row++) {
    const train = (shift + row) % TRAINS.length;
    let [time, destination, platform, remark] = TRAINS[train];
    for (const [when, which, news] of NEWS) {
      if (which === train && t >= when) remark = news;
    }
    if (row === 0) remark = since < FINAL_CALL ? "BOARDING" : "FINAL CALL";
    rows.push({ time, destination, platform, remark });
  }
  // The station clock runs a few minutes behind the next departure.
  const next = minutes(rows[0].time);
  const clock = hhmm(since < FINAL_CALL ? next - 3 : next - 1);
  return { clock, rows };
}

export const REMARK_COLORS = {
  "BOARDING": [243, 179, 74],
  "FINAL CALL": [246, 146, 58],
  "CANCELLED": [226, 85, 78],
  "DELAYED": [233, 144, 94],
};
