// Departures: build departures.rwl.
//
//   node departures/pack.mjs
//
// Needs Node.js 20.15 or newer and nothing from npm. Writes departures.rwl
// beside this file, replacing it if it exists, and writes nothing else.
//
// A .rwl file is a ZIP archive. Node can compress data but has no ZIP writer,
// so this file writes the ZIP format itself. It is simpler than it sounds.

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { crc32, deflateRawSync } from "node:zlib";
import { FPS, FRAMES, LOOP } from "./timetable.mjs";
import { BACKGROUND, H, MODULES, W, image } from "./board.mjs";
import { render } from "./sound.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const SOURCES = ["timetable.mjs", "board.mjs", "sound.mjs", "pack.mjs"];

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
  const find = (phrase) => {
    const i = lines.findIndex((line) => line.includes(phrase));
    if (i < 0) throw new Error(`"${phrase}" not found in ${file}`);
    return i + 1;
  };
  const marker = { frame, file: `source/${file}`, line: find(first) };
  if (last) marker.endLine = find(last);
  return marker;
}

const MARKERS = [
  cue(0, "board.mjs", "Each module carries a fixed ring", "export const STEP"),
  cue(40, "board.mjs", "A cascade: each row starts", "const delay"),
  cue(80, "sound.mjs", "One flap landing", "return wave;"),
  cue(111, "sound.mjs", "The chime: four bell notes", "const PHRASE"),
  cue(170, "board.mjs", "First half of each step", "return { ch: m.ring"),
  cue(240, "timetable.mjs", "The night's trains", "export const ROWS"),
  cue(300, "timetable.mjs", "What the whole board says", "return { clock, rows }"),
  cue(420, "sound.mjs", "A hall is mostly echoes", "place(shift + 3.7"),
  cue(435, "timetable.mjs", "Things that change while", "const FINAL_CALL"),
  cue(510, "board.mjs", "The floor reflects the board", "if (fade > 0)"),
  cue(600, "board.mjs", "The loop has to join up", "const jitter"),
  cue(690, "sound.mjs", "Room tone: the low rumble", "0.03 * room[(i"),
  cue(780, "pack.mjs", "A ZIP is a list of files", "function zip"),
  cue(840, "pack.mjs", "\"PK\\3\\4\"", "parts.push(local"),
];

const manifest = {
  version: 1,
  title: "Departures",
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
const target = join(HERE, "departures.rwl");
writeFileSync(target, zip(entries));
console.log(`wrote departures.rwl: ${MODULES.length} flap modules, ${LOOP} s at ${FPS} fps`);
