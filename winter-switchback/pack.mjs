// Winter Switchback: build winter-switchback.rwl.
//
//   node winter-switchback/pack.mjs
//
// Needs Node.js 20.15 or newer and nothing from npm. Writes a deterministic,
// byte-for-byte reproducible winter-switchback.rwl beside this file.

import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { crc32, deflateRawSync } from "node:zlib";
import { FPS, FRAMES, LOOP } from "./score.mjs";
import { BACKGROUND, H, W, image } from "./scene.mjs";
import { render } from "./sound.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const SOURCES = ["scene.mjs", "score.mjs", "sound.mjs", "pack.mjs"];

// --------------------------------------------------------- the ZIP format ----
const DOS_TIME = 0;
const DOS_DATE = ((2026 - 1980) << 9) | (1 << 5) | 1;      // 1 January 2026

function zip(entries) {
  const parts = [];
  const directory = [];
  let offset = 0;
  for (const [name, data] of entries) {
    const nameBytes = Buffer.from(name, "utf8");
    const packed = deflateRawSync(data, { level: 9 });
    const crc = crc32(data);

    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    local.writeUInt16LE(20, 4);
    local.writeUInt16LE(0x0800, 6);
    local.writeUInt16LE(8, 8);
    local.writeUInt16LE(DOS_TIME, 10);
    local.writeUInt16LE(DOS_DATE, 12);
    local.writeUInt32LE(crc, 14);
    local.writeUInt32LE(packed.length, 18);
    local.writeUInt32LE(data.length, 22);
    local.writeUInt16LE(nameBytes.length, 26);
    local.writeUInt16LE(0, 28);
    parts.push(local, nameBytes, packed);

    const central = Buffer.alloc(46);
    central.writeUInt32LE(0x02014b50, 0);
    central.writeUInt16LE(20, 4);
    central.writeUInt16LE(20, 6);
    central.writeUInt16LE(0x0800, 8);
    central.writeUInt16LE(8, 10);
    central.writeUInt16LE(DOS_TIME, 12);
    central.writeUInt16LE(DOS_DATE, 14);
    central.writeUInt32LE(crc, 16);
    central.writeUInt32LE(packed.length, 20);
    central.writeUInt32LE(data.length, 24);
    central.writeUInt16LE(nameBytes.length, 28);
    central.writeUInt32LE(offset, 42);
    directory.push(central, nameBytes);

    offset += local.length + nameBytes.length + packed.length;
  }
  const size = directory.reduce((sum, b) => sum + b.length, 0);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(entries.length, 8);
  end.writeUInt16LE(entries.length, 10);
  end.writeUInt32LE(size, 12);
  end.writeUInt32LE(offset, 16);
  return Buffer.concat([...parts, ...directory, end]);
}

// ------------------------------------------------------------ Follow cues ----
function cue(seconds, file, first, last) {
  const lines = readFileSync(join(HERE, file), "utf8").split("\n");
  const find = (phrase, from = 0) => {
    const i = lines.findIndex((line, n) => n >= from && line.includes(phrase));
    if (i < 0) throw new Error(`"${phrase}" not found in ${file}`);
    return i + 1;
  };
  const marker = { frame: Math.round(seconds * FPS), file: `source/${file}`, line: find(first) };
  if (last) marker.endLine = find(last, marker.line - 1);
  return marker;
}

const MARKERS = [
  cue(0.0,  "scene.mjs", "function peakRow",            "return clamp(blended"),
  cue(3.0,  "scene.mjs", "function drawMountainsAndSlope", "ravineMask"),
  cue(6.0,  "score.mjs", "export const BUILDINGS = [",  "timber_cabin"),
  cue(8.5,  "scene.mjs", "function drawVictorianTown",  "cv.put(wc, wr, FULL"),
  cue(11.0, "sound.mjs", "function celestaNote",        "return out;"),
  cue(13.0, "score.mjs", "export const TIERS = [",      "endPortal:   { c: 55"),
  cue(15.5, "scene.mjs", "function drawSwitchbackTiers", "drawTunnelPortal(cv, tr.endPortal"),
  cue(17.5, "scene.mjs", "function drawSteamTrain",     "TIER 1 (Largest foreground scale"),
  cue(20.0, "sound.mjs", "function railClack",          "return out;"),
  cue(22.0, "scene.mjs", "TIER 2 (Medium ravine scale", "putTrain(-15, 0, tailGlow)"),
  cue(24.5, "sound.mjs", "function steamWhistle",       "return out;"),
  cue(27.0, "scene.mjs", "TIER 3 (Compact distant high-pass", "putTrain(-10, 1, coachRoof)"),
  cue(29.5, "scene.mjs", "function drawSkyAndAurora",   "rgb = mix(rgb, aurCol"),
  cue(32.5, "sound.mjs", "function addAuroraPad",       "right[idx] += sr * g"),
  cue(35.5, "sound.mjs", "function circularReverb",     "return [outL, outR]"),
  cue(38.5, "scene.mjs", "function drawSnowfall",       "cv.put(c, r, code, mix"),
];

const outPath = process.argv[2] ? process.argv[2] : join(HERE, "winter-switchback.rwl");
const licenseCandidates = [
  join(HERE, "..", "LICENSE"),
  join(HERE, "LICENSE"),
  "/workspace/lab-clockwork-snowglobe/LICENSE",
  "/workspace/lab-clockwork-snowglobe/rariware-lab/LICENSE",
];
const licensePath = licenseCandidates.find((p) => existsSync(p));
if (!licensePath) throw new Error("LICENSE file not found");

const manifest = {
  version: 1,
  title: "Winter Switchback",
  cols: W,
  rows: H,
  fps: FPS,
  frames: FRAMES,
  background: "#" + BACKGROUND.map((v) => v.toString(16).padStart(2, "0")).join(""),
  sources: SOURCES.map((f) => `source/${f}`),
  markers: MARKERS,
  audio: "audio.pcm",
};

const frames = Buffer.concat(Array.from({ length: FRAMES }, (_, n) => image(n)));
const audio = render();
const entries = [
  ["manifest.json", Buffer.from(JSON.stringify(manifest, null, 1), "utf8")],
  ["frames.bin", frames],
  ["audio.pcm", audio],
  ...SOURCES.map((f) => [`source/${f}`, readFileSync(join(HERE, f))]),
  ["LICENSE.txt", readFileSync(licensePath)],
];

const archive = zip(entries);
writeFileSync(outPath, archive);
console.log(
  `${outPath}: ${FRAMES} frames at ${FPS} fps, ${LOOP.toFixed(1)} s, ${W}x${H} cells, ${(archive.length / (1024 * 1024)).toFixed(2)} MiB`
);
