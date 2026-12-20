// The Week Without Snow: a year on the mesa, in thirty seconds.
//
// This file is the calendar. The picture and the sound both ask it what
// season it is, how deep the snow lies and how tall the corn lilies stand.

export const FPS = 30;
export const FRAMES = 900;
export const LOOP = FRAMES / FPS;

// The photograph. Partway through the green weeks the scene holds still for
// half a second, with a shutter click, the way a camera keeps one moment.
// To give that half second back, the rest of the year runs a little faster,
// so the scene still covers a whole year and the loop still closes.
export const SHUTTER = 19;
export const HOLD = 0.5;
const PACE = LOOP / (LOOP - HOLD);

export function sceneTime(t) {
  if (t < SHUTTER) return t * PACE;
  if (t < SHUTTER + HOLD) return SHUTTER * PACE;
  return (t - HOLD) * PACE;
}

// The real time at which the scene reaches scene time s (for scheduling sound).
export function realTime(s) {
  return s < SHUTTER * PACE ? s / PACE : s / PACE + HOLD;
}

// Smoothstep: 0 before a, 1 after b, an S-curve between. Seasons don't switch,
// they lean into each other.
export function ease(a, b, x) {
  const f = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return f * f * (3 - 2 * f);
}

// How much of the ground is under snow, from 1 (all of it) to 0.
// Winter holds until the melt, which takes the snow in patches; the first
// storms of autumn bring it back by the end of the loop, so the year closes.
export function snow(s) {
  return 1 - ease(7.5, 14, s) + ease(26, 29.6, s);
}

// How far the corn lilies have grown, from 0 to 1. They push up fast once the
// ground is bare, stand through summer, then fold over and lie down.
export function growth(s) {
  return ease(12, 17, s) * (1 - 0.6 * ease(23.5, 27.5, s));
}

// From green (0) through gold (1) to brown (2).
export function autumn(s) {
  return ease(21, 24.5, s) + ease(24, 27, s);
}

// Snow falling, from nothing to a steady fall.
export function snowfall(s) {
  return ease(25.5, 27.5, s) + 1 - ease(2.5, 6, s);
}

// The wind: strong in winter and autumn, gentle in summer.
export function wind(s) {
  return 0.25 + 0.3 * (1 - ease(9, 15, s)) + 0.3 * ease(21, 26, s);
}

// Colors move through the year by blending between keyframes.
export function through(keys, s) {
  for (let i = 0; i < keys.length - 1; i++) {
    const [a, ca] = keys[i];
    const [b, cb] = keys[i + 1];
    if (s >= a && s <= b) {
      const f = ease(a, b, s);
      return ca.map((v, k) => Math.round(v + (cb[k] - v) * f));
    }
  }
  return keys.at(-1)[1];
}

const WINTER_SKY = [[196, 206, 218], [214, 221, 229]];
const SUMMER_SKY = [[132, 151, 214], [170, 184, 222]];
const AUTUMN_SKY = [[160, 175, 204], [196, 200, 210]];
export function sky(s) {
  const keys = (i) => [[0, WINTER_SKY[i]], [9, WINTER_SKY[i]], [15, SUMMER_SKY[i]], [21, SUMMER_SKY[i]], [25, AUTUMN_SKY[i]], [28.5, WINTER_SKY[i]], [30, WINTER_SKY[i]]];
  return [through(keys(0), s), through(keys(1), s)];   // [top, horizon]
}
