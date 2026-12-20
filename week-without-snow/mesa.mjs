// The Week Without Snow: the picture.
//
// An old log cabin in a meadow on top of the mesa, seen from down among the
// corn lilies. Spruce behind it, snow-streaked peaks on the far horizon.

import { FPS, SHUTTER, autumn, growth, sceneTime, sky, snow, snowfall, through, wind } from "./seasons.mjs";

export const W = 128, H = 36;              // 1152 x 648 pixels: 16:9
// The background is spruce-dark. Anything drawn with a shade character
// (░ ▒ ▓) or a leaf glyph lets it show through, so snow on branches and the
// shadows between leaves come for free.
export const BACKGROUND = [30, 46, 33];
const MEADOW = 21;                         // the meadow's far edge, by the cabin

// ------------------------------------------------------------- noise ----
// Value noise: random values on a grid, smoothly blended between. Seeded and
// repeatable, so the same hillside grows the same way every time.
function hash(x, y, seed = 0) {
  let h = (Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263) + Math.imul(seed, 2147483647)) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}
function noise(x, y, seed = 0) {
  const x0 = Math.floor(x), y0 = Math.floor(y);
  const fx = x - x0, fy = y - y0;
  const sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy);
  const a = hash(x0, y0, seed), b = hash(x0 + 1, y0, seed);
  const c = hash(x0, y0 + 1, seed), d = hash(x0 + 1, y0 + 1, seed);
  return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy;
}

const mix = (a, b, f) => a.map((v, i) => Math.round(v + (b[i] - v) * f));
const shade = (c, f) => c.map((v) => Math.max(0, Math.min(255, Math.round(v * f))));

// ------------------------------------------------------------ the land ----
// The far range: a ridge line from a few broad peaks plus noise, highest
// a little right of center, like the view across the lake.
const RIDGE = Array.from({ length: W }, (_, c) => {
  const peaks = 2.6 * Math.exp(-(((c - 70) / 16) ** 2)) + 1.6 * Math.exp(-(((c - 104) / 12) ** 2)) + 1.3 * Math.exp(-(((c - 14) / 10) ** 2));
  return 13.2 - peaks - 1.1 * noise(c * 0.15, 3, 5);
});

// The spruce line. Each tree is a narrow cone, ragged where its branches
// reach out in tiers. Heights vary, and two tall ones flank the cabin.
const TREES = [];
for (let x = -3, i = 0; x < W + 3; x += 2.3 + 1.6 * hash(i, 0, 9), i++) {
  if (x > 61 && x < 79 && hash(i, 1, 9) < 0.5) continue;      // a gap for the cabin
  TREES.push({ x, top: 7.5 + 6.5 * hash(i, 2, 9) ** 1.4, i });
}
TREES.push({ x: 59, top: 4.2, i: 900 }, { x: 81, top: 5, i: 901 });

function inTree(c, r) {
  for (const t of TREES) {
    const d = r - t.top;
    if (d < 0 || r > MEADOW) continue;
    const tier = 0.72 + 0.28 * Math.sin(d * 2.1 + t.i);       // branches in tiers
    const half = 0.3 + d * 0.36 * tier;
    const off = c - t.x;
    if (Math.abs(off) <= half) return { tree: t, edge: Math.abs(off) > half - 1.2, off };
  }
  return null;
}

// The cabin: a long roof facing us, a gable end to the right, log walls.
const ROOF = [[15, 64, 73], [16, 63, 74], [17, 62, 74]];
const GABLE = [[15, 75, 75], [16, 75, 76], [17, 75, 77]];
const WALL = { top: 18, bottom: 20, left: 63, right: 77, end: 75 };
const WINDOWS = [[19, 66], [19, 70], [16, 76]];

