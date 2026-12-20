// Winter Switchback: full-frame 68 x 60 vertical solid-block alpine renderer.
//
// Zero Braille dithering (0.0% Braille): paints the San Juan peaks, midnight
// starry sky, emerald-gold-violet aurora, three zigzagging narrow-gauge timber
// switchback trestles, perspective-scaled steam train, and Victorian Silverton
// mountain town using crisp solid blocks (█), sky-edge half-blocks (▄), and
// clean sky stars/snow (* ·).

import {
  BUILDINGS,
  DEFAULT_SEED,
  FPS,
  H,
  LOOP,
  STREETLAMPS,
  TIERS,
  W,
  auroraIntensity,
  buildingWarmth,
  clamp,
  composeSnowflakes,
  composeStars,
  lampWarmth,
  passGlow,
  smoothstep,
  snowDriftBoost,
  tierPoint,
  trainState,
} from "./score.mjs";

export { H, W };

export const BACKGROUND = [10, 15, 30];

const FULL = 0x2588;   // █
const BOT  = 0x2584;   // ▄ (used strictly on dark-sky silhouettes)
const STAR = 0x002a;   // *
const DOT  = 0x00b7;   // ·

function mix(a, b, t) {
  const k = clamp(t);
  return [
    Math.round(a[0] + (b[0] - a[0]) * k),
    Math.round(a[1] + (b[1] - a[1]) * k),
    Math.round(a[2] + (b[2] - a[2]) * k),
  ];
}

// ------------------------------------------- San Juan mountain silhouette ----
// Asymmetric Colorado peaks framing a high central alpine pass:
//   left crag around col 14 (row 9.2), right summit around col 53 (row 8.4),
//   central saddle dipping to row 15.8 so the starry sky & aurora shine.
function peakRow(c) {
  const pLeft  = 9.2 + Math.abs(c - 13.5) * 0.44 + 0.55 * Math.sin(c * 0.37);
  const pMid   = 12.6 + Math.abs(c - 34.5) * 0.52 + 0.35 * Math.cos(c * 0.41);
  const pRight = 8.4 + Math.abs(c - 53.5) * 0.46 + 0.50 * Math.sin(c * 0.31 + 1.1);
  const main = Math.min(pLeft, pRight);
  const blended = Math.min(main, pMid + 1.4);
  return clamp(blended, 8.0, 17.5);
}

// Distant background peak behind the central saddle for atmospheric depth.
function farPeakRow(c) {
  return 11.8 + Math.abs(c - 34.0) * 0.38 + 0.35 * Math.sin(c * 0.29);
}

const PEAK_Y = new Float64Array(W);
const FAR_Y  = new Float64Array(W);
for (let c = 0; c < W; c++) {
  PEAK_Y[c] = peakRow(c);
  FAR_Y[c] = farPeakRow(c);
}

// Perspective-scaled alpine spruce trees placed cleanly off the tracks.
const SPRUCES = [
  // High alpine spruces (small, between Tiers 2 & 3)
  { c: 15, baseR: 25, h: 2 },
  { c: 23, baseR: 25, h: 2 },
  { c: 45, baseR: 24, h: 2 },
  { c: 58, baseR: 24, h: 2 },
  // Mid mountainside spruces (medium, between Tiers 1 & 2)
  { c: 5,  baseR: 38, h: 4 },
  { c: 12, baseR: 37, h: 3 },
  { c: 18, baseR: 36, h: 3 },
  { c: 47, baseR: 36, h: 3 },
  { c: 54, baseR: 36, h: 4 },
  { c: 64, baseR: 35, h: 4 },
  // Foreground valley spruces (tall, framing Silverton Main Street)
  { c: 0,  baseR: 54, h: 6 },
  { c: 14, baseR: 54, h: 5 },
  { c: 37, baseR: 54, h: 5 },
  { c: 48, baseR: 54, h: 5 },
  { c: 67, baseR: 55, h: 6 },
];

const STARS = composeStars(DEFAULT_SEED);
const FLAKES = composeSnowflakes(DEFAULT_SEED);

