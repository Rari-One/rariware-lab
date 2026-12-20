// Winter Switchback: stereo 48 kHz soundtrack synthesizer (zero dependencies).
//
// Synthesizes an original 28-bar 3/4 celesta & music-box waltz in D major
// (120 BPM, 42.0 s exact) with a gentle snowy rail rhythm, miniature steam
// train chugs & warm narrow-gauge whistle/bell accents panned across all three
// switchback tiers, window-wake chimes, a shimmering high-pass aurora pad, and
// a true circular wrap-around reverb for a click-free loop seam.

import {
  BAR_SEC,
  BEAT_SEC,
  BUILDINGS,
  DEFAULT_SEED,
  LOOP,
  MELODY_NOTES,
  SAMPLE_RATE,
  W,
  WALTZ_CHORDS,
  auroraIntensity,
  midiToHz,
  random,
  trainState,
} from "./score.mjs";

const SR = SAMPLE_RATE;
const N_SAMPLES = Math.round(LOOP * SR);    // 2,016,000 stereo pairs = 42.0 s
const TABLE_SIZE = 2048;
const TABLE_MASK = TABLE_SIZE - 1;

function makeTable(harmonics) {
  const tbl = new Float64Array(TABLE_SIZE);
  let peak = 0;
  for (const [k, amp] of harmonics) {
    const step = (Math.PI * 2 * k) / TABLE_SIZE;
    for (let i = 0; i < TABLE_SIZE; i++) {
      tbl[i] += amp * Math.sin(step * i);
    }
  }
  for (let i = 0; i < TABLE_SIZE; i++) peak = Math.max(peak, Math.abs(tbl[i]));
  const inv = peak > 0 ? 1 / peak : 1;
  for (let i = 0; i < TABLE_SIZE; i++) tbl[i] *= inv;
  return tbl;
}

const BASS_TBL = makeTable([[1, 1.0], [2, 0.32], [3, 0.08]]);
const HARP_TBL = makeTable([[1, 1.0], [2, 0.42], [3, 0.16], [4, 0.05]]);
const PAD_TBL  = makeTable([[1, 1.0], [2, 0.18], [3, 0.07], [4, 0.03]]);

class LoopMix {
  constructor(length = N_SAMPLES) {
    this.n = length;
    this.left = new Float64Array(length);
    this.right = new Float64Array(length);
  }

  addMono(startSec, samples, gain = 1.0, pan = 0.0) {
    const p = Math.max(-0.85, Math.min(0.85, pan));
    const angle = (p + 1) * (Math.PI * 0.25);
    const gl = gain * Math.cos(angle);
    const gr = gain * Math.sin(angle);
    const n = this.n;
    const left = this.left;
    const right = this.right;
    let idx = ((Math.round(startSec * SR) % n) + n) % n;
    for (let i = 0; i < samples.length; i++) {
      const s = samples[i];
      left[idx] += s * gl;
      right[idx] += s * gr;
      if (++idx === n) idx = 0;
    }
  }
}

// Bright, cozy celesta note with soft felt-hammer ping.
function celestaNote(freq, durSec, velocity = 0.8) {
  const totalSec = Math.max(0.35, Math.min(2.4, durSec + 0.65));
  const count = Math.floor(SR * totalSec);
  const out = new Float64Array(count);
  const w1 = (Math.PI * 2 * freq) / SR;
  const w2 = (Math.PI * 2 * freq * 2.0) / SR;
  const w3 = (Math.PI * 2 * freq * 3.98) / SR;
  const w4 = (Math.PI * 2 * freq * 5.42) / SR;
  const d1 = -1 / (SR * (0.48 + 0.35 * durSec));
  const d2 = -1 / (SR * 0.22);
  const d3 = -1 / (SR * 0.085);
  const d4 = -1 / (SR * 0.032);
  const att = Math.max(1, Math.floor(SR * 0.0045));
  const scale = 0.26 * velocity;
  for (let i = 0; i < count; i++) {
    const envA = i < att ? i / att : 1;
    const s =
      Math.sin(w1 * i) * Math.exp(d1 * i) +
      0.34 * Math.sin(w2 * i) * Math.exp(d2 * i) +
      0.16 * Math.sin(w3 * i) * Math.exp(d3 * i) +
      0.09 * Math.sin(w4 * i) * Math.exp(d4 * i);
    out[i] = s * envA * scale;
  }
  return out;
}

