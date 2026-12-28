import { deepStrictEqual, ok } from "node:assert/strict";
import { ScanIndex } from "../web/incremental.js";
import { lineStarts, model } from "../web/view.js";

const samples = 41;
const language = "javascript";

function stats(values) {
  values.sort((a, b) => a - b);
  return {
    median_ms: Number(values[(values.length - 1) / 2].toFixed(3)),
    p95_ms: Number(values[Math.ceil(0.95 * values.length) - 1].toFixed(3)),
  };
}

function measure(lines, position) {
  const row = "let n = x / 2;\n";
  const first =
    position === "start" ? 0 : position === "middle" ? Math.floor(lines / 2) : lines - 4;
  const prefix = row.repeat(first);
  const suffix = row.repeat(lines - first - 4);
  const versions = ["a", "ab"].map((name) => `${prefix}/*\n${name}\n*/\n${suffix}return n;`);
  let previous = new ScanIndex(versions[0], language);
  previous.advance(versions[0].length);
  const full = [],
    changed = [],
    scanned = [];
  for (let i = 1; i <= samples + 6; i++) {
    const text = versions[i % 2];
    const t0 = performance.now();
    const reference = model(text, language);
    const t1 = performance.now();
    const starts = lineStarts(text);
    const index = new ScanIndex(text, language, previous);
    index.advance(text.length);
    const t2 = performance.now();
    ok(starts.length === lines && index.scanned <= 8192);
    deepStrictEqual(starts, reference.starts);
    deepStrictEqual(index.between(0, text.length), reference.ranges);
    if (i > 6) {
      full.push(t1 - t0);
      changed.push(t2 - t1);
      scanned.push(index.scanned);
    }
    previous = index;
  }
  return {
    lines,
    position,
    characters: versions[0].length,
    max_rescanned: Math.max(...scanned),
    complete: stats(full),
    incremental: stats(changed),
  };
}

const measurements = [];
for (const n of [1000, 10000, 25000])
  for (const position of ["start", "middle", "end"]) measurements.push(measure(n, position));
console.log(
  JSON.stringify({ bun: process.versions.bun, samples, language, measurements }, null, 2),
);
