import { readFileSync } from "node:fs";
import { parseCode, renderTokens } from "../downloads/tintline-precision.mjs";
import { draft, rangeLimit } from "../web/draft.js";

// The test provides the production vocabulary on stdin. Keep incomplete edits
// in the draft scanner and validate their offsets with the shipped renderer.
const words = JSON.parse(readFileSync(0, "utf8"));
const examples = readFileSync("tests/precision.jsonl", "utf8").trim().split("\n");
const edits = [
  '"',
  "$",
  "a",
  "7",
  "🌱",
  "\n",
  "\n/*",
  "*/",
  "a\nb",
  "foo",
  "",
  "",
  "",
  "\u0301",
  "\\",
  "\t",
  "/",
  "**",
  "#[",
  "@",
  "${",
  "}",
  "`",
  "'''",
  "👩🏽‍🏫",
  "日本語",
  "//",
  '"https://example.org/',
  "\n#",
  '"""',
];
let seed = 334670;
function pick(n) {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed % n;
}

let count = 0;
for (const line of examples) {
  const [language, ...parts] = JSON.parse(line);
  const text = parts.map((p) => (typeof p === "string" ? p : Object.values(p)[0])).join("");
  const before = { language, text, tokens: parseCode(text, language) };
  const original = JSON.stringify(before.tokens);
  for (let i = 0; i < 512; i++) {
    const from = pick(text.length + 1);
    const to = Math.min(text.length, from + pick(9));
    // Skip selections that bisect a surrogate pair.
    if (/[\udc00-\udfff]/.test(text[from]) || /[\udc00-\udfff]/.test(text[to])) continue;
    const source = text.slice(0, from) + edits[pick(edits.length)] + text.slice(to);
    try {
      const tokens = draft(source, language, words, before);
      if (!tokens || tokens.length > rangeLimit) throw Error("Unexpected draft limit");
      renderTokens(source, tokens);
    } catch (cause) {
      throw Error(JSON.stringify({ language, text, from, to, source }), { cause });
    }
    count++;
  }
  if (JSON.stringify(before.tokens) !== original) throw Error("Draft changed the previous parse");
}
console.log(count);