// Crystalline glockenspiel / alpine bell chime.
function glockChime(freq, durSec = 1.5, velocity = 0.8) {
  const count = Math.floor(SR * durSec);
  const out = new Float64Array(count);
  const w1 = (Math.PI * 2 * freq) / SR;
  const w2 = (Math.PI * 2 * freq * 2.756) / SR;
  const w3 = (Math.PI * 2 * freq * 5.404) / SR;
  const d1 = -1 / (SR * durSec * 0.42);
  const d2 = -1 / (SR * durSec * 0.16);
  const d3 = -1 / (SR * 0.04);
  const att = Math.max(1, Math.floor(SR * 0.0025));
  const scale = 0.22 * velocity;
  for (let i = 0; i < count; i++) {
    const envA = i < att ? i / att : 1;
    out[i] = (
      Math.sin(w1 * i) * Math.exp(d1 * i) +
      0.28 * Math.sin(w2 * i) * Math.exp(d2 * i) +
      0.11 * Math.sin(w3 * i) * Math.exp(d3 * i)
    ) * envA * scale;
  }
  return out;
}

function pluckNote(freq, durSec, table, velocity = 0.7) {
  const count = Math.floor(SR * durSec);
  const out = new Float64Array(count);
  const inc = (freq * TABLE_SIZE) / SR;
  const dec = -1 / (SR * durSec * 0.38);
  const att = Math.max(1, Math.floor(SR * 0.006));
  const scale = 0.24 * velocity;
  let pos = 0;
  for (let i = 0; i < count; i++) {
    const envA = i < att ? i / att : 1;
    out[i] = table[Math.floor(pos) & TABLE_MASK] * Math.exp(dec * i) * envA * scale;
    pos += inc;
  }
  return out;
}

// Gentle snowy narrow-gauge rail clickety-clack (warm wooden tie + steel rail).
function railClack(isSecond = false, strength = 1.0) {
  const count = Math.floor(SR * 0.045);
  const out = new Float64Array(count);
  const f1 = isSecond ? 390 : 460;
  const f2 = isSecond ? 1180 : 1420;
  const w1 = (Math.PI * 2 * f1) / SR;
  const w2 = (Math.PI * 2 * f2) / SR;
  const d1 = -1 / (SR * 0.009);
  const d2 = -1 / (SR * 0.004);
  const scale = 0.11 * strength;
  for (let i = 0; i < count; i++) {
    out[i] = (0.68 * Math.sin(w1 * i) * Math.exp(d1 * i) + 0.36 * Math.sin(w2 * i) * Math.exp(d2 * i)) * scale;
  }
  return out;
}

// Soft miniature steam-train chug puff (band-shaped filtered noise burst).
function steamChug(rnd, strength = 1.0) {
  const count = Math.floor(SR * 0.13);
  const out = new Float64Array(count);
  const att = Math.floor(SR * 0.016);
  const dec = -1 / (SR * 0.038);
  let lp = 0;
  let hp = 0;
  let prev = 0;
  const scale = 0.15 * strength;
  for (let i = 0; i < count; i++) {
    const x = rnd() * 2 - 1;
    lp += 0.24 * (x - lp);
    hp = 0.86 * (hp + lp - prev);
    prev = lp;
    const env = i < att ? i / att : Math.exp(dec * (i - att));
    out[i] = hp * env * scale;
  }
  return out;
}

// Warm distant narrow-gauge mountain steam whistle (mellow D-major triad).
function steamWhistle(durSec = 0.95, strength = 0.75) {
  const count = Math.floor(SR * durSec);
  const out = new Float64Array(count);
  const freqs = [midiToHz(74), midiToHz(78), midiToHz(81)]; // D5, F#5, A5
  const att = Math.floor(SR * 0.10);
  const rel = Math.floor(SR * 0.22);
  const scale = 0.085 * strength;
  for (let i = 0; i < count; i++) {
    const envA = i < att ? i / att : 1;
    const envR = i > count - rel ? (count - i) / rel : 1;
    const vib = 1 + 0.0025 * Math.sin((Math.PI * 2 * 5.2 * i) / SR);
    let s = 0;
    for (let k = 0; k < freqs.length; k++) {
      const w = (Math.PI * 2 * freqs[k] * vib) / SR;
      s += (k === 0 ? 0.55 : k === 1 ? 0.35 : 0.45) * (Math.sin(w * i) + 0.14 * Math.sin(w * 2 * i));
    }
    out[i] = s * envA * envR * scale;
  }
  return out;
}

