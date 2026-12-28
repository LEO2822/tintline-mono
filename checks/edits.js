import { deepStrictEqual } from "node:assert/strict";
import { ScanIndex } from "../web/incremental.js";
import { profiles, regions } from "../web/scan.js";

const tokens = [
  "a",
  "'",
  " ",
  "\n",
  " /[/*]/",
  "*/",
  "\t",
  "case ",
  "}",
  "{",
  "12345",
  "🌈",
  "😀",
  "🪐",
  "\u0301",
  "〇",
  "<",
  ">",
  "<tag>",
  "</tag",
  ">",
  "\\",
  "\\\n",
  "r###",
  "##",
  '"',
  "'",
  '"""',
  "'\"'",
  "/*",
  "--",
  "//",
  "`",
  "$",
  "{",
  "$tag$",
  "L",
  "0x12'3",
  "E'",
  "return",
  "x.y",
  " / 2",
  "(",
  ")",
  "value",
  "}",
  "x\n",
  "?.",
  "repeat".repeat(90),
  "</div\n    >",
];
let seed = 3;
function random(n) {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed % n;
}

function snippet(n) {
  return Array.from({ length: n }, () => tokens[random(tokens.length)]).join("");
}

for (const language of Object.keys(profiles)) {
  let text = snippet(1200);
  let index;
  let verified = 0;
  for (let edit = 0; edit < 3300; edit++) {
    if (text.length > 31000 || text.length < 5000) text = snippet(900);
    const start = random(text.length);
    const cut = random(edit % 7 === 0 ? 1200 : 14);
    text = text.slice(0, start) + snippet(random(6)) + text.slice(start + cut);
    index = new ScanIndex(text, language, index);
    index.advance(text.length, () => random(6) === 0);
    // Leave some scans unfinished and edit again, as happens during rapid typing.
    if (edit % 11 === 0) continue;
    index.advance(text.length);
    deepStrictEqual(
      index.between(0, text.length),
      regions(text, language),
      `${language} edit ${edit} at position ${start}, seed ${seed}`,
    );
    verified++;
  }
  console.log(`${language}: ${verified} edits agreed with a complete scan.`);
}
