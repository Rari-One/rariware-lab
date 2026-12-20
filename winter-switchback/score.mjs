// Winter Switchback: shared score, mountain railway geometry & musical timeline.
//
// 68 x 60 portrait grid (maximum vertical resolution under Lab Player's 60-row
// limit), 20 fps, 840 frames, 42.0 s exact seamless loop (28 bars of 3/4 waltz
// at 120 BPM) driving both the full-frame alpine scene and 48 kHz stereo audio.

export const FPS = 20;
export const LOOP = 42.0;
export const FRAMES = Math.round(LOOP * FPS);   // 840 frames
export const SAMPLE_RATE = 48000;
export const BPM = 120.0;
export const BEAT_SEC = 60.0 / BPM;             // 0.5 s per beat
export const BAR_SEC = BEAT_SEC * 3.0;          // 1.5 s per 3/4 bar
export const BARS = 28;                         // 28 * 1.5 s = 42.0 s exact
export const DEFAULT_SEED = 2026;

export const W = 68;
export const H = 60;

export function clamp(v, lo = 0, hi = 1) {
  return v < lo ? lo : v > hi ? hi : v;
}

export function smoothstep(e0, e1, x) {
  if (e1 <= e0) return x >= e1 ? 1 : 0;
  const t = clamp((x - e0) / (e1 - e0));
  return t * t * (3 - 2 * t);
}

export function bell(t, in0, in1, out0, out1) {
  return smoothstep(in0, in1, t) * (1 - smoothstep(out0, out1, t));
}