// Warm shimmering stereo string/choir pad across Act 4 (Bars 18-25).
function addAuroraPad(mix) {
  const left = mix.left;
  const right = mix.right;
  const n = mix.n;
  const fade = Math.floor(0.32 * SR);

  for (const [barIdx, rootM, chordMs] of WALTZ_CHORDS) {
    if (barIdx < 18 || barIdx > 25) continue;
    const s0 = Math.floor(barIdx * BAR_SEC * SR);
    const s1 = Math.floor(((barIdx + 1) * BAR_SEC + 0.45) * SR);
    const len = s1 - s0;
    const voices = chordMs.map((m, idx) => {
      const hz = midiToHz(m);
      return [(hz * 0.9985 * TABLE_SIZE) / SR, (hz * 1.0015 * TABLE_SIZE) / SR, idx * 137];
    });
    const rhz = midiToHz(rootM);
    voices.push([(rhz * TABLE_SIZE) / SR, (rhz * 1.001 * TABLE_SIZE) / SR, 0]);

    for (let k = 0; k < len; k++) {
      const idx = (s0 + k) % n;
      const envA = auroraIntensity((s0 + k) / SR);
      if (envA < 0.004) continue;
      let win = 1;
      if (k < fade) win = k / fade;
      else if (k > len - fade) win = (len - k) / fade;
      let sl = 0;
      let sr = 0;
      for (let v = 0; v < voices.length; v++) {
        const [incL, incR, ph] = voices[v];
        sl += PAD_TBL[Math.floor(ph + incL * k) & TABLE_MASK];
        sr += PAD_TBL[Math.floor(ph + incR * k) & TABLE_MASK];
      }
      const g = 0.048 * envA * win;
      left[idx] += sl * g;
      right[idx] += sr * g;
    }
  }
}

// Circular multi-tap reverb wrapping seamlessly across N_SAMPLES -> 0.
function circularReverb(left, right, wet = 0.30) {
  const n = left.length;
  const outL = new Float64Array(left);
  const outR = new Float64Array(right);
  const sendL = new Float64Array(n);
  const sendR = new Float64Array(n);

  let lpL = 0;
  let lpR = 0;
  for (let i = n - 1024; i < n; i++) {
    lpL += 0.32 * (left[i] - lpL);
    lpR += 0.32 * (right[i] - lpR);
  }
  for (let i = 0; i < n; i++) {
    lpL += 0.32 * (left[i] - lpL);
    lpR += 0.32 * (right[i] - lpR);
    sendL[i] = lpL;
    sendR[i] = lpR;
  }

  const tapsL = [[1699, 0.34], [3541, 0.24], [5827, 0.17], [8641, 0.11]];
  const tapsR = [[1913, 0.34], [3877, 0.24], [6203, 0.17], [9127, 0.11]];

  for (const [delay, gain] of tapsL) {
    const g = gain * wet;
    const gc = g * 0.35;
    for (let i = 0; i < n; i++) {
      const j = i >= delay ? i - delay : i - delay + n;
      outL[i] += sendL[j] * g + sendR[j] * gc;
    }
  }
  for (const [delay, gain] of tapsR) {
    const g = gain * wet;
    const gc = g * 0.35;
    for (let i = 0; i < n; i++) {
      const j = i >= delay ? i - delay : i - delay + n;
      outR[i] += sendR[j] * g + sendL[j] * gc;
    }
  }
  return [outL, outR];
}

