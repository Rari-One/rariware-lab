// The Week Without Snow: the sound.
//
// Wind across the mesa all year, meltwater dripping from the cabin eaves,
// chickadees once the ground is bare, leaves rustling in summer, and the one
// click of a camera shutter. Underneath, a quiet chord for each season.

import { HOLD, LOOP, SHUTTER, autumn, ease, growth, realTime, sceneTime, snow, wind } from "./seasons.mjs";

export const RATE = 48000;
const N = Math.round(LOOP * RATE);
const FADE = RATE;                         // one second to blend the seam

function random(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function render() {
  const left = new Float32Array(N);
  const right = new Float32Array(N);
  const rnd = random(1883);

  // Add a sound at a time, panned from -1 (left) to 1 (right), wrapping any
  // tail past the end of the loop back to its start.
  function place(time, wave, pan, gain) {
    const angle = ((pan + 1) * Math.PI) / 4;
    const first = Math.round(time * RATE);
    for (let i = 0; i < wave.length; i++) {
      const j = (first + i) % N;
      left[j] += Math.cos(angle) * gain * wave[i];
      right[j] += Math.sin(angle) * gain * wave[i];
    }
  }

  // Wind and rustling leaves, both from noise. A one-pole low-pass filter
  // keeps the low roar of wind; subtracting a low-passed copy from the noise
  // keeps only the high hiss, which is the leaves. Noise never repeats, so
  // render an extra second and fade it into the start to hide the seam.
  const bed = [new Float32Array(N + FADE), new Float32Array(N + FADE)];
  for (const [ch, seed] of [[0, 1], [1, 2]]) {
    const noise = random(seed * 977);
    let low = 0, lower = 0, mid = 0;
    for (let i = 0; i < N + FADE; i++) {
      const t = (i % N) / RATE;
      const s = sceneTime(t);
      const white = noise() * 2 - 1;
      low += 0.02 * (white - low);
      lower += 0.004 * (low - lower);
      mid += 0.25 * (white - mid);
      // Gusts: slow swells that come round a whole number of times a loop.
      const gust = 0.6 + 0.4 * Math.sin((2 * Math.PI * 7 * t) / LOOP + ch) * Math.sin((2 * Math.PI * 3 * t) / LOOP);
      const air = 3.2 * (low - lower) * wind(s) * gust;
      const leaves = (white - mid) * 0.05 * growth(s) * gust * (1 + 0.6 * autumn(s));
      bed[ch][i] = air + leaves;
    }
    for (let i = 0; i < FADE; i++) {
      const f = i / FADE;
      bed[ch][i] = bed[ch][i] * f + bed[ch][N + i] * (1 - f);
    }
  }
  for (let i = 0; i < N; i++) {
    left[i] += bed[0][i];
    right[i] += bed[1][i];
  }

  // Meltwater dripping from the eaves into a puddle: a short ring that
  // slides down in pitch as the drop's splash settles.
  function drip(pitch) {
    const wave = new Float32Array(Math.round(0.12 * RATE));
    let phase = 0;
    for (let i = 0; i < wave.length; i++) {
      const t = i / RATE;
      phase += (2 * Math.PI * pitch * (1 - 0.35 * Math.min(1, t / 0.03))) / RATE;
      wave[i] = Math.sin(phase) * Math.exp(-t / 0.025);
    }
    return wave;
  }
  for (let t = 0; t < LOOP; t += 0.12 + 0.5 * rnd()) {
    const s = sceneTime(t);
    const melting = snow(s) > 0.15 && snow(s) < 0.95 && s < 20;
    if (melting && rnd() < 0.7) place(t, drip(900 + 900 * rnd()), 0.15 + 0.15 * rnd(), 0.1);
  }

  // A mountain chickadee: "fee-bee", two clear whistles, the second a step
  // lower. A slight wobble in pitch keeps it from sounding like a test tone.
  function feeBee() {
    const notes = [[4150, 0.3], [3720, 0.26]];
    const wave = new Float32Array(Math.round(0.75 * RATE));
    let at = 0, phase = 0;
    for (const [pitch, length] of notes) {
      const n = Math.round(length * RATE);
      for (let i = 0; i < n; i++) {
        const t = i / RATE;
        const env = Math.sin((Math.PI * i) / n) ** 0.6;
        phase += (2 * Math.PI * pitch * (1 + 0.006 * Math.sin(2 * Math.PI * 22 * t))) / RATE;
        wave[at + i] = env * Math.sin(phase);
      }
      at += n + Math.round(0.07 * RATE);
    }
    return wave;
  }
  const song = feeBee();
  [[12.8, -0.6], [15.4, 0.5], [17.4, -0.3], [20.8, 0.6], [22.6, -0.5]].forEach(([s, pan]) => place(realTime(s), song, pan, 0.07));

  // The shutter: two quick clicks as the curtains open and close.
  function click() {
    const wave = new Float32Array(400);
    for (let i = 0; i < wave.length; i++) {
      wave[i] = ((rnd() * 2 - 1) * 0.6 + 0.4 * Math.sin((2 * Math.PI * 1500 * i) / RATE)) * Math.exp(-i / 50);
    }
    return wave;
  }
  place(SHUTTER, click(), 0, 0.5);
  place(SHUTTER + HOLD * 0.15, click(), 0, 0.35);

  // A chord for each season, fading into the next. Each pitch is nudged to a
  // whole number of cycles per loop, so the chords meet themselves at the
  // seam without a click.
  const CHORDS = [
    [146.83, 220.0, 329.63, 349.23],     // winter: D minor, with a ninth
    [196.0, 293.66, 440.0, 493.88],      // spring: G, open and bright
    [130.81, 196.0, 329.63, 587.33],     // summer: C, wide
    [110.0, 164.81, 261.63, 392.0],      // autumn: A minor seventh
  ];
  // Four crossfades that always add up to one: each season's chord fades in
  // as the last one fades out, and winter wraps round the end of the loop.
  const weights = (s) => [
    1 - ease(11, 14, s) + ease(27, 30, s),
    ease(11, 14, s) - ease(16, 19, s),
    ease(16, 19, s) - ease(22.5, 25, s),
    ease(22.5, 25, s) - ease(27, 30, s),
  ];
  for (let i = 0; i < N; i++) {
    const t = i / RATE;
    const s = sceneTime(t);
    let sum = 0;
    const w = weights(s);
    CHORDS.forEach((notes, k) => {
      if (w[k] <= 0) return;
      for (const f of notes) {
        const fit = Math.round(f * LOOP) / LOOP;
        sum += w[k] * Math.sin(2 * Math.PI * fit * t) * (1 + 0.15 * Math.sin(2 * Math.PI * 2 * fit * t));
      }
    });
    left[i] += 0.012 * sum;
    right[i] += 0.012 * sum;
  }

  // Scale so the loudest moment peaks just under full scale, then write
  // little-endian 16-bit stereo: left, right, left, right ...
  let peak = 0;
  for (let i = 0; i < N; i++) peak = Math.max(peak, Math.abs(left[i]), Math.abs(right[i]));
  const gain = (0.89 * 32767) / peak;
  const pcm = Buffer.alloc(N * 4);
  for (let i = 0; i < N; i++) {
    pcm.writeInt16LE(Math.round(left[i] * gain), i * 4);
    pcm.writeInt16LE(Math.round(right[i] * gain), i * 4 + 2);
  }
  return pcm;
}
