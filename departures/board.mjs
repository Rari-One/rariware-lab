// Departures: the picture.
//
// A split-flap departure board hanging in an empty station hall. Each letter
// sits on its own flap module. When the board changes, every module turns its
// flaps forward one at a time until it reaches the new letter, so a change from
// S to B runs through T, U, V ... Z, the digits, the blank and A on the way.

import { FPS, FRAMES, ROWS, EVENT_TIMES, boardAt, REMARK_COLORS } from "./timetable.mjs";

export const W = 128, H = 36;              // 1152 x 648 pixels: 16:9
export const BACKGROUND = [26, 27, 30];    // the board's face

const CREAM = [238, 229, 204];
const AMBER = [243, 179, 74];
const SEAM = [7, 7, 8];
const HALL = [11, 12, 15];
const STEEL = [44, 47, 53];

// Each module carries a fixed ring of flaps and can only turn forward.
// Digit modules have a short ring, so times and platforms settle quickly.
const LETTERS = " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-'&";
const DIGITS = " 0123456789";
const COLON = ":";

// Two frames per flap: one frame with the flap falling, one with it down.
// That is 15 flaps a second, about the speed of a real board.
export const STEP = 2 / FPS;

// A small seeded random number generator (mulberry32), so the board's small
// irregularities are the same on every run.
export function random(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ------------------------------------------------------------- layout ----
// A field is a block of modules. Letters sit on every other column, with the
// seams between modules drawn in the columns in between.
const FIELDS = [
  { name: "time", left: 28, count: 5, ring: (i) => (i === 2 ? COLON : DIGITS) },
  { name: "destination", left: 41, count: 14, ring: () => LETTERS },
  { name: "platform", left: 72, count: 2, ring: () => DIGITS },
  { name: "remark", left: 79, count: 10, ring: () => LETTERS },
];
const CLOCK = { name: "clock", left: 89, count: 5, ring: (i) => (i === 2 ? COLON : DIGITS) };
const TITLE = { name: "title", left: 28, count: 10 };
const HEADER_ROW = 4;
const FIRST_ROW = 8;                       // departures on rows 8, 10, ... 24
const BOARD = { top: 2, bottom: 26, left: 24, right: 103 };

const rowY = (row) => FIRST_ROW + 2 * row;
const letterX = (field, i) => field.left + 1 + 2 * i;

// Every flap module on the board, with its place and its ring of flaps.
export const MODULES = [];
for (let row = 0; row < ROWS; row++) {
  for (const field of FIELDS) {
    for (let i = 0; i < field.count; i++) {
      MODULES.push({ field: field.name, row, i, x: letterX(field, i), y: rowY(row), ring: field.ring(i) });
    }
  }
}
for (let i = 0; i < CLOCK.count; i++) {
  MODULES.push({ field: "clock", row: -1, i, x: letterX(CLOCK, i), y: HEADER_ROW, ring: CLOCK.ring(i) });
}

// The letter a module should show, given what the board says.
function wanted(module, board) {
  if (module.field === "clock") return board.clock[module.i];
  const r = board.rows[module.row];
  const text = {
    time: r.time,
    destination: r.destination.padEnd(14),
    platform: r.platform.padStart(2),
    remark: r.remark.padEnd(10),
  }[module.field];
  return text[module.i];
}

// ------------------------------------------------------------ flapping ----
function colorFor(m, board) {
  if (m.field !== "remark") return CREAM;
  const remark = board.rows[m.row].remark;
  for (const [word, color] of Object.entries(REMARK_COLORS)) if (remark.startsWith(word)) return color;
  return CREAM;
}

// Turn the timetable into riffles: for each module, when it starts turning,
// which flap it starts from and how many flaps it turns.
//
// The loop has to join up with itself, so at the start the board already
// shows what it says at the end of the loop, and the first change (back to
// the start of the evening) turns from there.
export function riffles() {
  const rnd = random(1907);
  const last = boardAt(EVENT_TIMES.at(-1));
  const showing = MODULES.map((m) => wanted(m, last));
  const initial = MODULES.map((m, k) => ({ ch: showing[k], color: colorFor(m, last) }));
  const perModule = MODULES.map(() => []);
  const jitter = MODULES.map(() => rnd());
  for (const when of EVENT_TIMES) {
    const board = boardAt(when);
    MODULES.forEach((m, k) => {
      const target = wanted(m, board);
      if (target === showing[k]) return;
      const from = m.ring.indexOf(showing[k]);
      const to = m.ring.indexOf(target);
      if (from < 0 || to < 0) throw new Error(`"${target}" is not on module ${m.field} ${m.i}`);
      // A cascade: each row starts a little after the row above, each letter
      // a little after the one to its left, plus a touch of randomness, so a
      // change ripples across the board instead of snapping.
      const delay = 0.045 * Math.max(m.row, 0) + 0.006 * m.x + 0.06 * jitter[k];
      perModule[k].push({
        start: when + delay,
        from,
        steps: (to - from + m.ring.length) % m.ring.length,
        color: colorFor(m, board),
      });
      showing[k] = target;
    });
  }
  return { initial, perModule };
}

export const PLAN = riffles();

// What one module shows at time t: a letter, or a flap mid-fall.
export function moduleAt(k, t) {
  const m = MODULES[k];
  let { ch, color } = PLAN.initial[k];
  for (const r of PLAN.perModule[k]) {
    if (r.start > t) break;
    const progress = (t - r.start) / STEP;
    if (progress < r.steps) {
      const flap = Math.floor(progress);
      // First half of each step: the flap is falling. Second half: it has
      // landed and shows the next letter on the ring.
      if (progress - flap < 0.5) return { falling: true };
      return { ch: m.ring[(r.from + flap + 1) % m.ring.length], color: CREAM };
    }
    ch = m.ring[(r.from + r.steps) % m.ring.length];
    color = r.color;
  }
  return { ch, color };
}

// --------------------------------------------------------------- still ----
function boxChar(up, down, left, right) {
  // Pick the box-drawing character whose arms match the seams around it.
  const key = `${+up}${+down}${+left}${+right}`;
  return {
    "0101": "┌", "0110": "┐", "1001": "└", "1010": "┘", "1101": "├", "1110": "┤",
    "0111": "┬", "1011": "┴", "1111": "┼", "0011": "─", "1100": "│",
  }[key] ?? " ";
}

function seams(cells, field, rows) {
  const letters = new Set(Array.from({ length: field.count }, (_, i) => letterX(field, i)));
  const tileRows = new Set(rows);
  const right = field.left + 2 * field.count;
  for (let y = Math.min(...rows) - 1; y <= Math.max(...rows) + 1; y++) {
    for (let x = field.left; x <= right; x++) {
      if (tileRows.has(y) && letters.has(x)) continue;          // a flap goes here
      let ch;
      if (tileRows.has(y)) ch = "│";                           // between two flaps
      else if (letters.has(x)) ch = "─";                       // above or below a flap
      // Where seams meet, pick the junction that joins the lines around it.
      else ch = boxChar(tileRows.has(y - 1), tileRows.has(y + 1), x > field.left, x < right);
      cells[y * W + x] = [ch, SEAM];
    }
  }
}

function text(cells, x, y, string, color) {
  [...string].forEach((ch, i) => (cells[y * W + x + i] = [ch, color]));
}

function still() {
  const cells = Array.from({ length: W * H }, () => ["█", HALL]);
  for (let y = BOARD.top; y <= BOARD.bottom; y++) {
    for (let x = BOARD.left; x <= BOARD.right; x++) {
      const edge = y === BOARD.top || y === BOARD.bottom || x === BOARD.left || x === BOARD.right;
      cells[y * W + x] = edge ? ["█", y === BOARD.top ? [62, 66, 74] : STEEL] : [" ", BACKGROUND];
    }
  }
  for (const [x, y] of [[BOARD.left, BOARD.top], [BOARD.right, BOARD.top], [BOARD.left, BOARD.bottom], [BOARD.right, BOARD.bottom]]) {
    cells[y * W + x] = ["•", [120, 126, 136]];                // rivets
  }
  for (const x of [34, 93]) for (const y of [0, 1]) cells[y * W + x] = ["║", [58, 62, 69]];

  seams(cells, TITLE, [HEADER_ROW]);
  [..."DEPARTURES"].forEach((ch, i) => (cells[HEADER_ROW * W + letterX(TITLE, i)] = [ch, AMBER]));
  seams(cells, CLOCK, [HEADER_ROW]);
  const rows = Array.from({ length: ROWS }, (_, r) => rowY(r));
  for (const field of FIELDS) seams(cells, field, rows);
  const dim = [140, 134, 118];
  text(cells, 29, 6, "TIME", dim);
  text(cells, 42, 6, "DESTINATION", dim);
  text(cells, 73, 6, "PLAT", dim);
  text(cells, 80, 6, "REMARKS", dim);

  for (let y = BOARD.bottom + 1; y < H; y++) {                  // a polished floor
    for (let x = 0; x < W; x++) cells[y * W + x] = ["█", [15, 16, 19]];
  }
  return cells;
}

const STILL = still();

// ------------------------------------------------------------- moving ----
const shade = (c, f) => c.map((v) => Math.round(v * f));

export function image(frame) {
  const t = frame / FPS;
  const cells = STILL.slice();
  MODULES.forEach((m, k) => {
    const s = moduleAt(k, t);
    // A falling flap shows as the top half of a module, dimmed: the back of
    // the flap catching the light on its way down.
    if (s.falling) cells[m.y * W + m.x] = ["▀", shade(CREAM, 0.38)];
    else cells[m.y * W + m.x] = [s.ch, s.color];
  });

  // The floor reflects the board: each lit flap leaves a faint smear below,
  // mirrored about the board's bottom edge and fading with distance.
  for (let d = 1; BOARD.bottom + d < H; d++) {
    const source = BOARD.bottom - 1 - d;
    for (let x = BOARD.left + 1; x < BOARD.right; x++) {
      const [ch, color] = cells[source * W + x];
      if (ch === " " || ch === "█" || "│─┼┬┴├┤┌┐└┘".includes(ch)) continue;
      const fade = 0.2 - 0.025 * d;
      if (fade > 0) cells[(BOARD.bottom + d) * W + x] = ["░", shade(color, fade)];
    }
  }

  const out = Buffer.alloc(W * H * 5);
  cells.forEach(([ch, [r, g, b]], i) => {
    out.writeUInt16LE(ch.charCodeAt(0), i * 5);
    out[i * 5 + 2] = r;
    out[i * 5 + 3] = g;
    out[i * 5 + 4] = b;
  });
  return out;
}

export { FRAMES };