// ------------------------------------------------------------- a frame ----
export function image(frame) {
  const t = frame / FPS;
  const s = sceneTime(t);
  const cover = snow(s), grow = growth(s), turn = autumn(s), fall = snowfall(s);
  const [skyTop, skyLow] = sky(s);
  const cells = new Array(W * H);
  const put = (c, r, ch, color) => (cells[r * W + c] = [ch, color]);

  const snowColor = [233, 238, 244];
  const leafGreen = [176, 210, 104];
  const leafDeep = [116, 158, 64];
  const leaf = through([[0, leafGreen], [21, leafGreen], [24.5, [204, 172, 70]], [27, [124, 96, 58]], [30, [124, 96, 58]]], s);
  const leafDark = through([[0, leafDeep], [21, leafDeep], [24.5, [168, 132, 52]], [27, [92, 70, 44]], [30, [92, 70, 44]]], s);
  const bare = [104, 86, 60];                                   // wet earth and last year's straw

  for (let r = 0; r < H; r++) {
    for (let c = 0; c < W; c++) {
      // Sky: a vertical gradient, deeper overhead.
      put(c, r, "█", mix(skyTop, skyLow, Math.min(1, r / 13)));

      // The far range, hazy blue, with snow on its upper slopes. The
      // snowline climbs in summer and drops back down in winter.
      if (r >= RIDGE[c] && r <= 15) {
        const depth = r - RIDGE[c];
        const snowline = 1.1 + 2.2 * cover + 0.9 * noise(c * 0.4, r, 7);
        put(c, r, "█", depth < snowline ? [216, 224, 236] : [128, 143, 172]);
      }

      // Spruce. Most of a tree is just the dark background showing through.
      // Cells on the sunny right-hand edge catch the light. In winter, snow
      // sits on the branch tips at the edges (▓) and dusts the inside (░),
      // with the dark green showing through between the flakes.
      const hit = inTree(c, r);
      if (hit) {
        const n = hash(c, r, hit.tree.i);
        if (hit.edge && n < cover * 0.85) put(c, r, n < cover * 0.45 ? "▓" : "▒", snowColor);
        else if (!hit.edge && n < cover * 0.3) put(c, r, "░", snowColor);
        else if (hit.edge && hit.off > 0 && n < 0.7) put(c, r, "▓", [70, 104, 60]);
        else put(c, r, " ", BACKGROUND);
      }
    }
  }

  // The cabin.
  const roofSnow = cover > 0.35;
  for (const [r, a, b] of ROOF) for (let c = a; c <= b; c++) put(c, r, r === 15 ? "▄" : "█", roofSnow ? snowColor : shade([168, 156, 140], r === 17 ? 0.85 : 1));
  for (const [r, a, b] of GABLE) for (let c = a; c <= b; c++) put(c, r, r === 15 ? "▄" : "█", roofSnow && r === 15 ? snowColor : [150, 84, 56]);
  for (let r = WALL.top; r <= WALL.bottom; r++) {
    for (let c = WALL.left; c <= WALL.right; c++) {
      const log = (r % 2 ? [112, 78, 52] : [134, 98, 66]);
      put(c, r, "█", c >= WALL.end ? shade(log, 0.8) : log);
    }
  }
  for (const [r, c] of WINDOWS) put(c, r, "▪", [214, 222, 226]);
  // Icicles hang from the eaves while the roof melts.
  const melting = cover > 0.2 && cover < 0.9 && s < 20;
  if (melting) for (let c = 62; c <= 77; c += 3) put(c, 18, "│", [222, 232, 240]);

  // The meadow, rising toward the cabin. Rows near the bottom are close to
  // us, so they get the big leaves; rows near the cabin get small ones.
  const gust = wind(s);
  for (let r = MEADOW; r < H; r++) {
    const z = (r - MEADOW) / (H - 1 - MEADOW);                  // 0 far, 1 near
    for (let c = 0; c < W; c++) {
      const n = noise(c * 0.22, r * 0.5, 3) * 0.7 + hash(c, r, 4) * 0.3;
      // The melt takes the snow in patches: a cell stays white while the
      // snow amount is above its own noise value, so the low spots go first.
      if (cover > n) {
        const drift = 0.94 + 0.06 * noise(c * 0.3, r * 0.8, 8);
        put(c, r, "█", shade(snowColor, drift - 0.05 * (1 - z)));
        continue;
      }
      // Old stalks from last year poke up all year round.
      const stalk = hash(c, r, 6);
      if (stalk < 0.025 + 0.02 * z) {
        put(c, r, stalk < 0.012 ? "╱" : stalk < 0.02 ? "│" : "╲", [204, 190, 160]);
        continue;
      }
      // Corn lilies: as they grow, more of the ground turns to leaf. Leaves
      // are painted as solid blocks in shifting greens, with a few leaf-shaped
      // characters on top for texture: ^ far away, ∧ in between, ▲ up close.
      const here = hash(c, r, 2);
      const ground = mix(bare, [150, 132, 92], noise(c * 0.5, r, 12));
      if (here < grow * (0.75 + 0.25 * z)) {
        // Wind: a slow wave rolls across the meadow, tipping the leaves to
        // show their paler undersides as it passes.
        const wave = Math.sin(c * 0.16 + r * 0.45 - s * 2 * Math.PI * 0.45) * gust;
        const tone = mix(leafDark, leaf, noise(c * 0.35, r * 0.7, 13));
        const lift = wave > 0.2 ? 1.16 : 1;
        if (hash(c, r, 14) < 0.14) {
          const glyph = z < 0.25 ? "^" : z < 0.6 ? "∧" : "▲";
          put(c, r, wave > 0.2 && z >= 0.6 ? "Λ" : glyph, shade(leaf, 1.2 * lift));
        } else put(c, r, "█", shade(tone, lift));
      } else {
        // Bare ground between the leaves, which greens up with the season.
        const green = Math.min(1, grow * 1.6) * (1 - Math.min(1, turn));
        put(c, r, "█", mix(ground, [104, 140, 60], green * (0.5 + 0.5 * n)));
      }
    }
  }

  // Falling snow. Each flake falls at a speed that lands it back where it
  // started after exactly one loop, so the snowfall joins up at the seam.
  // Against the dark trees a flake is a character; against the pale sky a
  // character would show the dark background around it, so there the flake
  // just lightens the cell instead.
  if (fall > 0.02) {
    for (let k = 0; k < 260; k++) {
      if (hash(k, 0, 11) > fall) continue;
      const speed = H * (1 + Math.floor(hash(k, 1, 11) * 3)) / 30;
      const r = Math.floor((hash(k, 2, 11) * H + speed * s) % H);
      const c = Math.floor((hash(k, 3, 11) * W + 1.5 * Math.sin((s * 2 * Math.PI * 4) / 30 + k)) % W + W) % W;
      const [ch, color] = cells[r * W + c];
      if (ch === " " || ch === "▓" && color[0] < 120) put(c, r, hash(k, 4, 11) < 0.3 ? "*" : "·", [246, 248, 252]);
      else if (ch === "█") put(c, r, "█", mix(color, [250, 252, 255], 0.45));
    }
  }

  // The shutter: the frame that opens the held moment flashes, like light
  // hitting a sensor.
  const flash = t >= SHUTTER && t < SHUTTER + 2 / FPS ? (t < SHUTTER + 1 / FPS ? 0.5 : 0.22) : 0;

  const out = Buffer.alloc(W * H * 5);
  cells.forEach(([ch, color], i) => {
    const [r, g, b] = flash ? mix(color, [255, 255, 255], flash) : color;
    out.writeUInt16LE(ch.charCodeAt(0), i * 5);
    out[i * 5 + 2] = r;
    out[i * 5 + 3] = g;
    out[i * 5 + 4] = b;
  });
  return out;
}