// ---------------------------------------------- Per-frame canvas helpers ----
function makeCanvas() {
  const ch = new Uint16Array(W * H);
  const r  = new Uint8Array(W * H);
  const g  = new Uint8Array(W * H);
  const b  = new Uint8Array(W * H);

  function put(col, row, code, rgb) {
    const c = Math.round(col);
    const y = Math.round(row);
    if (c < 0 || c >= W || y < 0 || y >= H) return;
    const i = y * W + c;
    ch[i] = code;
    r[i] = rgb[0];
    g[i] = rgb[1];
    b[i] = rgb[2];
  }

  function getRgb(col, row) {
    const c = Math.round(col);
    const y = Math.round(row);
    if (c < 0 || c >= W || y < 0 || y >= H) return BACKGROUND;
    const i = y * W + c;
    return [r[i], g[i], b[i]];
  }

  function getCode(col, row) {
    const c = Math.round(col);
    const y = Math.round(row);
    if (c < 0 || c >= W || y < 0 || y >= H) return FULL;
    return ch[y * W + c];
  }

  return { ch, r, g, b, put, getRgb, getCode };
}

// -------------------------------------- Layer 1: Midnight Sky & Aurora ------
function drawSkyAndAurora(cv, t, aur) {
  const phase = (t / LOOP) * Math.PI * 2;
  for (let row = 0; row < 24; row++) {
    const gy = clamp(row / 22);
    const baseSky = mix([9, 14, 28], [22, 34, 62], gy);
    for (let col = 0; col < W; col++) {
      let rgb = baseSky;
      if (aur > 0.004 && row <= 18) {
        const wave1 = Math.sin(col * 0.12 + phase * 2.0 + Math.sin(col * 0.05 - phase) * 1.5);
        const wave2 = Math.sin(col * 0.08 - phase * 3.0 + 1.4);
        const ribbonCenter = 6.2 + 2.4 * wave1 + 1.1 * wave2;
        const dist = Math.abs(row - ribbonCenter);
        const band = Math.exp(-(dist * dist) / 13.5);
        const curtain = 0.62 + 0.38 * Math.sin(col * 0.25 - phase * 2.0 + row * 0.16);
        const strength = aur * band * curtain;
        if (strength > 0.015) {
          // Warm gold lower hem -> luminous emerald/teal heart -> alpine violet crown
          let aurCol;
          if (row > ribbonCenter + 1.0) {
            aurCol = mix([46, 232, 162], [248, 212, 114], clamp((row - ribbonCenter - 1.0) / 3.0));
          } else if (row < ribbonCenter - 1.4) {
            aurCol = mix([40, 198, 224], [156, 102, 242], clamp((ribbonCenter - 1.4 - row) / 3.6));
          } else {
            aurCol = mix([44, 234, 164], [42, 200, 224], 0.5 + 0.5 * wave2);
          }
          rgb = mix(rgb, aurCol, clamp(strength * 0.92));
        }
      }
      cv.put(col, row, FULL, rgb);
    }
  }

  // Crisp twinkling Colorado stars strictly above the mountain ridgeline.
  for (const st of STARS) {
    if (st.r >= Math.floor(Math.min(PEAK_Y[st.c], FAR_Y[st.c])) - 1) continue;
    const tw = 0.52 + 0.48 * Math.sin((t / LOOP) * Math.PI * 2 * st.cycles + st.phase);
    const bri = st.bright * tw * (1 - 0.30 * aur);
    if (bri < 0.28) continue;
    const col = mix([134, 168, 222], [246, 250, 255], clamp(bri));
    cv.put(st.c, st.r, st.big && tw > 0.65 ? STAR : DOT, col);
  }
}

