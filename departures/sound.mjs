// Departures: the sound.
//
// Every flap the picture turns makes a click here, at the exact moment it
// lands, from the left or the right depending on where it hangs on the board.
// Thousands of them together make the clatter of a board changing. Once it
// settles, a chime sounds in a large, empty hall.

import { LOOP, SHIFT_EVERY } from "./timetable.mjs";
import { MODULES, PLAN, STEP, W, random } from "./board.mjs";

export const RATE = 48000;
const N = Math.round(LOOP * RATE);

export function render() {
  const left = new Float32Array(N);
  const right = new Float32Array(N);
  const rnd = random(2112);

  // Add a sound starting at a time, panned from -1 (left) to 1 (right).
  // Equal-power panning keeps it equally loud wherever it sits. Anything that
  // runs past the end of the loop wraps around to the start, so the seam is
  // already mixed in.
  function place(time, wave, pan, gain = 1) {
    const angle = ((pan + 1) * Math.PI) / 4;
    const gl = Math.cos(angle) * gain;
    const gr = Math.sin(angle) * gain;
    const first = Math.round(time * RATE);
    for (let i = 0; i < wave.length; i++) {
      const j = (((first + i) % N) + N) % N;
      left[j] += gl * wave[i];
      right[j] += gr * wave[i];
    }
  }

  // One flap landing: a burst of noise that dies away in a few milliseconds,
  // plus a short ring at the module's own pitch, the plastic tick of a flap
  // hitting its stop. Every module is tuned slightly differently.
  function click(pitch, loud) {
    const wave = new Float32Array(360);
    for (let i = 0; i < wave.length; i++) {
      const noise = (rnd() * 2 - 1) * Math.exp(-i / 22);
      const tick = Math.sin((2 * Math.PI * pitch * i) / RATE) * Math.exp(-i / 70);
      wave[i] = loud * (0.55 * noise + 0.45 * tick);
    }
    return wave;
  }

  MODULES.forEach((m, k) => {
    const pitch = 1700 + 1500 * rnd();
    const pan = 0.8 * ((m.x / W) * 2 - 1);
    for (const r of PLAN.perModule[k]) {
      for (let flap = 0; flap < r.steps; flap++) {
        // The flap lands halfway through its step, on the frame where the
        // picture shows the new letter. The last flap hits hardest.
        const landing = r.start + (flap + 0.5) * STEP;
        const loud = (flap === r.steps - 1 ? 1.6 : 1) * (0.7 + 0.3 * rnd());
        place(landing, click(pitch, loud), pan, 0.12);
      }
    }
  });

  // The chime: four bell notes after the board settles. A bell's overtones
  // are not whole multiples of its pitch, which is what makes it sound like
  // metal rather than a string. Higher overtones fade sooner.
  const PARTIALS = [[1, 1, 1.8], [2.01, 0.45, 1.0], [2.76, 0.3, 0.6], [5.4, 0.12, 0.25]];
  function bell(freq) {
    const wave = new Float32Array(Math.round(2.6 * RATE));
    for (let i = 0; i < wave.length; i++) {
      const t = i / RATE;
      let s = 0;
      for (const [ratio, amp, decay] of PARTIALS) {
        s += amp * Math.sin(2 * Math.PI * freq * ratio * t) * Math.exp(-t / decay);
      }
      wave[i] = s * Math.min(1, t / 0.004);
    }
    return wave;
  }
  const PHRASE = [659.26, 493.88, 554.37, 440.0];          // E5, B4, C#5, A4
  const notes = PHRASE.map(bell);
  // A hall is mostly echoes: copies of the sound arriving later and quieter
  // from walls further away. Six of them, alternating sides, stand in for
  // the reflections of a big, hard room.
  const ECHOES = [[0, 0, 1], [0.083, -0.6, 0.42], [0.131, 0.6, 0.34], [0.197, -0.3, 0.26], [0.29, 0.4, 0.19], [0.43, 0, 0.13]];
  for (let shift = 0; shift < LOOP; shift += SHIFT_EVERY) {
    notes.forEach((note, i) => {
      for (const [delay, pan, gain] of ECHOES) place(shift + 3.7 + 0.42 * i + delay, note, pan, 0.07 * gain);
    });
  }

  // Room tone: the low rumble of a big building at night. White noise summed
  // into a slow random walk (brown noise), which keeps the low end and loses
  // the hiss. Noise never repeats, so make one extra second and fade it into
  // the start: the end of the loop then flows into its beginning.
  const FADE = RATE;
  const room = new Float32Array(N + FADE);
  let walk = 0;
  for (let i = 0; i < room.length; i++) {
    walk = 0.998 * walk + 0.02 * (rnd() * 2 - 1);
    room[i] = walk;
  }
  for (let i = 0; i < FADE; i++) {
    const f = i / FADE;
    room[i] = room[i] * f + room[N + i] * (1 - f);
  }
  for (let i = 0; i < N; i++) {
    left[i] += 0.03 * room[i];
    right[i] += 0.03 * room[(i + 2400) % N];   // 50 ms apart: a wider room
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