export function render(seed = DEFAULT_SEED) {
  const rnd = random(seed);
  const mix = new LoopMix(N_SAMPLES);

  // 1) Celesta waltz melody across all 28 bars
  for (const [beatPos, midiNote, durBeats, vel] of MELODY_NOTES) {
    const tSec = beatPos * BEAT_SEC;
    const freq = midiToHz(midiNote);
    const pan = 0.18 * Math.sin(beatPos * 0.35);
    mix.addMono(tSec, celestaNote(freq, durBeats * BEAT_SEC, vel), 1.0, pan);
    if (beatPos >= 54 && beatPos < 72 && vel >= 0.84) {
      mix.addMono(tSec, glockChime(freq * 2, 1.1, vel * 0.40), 0.62, -pan * 1.3);
    }
  }

  // 2) Cozy 3/4 harp & pizzicato waltz accompaniment (Bars 3..26)
  for (const [barIdx, rootM, chordMs] of WALTZ_CHORDS) {
    if (barIdx < 3 || barIdx > 26) continue;
    const tBar = barIdx * BAR_SEC;
    let actGain = 1.0;
    if (barIdx === 3) actGain = 0.72;
    else if (barIdx >= 18 && barIdx <= 23) actGain = 1.12;
    else if (barIdx >= 24) actGain = 0.65 - 0.15 * (barIdx - 24);

    mix.addMono(tBar, pluckNote(midiToHz(rootM), 0.95, BASS_TBL, 0.78 * actGain), 0.95, -0.08);
    for (const [bOff, bVel] of [[1.0, 0.56], [2.0, 0.48]]) {
      const tB = tBar + bOff * BEAT_SEC;
      for (let i = 0; i < Math.min(3, chordMs.length); i++) {
        const pan = -0.28 + 0.28 * i;
        mix.addMono(tB + i * 0.012, pluckNote(midiToHz(chordMs[i]), 0.72, HARP_TBL, bVel * actGain), 0.58, pan);
      }
    }
  }

  // 3) Window-wake chimes panned to each Silverton Victorian building (Act 2)
  const wakeNotes = [74, 76, 78, 81, 86, 90];
  BUILDINGS.forEach((b, idx) => {
    const cx = b.left + b.width * 0.5;
    const pan = ((cx / W) - 0.5) * 1.5;
    mix.addMono(b.wakeT, glockChime(midiToHz(wakeNotes[idx % wakeNotes.length]), 1.45, 0.74), 0.80, pan);
  });

  // 4) Gentle snowy rail rhythm + miniature steam chugs panned along all 3 tiers
  const clackA = railClack(false, 1.0);
  const clackB = railClack(true, 0.78);
  let stepIdx = 0;
  for (let tStep = 13.0; tStep < 36.2; tStep += 0.25, stepIdx++) {
    const st = trainState(tStep);
    if (!st || st.s < -0.05 || st.s > 1.02) continue;
    const pan = ((st.x / W) - 0.5) * 1.4;
    const distAtten = st.tier === 0 ? 1.0 : st.tier === 1 ? 0.74 : 0.48;
    const accent = stepIdx % 4 === 0 ? 1.15 : 0.82;
    mix.addMono(tStep, steamChug(rnd, distAtten * accent), 0.70, pan);
    if (stepIdx % 2 === 0) {
      mix.addMono(tStep, clackA, 0.48 * distAtten, pan);
      mix.addMono(tStep + 0.085, clackB, 0.42 * distAtten, pan);
    }
  }

  // 5) Departure chime, warm narrow-gauge whistle & high-pass aurora chime
  mix.addMono(13.0, steamWhistle(0.95, 0.78), 0.90, -0.55);
  mix.addMono(19.65, glockChime(midiToHz(88), 0.85, 0.68), 0.72, 0.55);
  mix.addMono(19.83, glockChime(midiToHz(93), 1.05, 0.64), 0.72, 0.52);
  mix.addMono(28.0, steamWhistle(1.25, 0.62), 0.82, 0.15);
  for (const [off, m, pan] of [[0.0, 74, 0.0], [0.05, 81, -0.25], [0.10, 86, 0.25], [0.16, 90, 0.0]]) {
    mix.addMono(28.1 + off, glockChime(midiToHz(m), 2.5, 0.85), 0.86, pan);
  }

  // 6) Shimmering high-pass aurora pad & circular wrap-around reverb
  addAuroraPad(mix);
  const [left, right] = circularReverb(mix.left, mix.right, 0.30);

  // 7) Loudness calibration toward -14.0 LUFS with gentle soft limiter (< -1.5 dBFS)
  let sq = 0;
  for (let i = 0; i < N_SAMPLES; i += 4) {
    sq += left[i] * left[i] + right[i] * right[i];
  }
  const rms = Math.sqrt(sq / (2 * (N_SAMPLES / 4))) || 1e-9;
  const gain = 0.146 / rms;
  const ceiling = 0.80;
  const invCeil = 1 / ceiling;

  const pcm = Buffer.alloc(N_SAMPLES * 4);
  for (let i = 0; i < N_SAMPLES; i++) {
    const sl = ceiling * Math.tanh(left[i] * gain * invCeil);
    const sr = ceiling * Math.tanh(right[i] * gain * invCeil);
    const il = Math.max(-32767, Math.min(32767, Math.round(sl * 32767)));
    const ir = Math.max(-32767, Math.min(32767, Math.round(sr * 32767)));
    pcm.writeInt16LE(il, i * 4);
    pcm.writeInt16LE(ir, i * 4 + 2);
  }
  return pcm;
}