// ------------------------------------ Layer 2 & 3: San Juan Peaks & Slope ---
function drawMountainsAndSlope(cv, t, aur) {
  const aurTint = [64, 208, 178];
  const passShimmer = passGlow(t);

  // Far background peak peeking through the central saddle.
  for (let col = 20; col < 49; col++) {
    const fy = FAR_Y[col];
    const startR = Math.floor(fy);
    for (let row = startR; row < 20; row++) {
      if (row >= PEAK_Y[col]) break;
      const lit = col < 34;
      let rgb = lit ? [96, 118, 156] : [52, 68, 102];
      if (aur > 0.01) rgb = mix(rgb, aurTint, aur * 0.26);
      const frac = fy - startR;
      cv.put(col, row, row === startR && frac > 0.45 ? BOT : FULL, rgb);
    }
  }

  // Main towering San Juan peaks + steep descending mountainside (rows 8..54).
  for (let col = 0; col < W; col++) {
    const py = PEAK_Y[col];
    const topR = Math.floor(py);
    const frac = py - topR;

    // Sculpted peak face lighting (crisp on upper peaks, organically feathered below)
    const peakLitLeft  = 1 - smoothstep(12.5, 16.0, col);
    const peakLitRight = smoothstep(32.0, 38.0, col) * (1 - smoothstep(52.0, 56.0, col));
    const upperLit = clamp(peakLitLeft + peakLitRight);

    for (let row = topR; row <= 54; row++) {
      const depth = row - py;

      // Dramatic shadowed alpine canyon/ravine descending cols 22..46 beneath Tier 2
      const ravineCenter = 34.5 - (row - 28) * 0.22;
      const ravineDist = Math.abs(col - ravineCenter);
      const ravineMask =
        smoothstep(22, 28, row) *
        (1 - smoothstep(40, 46, row)) *
        Math.exp(-(ravineDist * ravineDist) / 115);

      let rgb;
      if (depth < 7.5) {
        const rockNoise = Math.sin(col * 0.72 + row * 0.55) * Math.cos(col * 0.33 - row * 0.85);
        const litSnow = mix([216, 232, 248], [180, 202, 228], clamp(depth / 7.5));
        const shdRock = mix([74, 96, 134], [56, 74, 110], clamp(depth / 7.5));
        rgb = mix(shdRock, litSnow, upperLit);
        if (upperLit > 0.5 && rockNoise < -0.45 && depth > 1.8) rgb = mix(rgb, [90, 112, 148], 0.52);
        if (upperLit <= 0.5 && rockNoise > 0.35 && depth > 1.2) rgb = mix(rgb, [132, 156, 192], 0.40);
        if (aur > 0.01) {
          rgb = mix(rgb, aurTint, aur * (0.15 + 0.16 * upperLit) * (1 - depth / 9));
        }
        if (passShimmer > 0.01 && Math.abs(col - 36) < 16) {
          rgb = mix(rgb, [238, 246, 255], passShimmer * 0.14);
        }
      } else {
        // Organic descending snow ridges (no hard vertical shadow seams!)
        const blendOut = smoothstep(7.5, 16.0, depth);
        const ridgeWave = 0.5 + 0.5 * Math.sin(col * 0.11 + row * 0.18 + Math.sin(row * 0.12) * 1.6);
        const drift = 0.5 + 0.5 * Math.sin(col * 0.21 - row * 0.24);
        const organicLight = clamp(0.32 + 0.46 * ridgeWave + 0.14 * drift);
        const lightSide = mix([upperLit * 100, 0, 0], [organicLight * 100, 0, 0], blendOut)[0] / 100;

        const slopeSnow   = mix([162, 184, 214], [212, 226, 244], drift * 0.85);
        const slopeShadow = mix([94, 116, 152], [126, 148, 182], drift * 0.70);
        rgb = mix(slopeShadow, slopeSnow, clamp(lightSide));

        // Carve the shadowed alpine ravine so the Tier 2 timber trestle pops!
        if (ravineMask > 0.04) {
          const canyonCol = mix([38, 52, 82], [62, 80, 116], drift * 0.5);
          rgb = mix(rgb, canyonCol, clamp(ravineMask * 0.90));
        }

        // Cool-emerald aurora reflection on upper snow slopes
        if (aur > 0.01 && row < 32) {
          rgb = mix(rgb, aurTint, aur * 0.20 * (1 - (row - 16) / 18));
        }
      }

      // Crisp half-block edge strictly along the dark-sky mountain silhouette
      if (row === topR && frac > 0.42) {
        cv.put(col, row, BOT, rgb);
      } else {
        cv.put(col, row, FULL, rgb);
      }
    }
  }
}