export function random(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ------------------------------------------------- Five-act choreography ----

// High-pass aurora bloom across Act 4 (27.5 s -> 37.8 s, peak 30.5..34.2 s).
export function auroraIntensity(t) {
  return bell(t, 27.4, 30.4, 34.4, 38.0);
}

// Gentle valley snowfall intensification during the climb & aurora, looping cleanly.
export function snowDriftBoost(t) {
  return 0.25 + 0.55 * bell(t, 12.0, 17.0, 34.5, 39.5);
}

// Summit arrival lantern / starlight shimmer when the train reaches the high pass.
export function passGlow(t) {
  return bell(t, 27.8, 29.4, 33.8, 36.2);
}

// ------------------------------------- Silverton Victorian town buildings ----
// Six distinct foreground buildings along Main Street (rows 45..55).
// Each wakes sequentially in Act 2 (6.0..11.5 s) and dims smoothly one by one
// across Act 5 (36.0..41.2 s) so frame 839 returns seamlessly to frame 0.
export const BUILDINGS = [
  {
    name: "depot",
    left: 2, width: 11, roofRow: 47, baseRow: 55, style: "depot",
    wall: [96, 62, 44], trim: [142, 98, 66], roof: [216, 228, 244],
    windows: [[4, 51], [8, 51]],
    wakeT: 6.0, sleepT: 36.0, chimney: null,
  },
  {
    name: "general_store",
    left: 15, width: 9, roofRow: 47, baseRow: 55, style: "falsefront",
    wall: [118, 56, 48], trim: [162, 118, 86], roof: [222, 232, 246],
    windows: [[17, 50], [21, 50], [17, 53], [21, 53]],
    wakeT: 7.1, sleepT: 36.75, chimney: null,
  },
  {
    name: "alpine_inn",
    left: 26, width: 11, roofRow: 44, baseRow: 55, style: "gable",
    wall: [112, 78, 54], trim: [168, 128, 88], roof: [228, 238, 250],
    windows: [[31, 47], [28, 50], [34, 50], [28, 53], [31, 53], [34, 53]],
    wakeT: 8.2, sleepT: 37.5, chimney: { c: 34, r: 44 },
  },
  {
    name: "assay_office",
    left: 39, width: 8, roofRow: 48, baseRow: 55, style: "falsefront",
    wall: [58, 84, 102], trim: [114, 146, 166], roof: [220, 232, 246],
    windows: [[41, 51], [44, 51], [41, 53], [44, 53]],
    wakeT: 9.3, sleepT: 38.25, chimney: null,
  },
  {
    name: "miners_hall",
    left: 49, width: 9, roofRow: 46, baseRow: 55, style: "gable",
    wall: [124, 88, 52], trim: [172, 134, 86], roof: [224, 234, 248],
    windows: [[51, 50], [55, 50], [51, 53], [55, 53]],
    wakeT: 10.4, sleepT: 39.0, chimney: { c: 56, r: 46 },
  },
  {
    name: "timber_cabin",
    left: 60, width: 7, roofRow: 48, baseRow: 55, style: "gable",
    wall: [88, 58, 40], trim: [134, 94, 64], roof: [218, 230, 244],
    windows: [[62, 52], [64, 52]],
    wakeT: 11.5, sleepT: 39.75, chimney: null,
  },
];

export function buildingWarmth(b, t) {
  const on = smoothstep(b.wakeT, b.wakeT + 1.15, t);
  const off = 1 - smoothstep(b.sleepT, b.sleepT + 1.45, t);
  const flicker = 0.94 + 0.06 * Math.sin(t * 7.3 + b.left * 0.8);
  return on * off * flicker;
}

// Victorian iron streetlamps along Main Street (row 56).
// The depot lantern (col 13) glows softly from frame 0 for quiet twilight warmth.
export const STREETLAMPS = [
  { c: 13, r: 54, alwaysOn: true,  wakeT: 0.0,  sleepT: 42.0 },
  { c: 25, r: 55, alwaysOn: false, wakeT: 7.4,  sleepT: 37.2 },
  { c: 38, r: 55, alwaysOn: false, wakeT: 8.8,  sleepT: 38.4 },
  { c: 58, r: 55, alwaysOn: false, wakeT: 10.6, sleepT: 39.4 },
];

export function lampWarmth(lamp, t) {
  const pulse = 0.93 + 0.07 * Math.sin(t * 6.0 + lamp.c * 0.5);
  if (lamp.alwaysOn) {
    const boost = 0.55 + 0.45 * bell(t, 5.5, 8.0, 36.5, 40.5);
    return boost * pulse;
  }
  const on = smoothstep(lamp.wakeT, lamp.wakeT + 1.2, t);
  const off = 1 - smoothstep(lamp.sleepT, lamp.sleepT + 1.5, t);
  return on * off * pulse;
}

// ------------------------------------ Three-tier alpine switchback tracks ----
// Each tier connects cleanly between stone rock-cut tunnel portals inside
// cols 4..62 so the train never clips the canvas edge and naturally scales
// smaller with elevation as it climbs the steep San Juan mountainside.
export const TIERS = [
  {
    id: 0,
    dir: 1,                  // heading RIGHT ->
    scale: 1.0,              // largest / closest foreground trestle
    x0: 4.0,  y0: 43.8,
    x1: 60.5, y1: 37.6,
    arch: -0.45,             // gentle graceful upward sag/camber
    trestleCols: [13, 57],   // dark timber trestle span
    pilingDrop: 4,
    startPortal: null,       // departs from Silverton Depot
    endPortal: { c: 61, r: 37, facing: -1 },
  },
  {
    id: 1,
    dir: -1,                 // heading LEFT <-
    scale: 0.78,             // medium / midground high ravine trestle
    x0: 59.5, y0: 33.4,
    x1: 8.5,  y1: 27.0,
    arch: -0.40,
    trestleCols: [18, 50],   // dramatic deep canyon timber trestle
    pilingDrop: 7,
    startPortal: { c: 60, r: 33, facing: -1 },
    endPortal:   { c: 8,  r: 27, facing: 1 },
  },
  {
    id: 2,
    dir: 1,                  // heading RIGHT ->
    scale: 0.58,             // smaller / distant high alpine pass ledge
    x0: 10.0, y0: 23.0,
    x1: 54.5, y1: 18.2,
    arch: -0.30,
    trestleCols: [22, 46],   // high stone-and-timber alpine viaduct
    pilingDrop: 4,
    startPortal: { c: 9,  r: 23, facing: 1 },
    endPortal:   { c: 55, r: 18, facing: -1 },
  },
];

export function tierPoint(tierIdx, s) {
  const tr = TIERS[tierIdx];
  const u = clamp(s, -0.35, 1.35);
  const x = tr.x0 + (tr.x1 - tr.x0) * u;
  const sag = tr.arch * Math.sin(clamp(u, 0, 1) * Math.PI);
  const y = tr.y0 + (tr.y1 - tr.y0) * u + sag;
  return { x, y, dir: tr.dir, scale: tr.scale, tier: tierIdx };
}

// Active train state { tier, s, x, y, dir, scale } or null when tucked away.
//   Tier 1: 13.0 -> 19.0 s (midpoint 16.0 s dead-center above town!)
//   Tier 2: 19.5 -> 24.5 s (midpoint 22.0 s dead-center on ravine trestle!)
//   Tier 3: 25.0 -> 36.6 s (mid-climb at 27.5 s, high-pass aurora vista at 32.0 s,
//                           cleanly inside summit tunnel by 36.6 s!)
export function trainState(t) {
  if (t >= 12.8 && t <= 19.2) {
    const u = (t - 12.8) / (19.2 - 12.8);
    const s = -0.14 + 1.28 * u;
    return { ...tierPoint(0, s), s };
  }
  if (t >= 19.4 && t <= 24.7) {
    const u = (t - 19.4) / (24.7 - 19.4);
    const s = -0.12 + 1.24 * u;
    return { ...tierPoint(1, s), s };
  }
  if (t >= 24.9 && t <= 36.6) {
    const u = (t - 24.9) / (36.6 - 24.9);
    // Steady climb to the high pass (u < 0.45), scenic slow glide under the
    // aurora (0.45..0.75), then smooth departure into the summit stone tunnel.
    let s;
    if (u < 0.42) {
      s = -0.10 + (u / 0.42) * 0.72;
    } else if (u < 0.75) {
      const k = (u - 0.42) / 0.33;
      s = 0.62 + k * 0.24;
    } else {
      const k = (u - 0.75) / 0.25;
      s = 0.86 + (k * k * (3 - 2 * k)) * 0.32;
    }
    return { ...tierPoint(2, s), s };
  }
  return null;
}

// ------------------------------------ 28-bar 3/4 celesta waltz in D major ----

export function midiToHz(m) {
  return 440 * Math.pow(2, (m - 69) / 12);
}

export const WALTZ_CHORDS = [
  [0,  50, [62, 69, 74]],
  [1,  50, [62, 66, 69]],
  [2,  57, [64, 69, 73]],
  [3,  50, [62, 66, 69]],
  [4,  55, [62, 67, 71]],
  [5,  57, [64, 69, 73]],
  [6,  50, [62, 66, 69]],
  [7,  59, [62, 66, 71]],
  [8,  55, [62, 67, 71]],
  [9,  50, [62, 66, 69]],
  [10, 57, [64, 69, 73]],
  [11, 59, [62, 66, 71]],
  [12, 54, [61, 66, 69]],
  [13, 55, [62, 67, 71]],
  [14, 50, [62, 66, 69]],
  [15, 52, [64, 67, 71]],
  [16, 57, [64, 69, 73]],
  [17, 50, [62, 66, 69, 73]],
  [18, 55, [62, 67, 71, 74]],
  [19, 54, [61, 66, 69, 73]],
  [20, 59, [62, 66, 71, 74]],
  [21, 55, [62, 67, 71, 74]],
  [22, 57, [64, 69, 73, 76]],
  [23, 50, [62, 66, 69]],
  [24, 55, [62, 67, 71]],
  [25, 50, [62, 66, 69]],
  [26, 57, [64, 69, 73]],
  [27, 50, [62, 69, 74]],
];

export const MELODY_NOTES = [
  [0.04, 86, 2.5, 0.72],
  [5.4,  81, 1.8, 0.85], [6.0, 86, 1.2, 0.65], [7.5, 81, 1.0, 0.55], [8.5, 78, 0.8, 0.50],
  [9.0,  74, 1.5, 0.78], [10.5, 78, 0.5, 0.68], [11.0, 81, 1.0, 0.80],
  [12.0, 79, 1.5, 0.76], [13.5, 76, 0.5, 0.66], [14.0, 74, 1.0, 0.72],
  [15.0, 76, 1.5, 0.76], [16.5, 78, 0.5, 0.68], [17.0, 76, 1.0, 0.70],
  [18.0, 74, 2.0, 0.80], [20.0, 69, 1.0, 0.62],
  [21.0, 78, 1.5, 0.80], [22.5, 81, 0.5, 0.72], [23.0, 83, 1.0, 0.82],
  [24.0, 79, 1.5, 0.78], [25.5, 78, 0.5, 0.70], [26.0, 76, 1.0, 0.72],
  [27.0, 74, 1.0, 0.84], [28.0, 78, 1.0, 0.78], [29.0, 81, 1.0, 0.84],
  [30.0, 85, 1.5, 0.86], [31.5, 83, 0.5, 0.74], [32.0, 81, 1.0, 0.80],
  [33.0, 83, 1.5, 0.86], [34.5, 81, 0.5, 0.74], [35.0, 78, 1.0, 0.80],
  [36.0, 81, 2.0, 0.84], [38.0, 78, 1.0, 0.74],
  [39.0, 79, 1.0, 0.84], [40.0, 83, 1.0, 0.82], [41.0, 86, 1.0, 0.88],
  [42.0, 81, 1.5, 0.86], [43.5, 78, 0.5, 0.74], [44.0, 74, 1.0, 0.78],
  [45.0, 76, 1.0, 0.82], [46.0, 79, 1.0, 0.80], [47.0, 83, 1.0, 0.86],
  [48.0, 81, 1.5, 0.88], [49.5, 83, 0.5, 0.78], [50.0, 85, 1.0, 0.90],
  [51.0, 86, 2.0, 0.96], [53.0, 85, 1.0, 0.84],
  [54.0, 83, 1.5, 0.92], [55.5, 81, 0.5, 0.80], [56.0, 79, 1.0, 0.86],
  [57.0, 81, 1.5, 0.92], [58.5, 85, 0.5, 0.82], [59.0, 88, 1.0, 0.94],
  [60.0, 86, 1.5, 0.94], [61.5, 83, 0.5, 0.82], [62.0, 81, 1.0, 0.86],
  [63.0, 83, 1.0, 0.90], [64.0, 86, 1.0, 0.92], [65.0, 90, 1.0, 0.96],
  [66.0, 88, 1.5, 0.92], [67.5, 85, 0.5, 0.80], [68.0, 81, 1.0, 0.84],
  [69.0, 86, 1.5, 0.80], [70.5, 81, 0.5, 0.68], [71.0, 78, 1.0, 0.72],
  [72.0, 79, 1.5, 0.72], [73.5, 76, 0.5, 0.62], [74.0, 74, 1.0, 0.66],
  [75.0, 78, 2.0, 0.66], [77.0, 74, 1.0, 0.58],
  [78.0, 76, 1.5, 0.60], [79.5, 78, 0.5, 0.52], [80.0, 81, 1.0, 0.58],
  [81.0, 78, 2.0, 0.52], [83.0, 81, 1.0, 0.50],
];

// Periodic valley snowflakes (exact integer cycles over 42.0 s for spotless loop).
export function composeSnowflakes(seed = DEFAULT_SEED) {
  const rnd = random(seed + 19);
  const flakes = [];
  for (let i = 0; i < 64; i++) {
    flakes.push({
      x0: rnd() * W,
      y0: rnd() * H,
      fallCycles: 1 + Math.floor(rnd() * 2),        // integer vertical wraps
      driftCycles: (rnd() < 0.5 ? -1 : 1) * (1 + Math.floor(rnd() * 2)),
      swayAmp: 0.9 + rnd() * 2.1,
      swayFreq: 1 + Math.floor(rnd() * 3),
      phase: rnd() * Math.PI * 2,
      bright: 0.68 + rnd() * 0.32,
      sparkle: rnd() < 0.30,
    });
  }
  return flakes;
}

export function composeStars(seed = DEFAULT_SEED) {
  const rnd = random(seed + 91);
  const stars = [];
  for (let i = 0; i < 38; i++) {
    stars.push({
      c: Math.floor(1 + rnd() * (W - 2)),
      r: Math.floor(1 + rnd() * 14),
      cycles: 2 + Math.floor(rnd() * 4),
      phase: rnd() * Math.PI * 2,
      bright: 0.55 + rnd() * 0.45,
      big: rnd() < 0.28,
    });
  }
  return stars;
}
