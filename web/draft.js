import { regions } from "./scan.js";

export const editLimit = 16_384;
export const rangeLimit = 1000;

// Keep the precise colors of completed lines above an edit. A change inside
// a quoted block must repaint that whole block, including its opening line.
function prefix(text, first, protectedRuns) {
  const line = first && text.lastIndexOf("\n", first - 1) + 1;
  for (const [start, end] of protectedRuns) {
    if (start >= line) break;
    if (end > line) return start;
  }
  return line;
}

// A URL in JSX text is not a line comment. Mask only addresses after a tag
// and outside expression braces. Keep every UTF-16 offset unchanged.
function scanText(text, language) {
  if ((language !== "jsx" && language !== "tsx") || !text.includes("://")) return text;
  return text.replace(/>[^<>{}`*;]+/g, (body) =>
    body.replace(/\b(?:https?|wss?|ftp):\/\/[^\s$"'\\]*/gi, (url) => "x".repeat(url.length)),
  );
}

function protectedRanges(text, lang) {
  return regions(text, lang, rangeLimit, true, { all: true, until: Infinity });
}

// A word edit need not turn every later JSX tag or custom type into plain text.
// Reuse only complete lines after it, and only if both scans agree about every
// string and comment there. A delimiter change always gets a fresh scan.
function suffix(text, lang, before, first, runs) {
  const old = before.text;
  const delta = text.length - old.length;
  let i = text.length;
  while (i > first && i - delta > first && text[i - 1] === old[i - delta - 1]) i--;
  const structural = /[^\p{L}\p{N}_\t ]/u;
  if (structural.test(text.slice(first, i)) || structural.test(old.slice(first, i - delta)))
    return text.length;
  const stop = text.indexOf("\n", i) + 1;
  if (!stop || stop === text.length) return text.length;
  before.runs ??= protectedRanges(scanText(old, before.language), lang);
  const earlier = before.runs;
  if (!earlier) return text.length;
  let a = runs.length;
  let b = earlier.length;
  while (a && runs[a - 1][1] > stop) {
    const [from, to, kind] = runs[--a];
    if (!b || from < stop) return text.length;
    const [left, right, role] = earlier[--b];
    if (from !== left + delta || to !== right + delta || kind !== role) return text.length;
  }
  return b && earlier[b - 1][1] + delta > stop ? text.length : stop;
}

// This pass never enables export. It can color unfinished strings and comments
// even when there is no valid parse tree yet.
export function draft(text, language, words, before) {
  if (text.length > editLimit || /[\0\ud800-\udfff]/u.test(text)) return null;
  if (before?.language === language && before.text === text) return before.tokens;
  const lang = language === "jsx" ? "javascript" : language === "tsx" ? "typescript" : language;
  const script = lang === "javascript" || lang === "typescript";
  const scanned = scanText(text, language);
  const runs = protectedRanges(scanned, lang);
  if (!runs) return null;
  let start = 0;
  let stop = text.length;
  if (before?.language === language) {
    let first = 0;
    while (first < text.length && text[first] === before.text[first]) first++;
    start = prefix(text, first, runs);
    stop = suffix(text, lang, before, first, runs);
  }
  const tokens = start ? before.tokens.filter((token) => token[1] <= start) : [];
  const dictionary = words[lang];
  const word = /[\p{L}\p{M}\p{N}_$]+/gu;
  function code(from, to) {
    if (from >= to) return;
    const slice = scanned.slice(from, to);
    for (const match of slice.matchAll(word)) {
      const name = match[0];
      const a = from + match.index;
      const b = a + name.length;
      let role;
      if (/^\d/.test(name)) role = "number";
      else if (text[a - 1] !== "." && Object.hasOwn(dictionary, name)) role = dictionary[name];
      else if (text[b] === "(") role = "call";
      if (role) tokens.push([a, b, role]);
      if (tokens.length > rangeLimit) return;
    }
  }
  let at = start;
  for (const [from, to, role] of runs) {
    if (to <= start) continue;
    if (from >= stop) break;
    code(at, from);
    const template = script && role === "string" && (text[from] === "`" || text[from] === "}");
    const a = template && text[from] === "}" ? from + 1 : from;
    const b = template && text.endsWith("${", to) ? to - 2 : to;
    if (b > a) tokens.push([a, b, role]);
    if (tokens.length > rangeLimit) return null;
    at = to;
  }
  code(at, stop);
  if (stop < text.length) {
    const delta = text.length - before.text.length;
    for (const [a, b, role] of before.tokens) {
      if (a + delta >= stop) tokens.push([a + delta, b + delta, role]);
    }
  }
  return tokens.length <= rangeLimit ? tokens : null;
}