// ------------------------------------ Perspective-scaled alpine spruces -----
function drawSpruce(cv, sp) {
  const darkPine  = [16, 48, 36];
  const midPine   = [24, 68, 48];
  const snowBough = [204, 220, 238];
  const trunk     = [66, 42, 26];

  cv.put(sp.c, sp.baseR, FULL, trunk);
  for (let dy = 1; dy <= sp.h; dy++) {
    const r = sp.baseR - dy;
    const halfW = dy === sp.h ? 0 : Math.min(2, Math.floor((sp.h - dy) * 0.55) + 1);
    for (let dx = -halfW; dx <= halfW; dx++) {
      const col = sp.c + dx;
      const isEdge = Math.abs(dx) === halfW;
      const isSnowTip = dy === sp.h || (isEdge && (dy % 2 === 0));
      const rgb = isSnowTip ? snowBough : dx <= 0 ? midPine : darkPine;
      cv.put(col, r, FULL, rgb);
    }
  }
}

// ------------------- Layer 4: Switchback Trestles & Stone Tunnel Portals ----
function drawTunnelPortal(cv, portal, scale) {
  if (!portal) return;
  const stoneDark = [58, 66, 82];
  const stoneMid  = [92, 102, 120];
  const snowCap   = [220, 232, 246];
  const mouth     = [12, 16, 26];

  const c = portal.c;
  const r = portal.r;
  const h = scale > 0.7 ? 2 : 1;
  // Solid stone arch surround with crisp snow lintel (no dark half-block band!)
  for (let dc = -2; dc <= 2; dc++) {
    cv.put(c + dc, r - h - 1, FULL, Math.abs(dc) === 2 ? stoneMid : snowCap);
    cv.put(c + dc, r - h, FULL, Math.abs(dc) === 2 ? stoneDark : stoneMid);
  }
  for (let dr = 0; dr <= h; dr++) {
    cv.put(c - 2, r - dr, FULL, stoneDark);
    cv.put(c + 2, r - dr, FULL, stoneDark);
    for (let dc = -1; dc <= 1; dc++) {
      cv.put(c + dc, r - dr, FULL, mouth);
    }
  }
}

function drawSwitchbackTiers(cv) {
  const timberDark  = [56, 36, 22];
  const timberMid   = [84, 52, 32];
  const timberLit   = [110, 70, 44];
  const railSteel   = [36, 44, 62];
  const railGlint   = [130, 148, 174];
  const ledgeShadow = [58, 72, 102];

  // Draw from top tier down to lower tier
  for (let idx = TIERS.length - 1; idx >= 0; idx--) {
    const tr = TIERS[idx];
    const minC = Math.min(tr.x0, tr.x1);
    const maxC = Math.max(tr.x0, tr.x1);
    const [tLeft, tRight] = tr.trestleCols;
    const pilingStep = idx === 1 ? 4 : 5;

    for (let c = Math.floor(minC); c <= Math.ceil(maxC); c++) {
      const u = clamp((c - tr.x0) / (tr.x1 - tr.x0));
      const pt = tierPoint(idx, u);
      const rDeck = Math.round(pt.y);

      const onTrestle = c >= tLeft && c <= tRight;
      if (onTrestle) {
        const isPiling = ((c - tLeft) % pilingStep) === 0;
        const drop = idx === 1
          ? Math.round(tr.pilingDrop * (0.55 + 0.55 * Math.sin(((c - tLeft) / (tRight - tLeft)) * Math.PI)))
          : tr.pilingDrop;

        if (isPiling) {
          for (let d = 1; d <= drop; d++) {
            cv.put(c, rDeck + d, FULL, d % 2 === 0 ? timberDark : timberMid);
          }
        } else {
          // Solid subtle cross-brace timber beams across tall ravine spans
          if (idx === 1 && drop >= 4) {
            cv.put(c, rDeck + 3, FULL, timberDark);
          }
        }
        // Heavy dark-walnut timber deck girder directly beneath the steel rail
        cv.put(c, rDeck + 1, FULL, c % 2 === 0 ? timberLit : timberMid);
      } else {
        // Rock-cut snow shelf under track approaches
        cv.put(c, rDeck + 1, FULL, ledgeShadow);
      }

      // Crisp dark charcoal-steel rail deck with subtle moonlit tie glint
      cv.put(c, rDeck, FULL, c % 3 === 0 ? railGlint : railSteel);
    }

    drawTunnelPortal(cv, tr.startPortal, tr.scale);
    drawTunnelPortal(cv, tr.endPortal, tr.scale);
  }
}

