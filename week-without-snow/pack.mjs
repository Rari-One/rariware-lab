// The Week Without Snow: build week-without-snow.rwl.
//
//   node week-without-snow/pack.mjs
//
// Needs Node.js 20.15 or newer and nothing from npm. Writes
// week-without-snow.rwl beside this file, replacing it if it exists, and
// writes nothing else. The ZIP writer is the same one Departures explains.

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { crc32, deflateRawSync } from "node:zlib";
import { FPS, FRAMES } from "./seasons.mjs";
import { BACKGROUND, H, W, image } from "./mesa.mjs";
import { render } from "./sound.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const SOURCES = ["seasons.mjs", "mesa.mjs", "sound.mjs", "pack.mjs"];

// --------------------------------------------------------- the ZIP format ----
// A ZIP is a list of files, each with a small header in front, followed by a
// directory at the end that lists them all again with where each one starts.
// Every number is little-endian. Each file records a CRC-32 checksum of its
// contents, its sizes, and how it was compressed (8 means deflate).
// The date is fixed, so the same input always makes the same bytes. ZIP dates
// are in MS-DOS format: years since 1980, month and day packed into 16 bits.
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
    local.writeUInt32LE(0x04034b50, 0);   // "PK\3\4": a file starts here
    local.writeUInt16LE(20, 4);           // version needed to extract: 2.0
    local.writeUInt16LE(0x0800, 6);       // flags: names are UTF-8
    local.writeUInt16LE(8, 8);            // compression: deflate
    local.writeUInt16LE(DOS_TIME, 10);
    local.writeUInt16LE(DOS_DATE, 12);
    local.writeUInt32LE(crc, 14);
    local.writeUInt32LE(packed.length, 18);
    local.writeUInt32LE(data.length, 22);
    local.writeUInt16LE(nameBytes.length, 26);
    local.writeUInt16LE(0, 28);           // no extra field
    parts.push(local, nameBytes, packed);

    const central = Buffer.alloc(46);
    central.writeUInt32LE(0x02014b50, 0); // "PK\1\2": a directory entry
    central.writeUInt16LE(20, 4);         // made by version 2.0
    central.writeUInt16LE(20, 6);
    central.writeUInt16LE(0x0800, 8);
    central.writeUInt16LE(8, 10);
    central.writeUInt16LE(DOS_TIME, 12);
    central.writeUInt16LE(DOS_DATE, 14);
    central.writeUInt32LE(crc, 16);
    central.writeUInt32LE(packed.length, 20);
    central.writeUInt32LE(data.length, 24);
    central.writeUInt16LE(nameBytes.length, 28);
    // Extra field, comment, disk number and attributes stay zero.
    central.writeUInt32LE(offset, 42);    // where this file's header starts
    directory.push(central, nameBytes);

    offset += local.length + nameBytes.length + packed.length;
  }
  const size = directory.reduce((sum, b) => sum + b.length, 0);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);       // "PK\5\6": end of the directory
  end.writeUInt16LE(entries.length, 8);
  end.writeUInt16LE(entries.length, 10);
  end.writeUInt32LE(size, 12);
  end.writeUInt32LE(offset, 16);          // where the directory starts
  return Buffer.concat([...parts, ...directory, end]);
}

// ------------------------------------------------------------ the package ----
// Follow markers, found by searching the source for a phrase rather than by
// line number, so they still point at the right place after an edit.
function cue(frame, file, first, last) {
  const lines = readFileSync(join(HERE, file), "utf8").split("\n");
  // Search from a given line on, so the end of a range is found after its start.
  const find = (phrase, from = 0) => {
    const i = lines.findIndex((line, n) => n >= from && line.includes(phrase));
    if (i < 0) throw new Error(`"${phrase}" not found in ${file}`);
    return i + 1;
  };
  const marker = { frame, file: `source/${file}`, line: find(first) };
  if (last) marker.endLine = find(last, marker.line - 1);
  return marker;
}

const MARKERS = [
  cue(0, "seasons.mjs", "How much of the ground is under snow", "return 1 - ease"),
  cue(60, "mesa.mjs", "Spruce. Most of a tree", "put(c, r, \" \", BACKGROUND)"),
  cue(150, "sound.mjs", "Wind and rustling leaves", "bed[ch][i] = air"),
  cue(240, "mesa.mjs", "The melt takes the snow in patches", "continue;"),
  cue(300, "sound.mjs", "Meltwater dripping", "if (melting && rnd()"),
  cue(390, "seasons.mjs", "How far the corn lilies have grown", "return ease(12"),
  cue(420, "mesa.mjs", "Corn lilies: as they grow", "else put(c, r, \"█\", shade(tone"),
  cue(480, "sound.mjs", "A mountain chickadee", "place(realTime(s), song"),
  cue(560, "seasons.mjs", "The photograph.", "return (t - HOLD) * PACE"),
  cue(585, "sound.mjs", "The shutter: two quick clicks", "place(SHUTTER + HOLD"),
  cue(630, "mesa.mjs", "Wind: a slow wave rolls", "const lift"),
  cue(700, "seasons.mjs", "From green (0) through gold", "return ease(21"),
  cue(760, "sound.mjs", "A chord for each season", "ease(22.5, 25, s) - ease(27, 30, s)"),
  cue(820, "mesa.mjs", "Falling snow. Each flake", "else if (ch === \"█\")"),
];

const manifest = {
  version: 1,
  title: "The Week Without Snow",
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
const entries = [
  ["manifest.json", Buffer.from(JSON.stringify(manifest), "utf8")],
  ...SOURCES.map((f) => [`source/${f}`, readFileSync(join(HERE, f))]),
  ["LICENSE.txt", readFileSync(join(HERE, "..", "LICENSE"))],
  ["audio.pcm", render()],
  ["frames.bin", frames],
];
writeFileSync(join(HERE, "week-without-snow.rwl"), zip(entries));
console.log("wrote week-without-snow.rwl");