// ----------------- Layer 5: Perspective-Scaled Narrow-Gauge Steam Train -----
function drawSteamTrain(cv, t) {
  const st = trainState(t);
  if (!st) return;

  const tr = TIERS[st.tier];
  const dir = st.dir;         // +1 right, -1 left

  // Clip strictly inside the active tier's tunnel portals so the train emerges
  // cleanly from one stone portal and disappears cleanly into the next.
  const minVisC = Math.min(tr.x0, tr.x1) - 1;
  const maxVisC = Math.max(tr.x0, tr.x1) + 1;
  const visible = (c) => c >= minVisC && c <= maxVisC;

  const spanX = Math.abs(tr.x1 - tr.x0);
  const putTrain = (alongCols, upRows, rgb) => {
    const sAt = st.s + (alongCols / spanX);
    const pt = tierPoint(st.tier, sAt);
    const col = Math.round(pt.x);
    const row = Math.round(pt.y) - upRows;
    if (!visible(col)) return;
    cv.put(col, row, FULL, rgb);
  };

  // High-contrast narrow-gauge palette
  const boiler     = [30, 34, 46];
  const boilerHi   = [68, 76, 96];
  const brass      = [240, 192, 78];
  const crimson    = [196, 44, 50];
  const crimsonDk  = [142, 28, 36];
  const coachRoof  = [226, 236, 250];
  const winGlow    = [255, 224, 122];
  const headLamp   = [255, 250, 214];
  const tailGlow   = [255, 76, 68];

  // 1) Warm sweeping headlamp light cone ahead of the locomotive nose
  const coneLen = st.tier === 0 ? 9 : st.tier === 1 ? 7 : 5;
  for (let d = 1; d <= coneLen; d++) {
    const sAt = st.s + (d / spanX);
    const pt = tierPoint(st.tier, sAt);
    const col = Math.round(pt.x);
    const rBase = Math.round(pt.y);
    if (!visible(col)) continue;
    const falloff = (1 - d / (coneLen + 1)) * (st.tier === 2 ? 0.58 : 0.74);
    for (const dr of [0, -1]) {
      const cur = cv.getRgb(col, rBase + dr);
      const boost = dr === 0 ? falloff : falloff * 0.45;
      cv.put(col, rBase + dr, FULL, mix(cur, [255, 232, 152], boost));
    }
  }

  // 2) Billowing bright ivory steam puffs rising from the smokestack (all FULL █!)
  const stackOffset = st.tier === 0 ? -1.5 : st.tier === 1 ? -1.2 : -0.8;
  const puffCount = st.tier === 0 ? 9 : st.tier === 1 ? 7 : 6;
  for (let p = 0; p < puffCount; p++) {
    const age = ((t * 2.8 + p / puffCount) % 1);
    const trail = stackOffset - age * (st.tier === 0 ? 11.5 : st.tier === 1 ? 9.5 : 7.5);
    const lift = 1.8 + age * (st.tier === 0 ? 4.4 : 3.6) + 0.35 * Math.sin(age * 9 + p);
    const sAt = st.s + (trail / spanX);
    const pt = tierPoint(st.tier, sAt);
    const pc = Math.round(pt.x);
    const pr = Math.round(pt.y - lift);
    if (!visible(pc) || pr < 1) continue;
    const alpha = (1 - age) * (st.tier === 2 ? 0.80 : 0.88);
    const puffRgb = mix(cv.getRgb(pc, pr), [242, 248, 255], clamp(alpha));
    cv.put(pc, pr, FULL, puffRgb);
    if (st.tier === 0 && age > 0.16 && age < 0.74 && visible(pc - dir)) {
      const puffRgb2 = mix(cv.getRgb(pc - dir, pr), [230, 240, 252], clamp(alpha * 0.65));
      cv.put(pc - dir, pr, FULL, puffRgb2);
    }
  }

  // 3) Locomotive + 2 clearly separated passenger coaches scaled per tier
  if (st.tier === 0) {
    // --- TIER 1 (Largest foreground scale, ~22 cols) ---
    putTrain(0, 1, headLamp);
    putTrain(0, 0, brass);
    for (let k = -1; k >= -4; k--) {
      putTrain(k, 0, k % 2 === 0 ? boilerHi : boiler);
      putTrain(k, 1, k === -2 ? brass : boiler);
    }
    putTrain(-1, 2, boiler);
    putTrain(-1, 3, brass);             // tall brass-topped smokestack
    putTrain(-3, 2, brass);             // brass steam dome
    for (let k = -5; k >= -7; k--) {
      putTrain(k, 0, crimsonDk);
      putTrain(k, 1, k === -6 ? winGlow : crimson);
      putTrain(k, 2, coachRoof);
    }
    for (let k = -8; k >= -10; k--) {
      putTrain(k, 0, boiler);
      putTrain(k, 1, k === -9 ? boilerHi : boiler);
    }
    // 1-col coupler gap at -11, Coach 1 (-12..-16)
    for (let k = -12; k >= -16; k--) {
      putTrain(k, 0, k % 2 === 0 ? brass : crimsonDk);
      putTrain(k, 1, (k === -13 || k === -15) ? winGlow : crimson);
      putTrain(k, 2, coachRoof);
    }
    // 1-col coupler gap at -17, Coach 2 (-18..-22) with red tail lantern
    for (let k = -18; k >= -22; k--) {
      putTrain(k, 0, k % 2 === 0 ? brass : crimsonDk);
      putTrain(k, 1, (k === -19 || k === -21) ? winGlow : crimson);
      putTrain(k, 2, coachRoof);
    }
    putTrain(-22, 0, tailGlow);
  } else if (st.tier === 1) {
    // --- TIER 2 (Medium ravine scale, ~16 cols) ---
    putTrain(0, 1, headLamp);
    putTrain(0, 0, brass);
    for (let k = -1; k >= -3; k--) {
      putTrain(k, 0, k === -2 ? brass : boiler);
      putTrain(k, 1, boiler);
    }
    putTrain(-1, 2, brass);             // smokestack
    for (let k = -4; k >= -5; k--) {
      putTrain(k, 0, crimsonDk);
      putTrain(k, 1, k === -4 ? winGlow : crimson);
      putTrain(k, 2, coachRoof);
    }
    // Gap at -6, Coach 1 (-7..-10)
    for (let k = -7; k >= -10; k--) {
      putTrain(k, 0, k === -8 ? brass : crimsonDk);
      putTrain(k, 1, (k === -8 || k === -9) ? winGlow : crimson);
      putTrain(k, 2, coachRoof);
    }
    // Gap at -11, Coach 2 (-12..-15)
    for (let k = -12; k >= -15; k--) {
      putTrain(k, 0, k === -13 ? brass : crimsonDk);
      putTrain(k, 1, (k === -13 || k === -14) ? winGlow : crimson);
      putTrain(k, 2, coachRoof);
    }
    putTrain(-15, 0, tailGlow);
  } else {
    // --- TIER 3 (Compact distant high-pass scale, ~12 cols) ---
    putTrain(0, 0, headLamp);
    putTrain(-1, 0, boiler);
    putTrain(-1, 1, brass);
    putTrain(-2, 0, crimson);
    putTrain(-3, 0, winGlow);
    // Gap at -4, Coach 1 (-5..-7)
    putTrain(-5, 0, crimson);
    putTrain(-6, 0, winGlow);
    putTrain(-7, 0, crimsonDk);
    putTrain(-6, 1, coachRoof);
    // Gap at -8, Coach 2 (-9..-11)
    putTrain(-9, 0, crimson);
    putTrain(-10, 0, winGlow);
    putTrain(-11, 0, tailGlow);
    putTrain(-10, 1, coachRoof);
  }
}

// ---------- Layer 6: Silverton Victorian Mountain Town & Main Street --------
function drawVictorianTown(cv, t) {
  const streetBase = [180, 198, 224];
  const streetDeep = [132, 154, 186];
  const snowWhite  = [224, 236, 250];
  const winOff     = [34, 46, 70];
  const winOn      = [255, 214, 104];
  const winCore    = [255, 238, 166];

  // Snow-covered Main Street valley floor (rows 55..59)
  for (let row = 55; row < H; row++) {
    const k = (row - 55) / 4;
    for (let col = 0; col < W; col++) {
      const drift = 0.5 + 0.5 * Math.sin(col * 0.24 + row * 0.9);
      let rgb = mix(streetBase, streetDeep, k * 0.55 + drift * 0.18);
      if (row === 57) rgb = mix(rgb, [104, 126, 162], 0.26);
      cv.put(col, row, FULL, rgb);
    }
  }

  // Draw the 6 distinct Victorian mountain buildings (all solid FULL █ blocks!)
  for (const b of BUILDINGS) {
    const warm = buildingWarmth(b, t);
    const wallRgb = mix(
      [Math.round(b.wall[0] * 0.55), Math.round(b.wall[1] * 0.58), Math.round(b.wall[2] * 0.68)],
      b.wall,
      0.35 + 0.65 * warm
    );
    const trimRgb = mix(
      [Math.round(b.trim[0] * 0.55), Math.round(b.trim[1] * 0.58), Math.round(b.trim[2] * 0.68)],
      b.trim,
      0.35 + 0.65 * warm
    );
    const left = b.left;
    const right = b.left + b.width - 1;
    const mid = (left + right) * 0.5;

    // Anchored brick chimney + curling smoke when awake
    if (b.chimney) {
      cv.put(b.chimney.c, b.chimney.r, FULL, [88, 56, 50]);
      cv.put(b.chimney.c, b.chimney.r + 1, FULL, [76, 48, 44]);
      if (warm > 0.08) {
        for (let p = 0; p < 5; p++) {
          const age = ((t * 0.85 + p * 0.20 + b.left * 0.07) % 1);
          const sc = Math.round(b.chimney.c + age * 2.2 + 0.5 * Math.sin(age * 6 + t));
          const sr = Math.round(b.chimney.r - 1 - age * 3.8);
          const alpha = (1 - age) * warm * 0.52;
          cv.put(sc, sr, FULL, mix(cv.getRgb(sc, sr), [230, 240, 250], alpha));
        }
      }
    }

    // Main wall body & crisp snow-capped roofline
    if (b.style === "gable") {
      const gableH = 3;
      for (let row = b.roofRow; row <= b.baseRow; row++) {
        const dy = row - b.roofRow;
        if (dy < gableH) {
          const inset = Math.round((gableH - 1 - dy) * (b.width * 0.19));
          for (let col = left + inset; col <= right - inset; col++) {
            const isRoofEdge = col === left + inset || col === right - inset || dy === 0;
            cv.put(col, row, FULL, isRoofEdge ? b.roof : wallRgb);
          }
        } else {
          for (let col = left; col <= right; col++) {
            const isTrim = dy === gableH || col === left || col === right;
            cv.put(col, row, FULL, isTrim ? trimRgb : wallRgb);
          }
        }
      }
    } else if (b.style === "depot") {
      for (let col = left - 1; col <= right + 1; col++) {
        cv.put(col, b.roofRow + 1, FULL, b.roof);
      }
      for (let row = b.roofRow + 2; row <= b.baseRow; row++) {
        for (let col = left; col <= right; col++) {
          const isTrim = row === b.roofRow + 2 || row === b.baseRow || col === left || col === right;
          cv.put(col, row, FULL, isTrim ? trimRgb : wallRgb);
        }
      }
    } else {
      for (let col = left; col <= right; col++) {
        cv.put(col, b.roofRow, FULL, b.roof);
        cv.put(col, b.roofRow + 1, FULL, trimRgb);
      }
      for (let row = b.roofRow + 2; row <= b.baseRow; row++) {
        for (let col = left; col <= right; col++) {
          const isTrim = row === b.roofRow + 2 || col === left || col === right;
          cv.put(col, row, FULL, isTrim ? trimRgb : wallRgb);
        }
      }
    }

    // Crisp amber windows
    const wRgb = mix(winOff, warm > 0.7 ? winCore : winOn, warm);
    for (const [wc, wr] of b.windows) {
      cv.put(wc, wr, FULL, wRgb);
      if (b.width >= 9 && wc + 1 < right) {
        cv.put(wc + 1, wr, FULL, mix(winOff, winOn, warm * 0.92));
      }
    }

    // Warm golden light spill onto snowy Main Street directly below awake buildings
    if (warm > 0.05) {
      for (let col = left; col <= right; col++) {
        const centerFade = 1 - Math.abs(col - mid) / (b.width * 0.65);
        const spill = warm * clamp(centerFade) * 0.36;
        for (const sr of [55, 56]) {
          const s = sr === 55 ? spill : spill * 0.48;
          cv.put(col, sr, FULL, mix(cv.getRgb(col, sr), [255, 208, 112], s));
        }
      }
    }

    // Soft solid snowbank edging along building foundation (no dark stripes!)
    cv.put(left, b.baseRow, FULL, snowWhite);
    cv.put(right, b.baseRow, FULL, snowWhite);
  }

  // Victorian iron streetlamps with warm glowing lanterns & snow pools
  for (const lamp of STREETLAMPS) {
    const lw = lampWarmth(lamp, t);
    cv.put(lamp.c, lamp.r + 1, FULL, [42, 48, 62]);
    cv.put(lamp.c, lamp.r, FULL, [52, 60, 76]);
    const headRgb = mix([84, 96, 116], [255, 232, 136], lw);
    cv.put(lamp.c, lamp.r - 1, FULL, headRgb);

    if (lw > 0.05) {
      for (let dc = -3; dc <= 3; dc++) {
        const dist = Math.abs(dc);
        const glow = lw * Math.exp(-(dist * dist) / 4.2) * 0.44;
        for (const dr of [1, 2]) {
          const row = lamp.r + dr;
          if (row >= H) continue;
          cv.put(lamp.c + dc, row, FULL, mix(cv.getRgb(lamp.c + dc, row), [255, 214, 118], glow * (dr === 1 ? 1 : 0.6)));
        }
      }
    }
  }
}

// ------------------------- Layer 7: Periodic Valley Snowfall ----------------
function drawSnowfall(cv, t) {
  const u = ((t % LOOP) + LOOP) / LOOP;
  const boost = snowDriftBoost(t);
  for (const f of FLAKES) {
    const x = ((f.x0 + f.driftCycles * W * u + Math.sin(u * Math.PI * 2 * f.swayFreq + f.phase) * f.swayAmp) % W + W) % W;
    const y = ((f.y0 + f.fallCycles * H * u) % H + H) % H;
    const c = Math.floor(x);
    const r = Math.floor(y);
    if (c < 0 || c >= W || r < 0 || r >= H) continue;

    const cur = cv.getRgb(c, r);
    const bri = clamp(f.bright * (0.72 + 0.28 * boost));
    const inNightSky = r < Math.floor(Math.min(PEAK_Y[c], FAR_Y[c]));

    if (inNightSky) {
      // Strictly in the dark midnight sky: crisp * / · flake over BACKGROUND
      const flakeCol = mix([146, 178, 224], [246, 250, 255], bri);
      cv.put(c, r, f.sparkle ? STAR : DOT, flakeCol);
    } else {
      // Over mountains, tunnels, trestles, snow & town: brighten the solid █ cell
      const code = cv.getCode(c, r);
      cv.put(c, r, code, mix(cur, [246, 251, 255], clamp(bri * 0.40)));
    }
  }
}

// ----------------------------------------- Frame encoder (68 x 60 x 5 B) ----
export function image(frameIndex) {
  const t = frameIndex / FPS;
  const aur = auroraIntensity(t);
  const cv = makeCanvas();

  drawSkyAndAurora(cv, t, aur);
  drawMountainsAndSlope(cv, t, aur);

  // Draw distant & mid mountainside spruces behind the trestles
  for (const sp of SPRUCES) {
    if (sp.baseR < 45) drawSpruce(cv, sp);
  }

  drawSwitchbackTiers(cv);
  drawSteamTrain(cv, t);
  drawVictorianTown(cv, t);

  // Foreground framing spruces flanking Silverton Main Street
  for (const sp of SPRUCES) {
    if (sp.baseR >= 45) drawSpruce(cv, sp);
  }

  drawSnowfall(cv, t);

  const buf = Buffer.allocUnsafe(W * H * 5);
  for (let i = 0; i < W * H; i++) {
    const off = i * 5;
    buf.writeUInt16LE(cv.ch[i], off);
    buf[off + 2] = cv.r[i];
    buf[off + 3] = cv.g[i];
    buf[off + 4] = cv.b[i];
  }
  return buf;
}
