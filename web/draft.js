import { regions } from "./scan.js";

export const editLimit = 16_384;
export const rangeLimit = 1000;

// Keep the precise colors of completed lines above an edit. A change inside
// a quoted block must repaint that whole block, including its opening line.
function prefix(text, language, before, protectedRuns) {
  if (before?.language !== language) return 0;
  let i = 0;
  while (i < text.length && text[i] === before.text[i]) i++;
  const line = i && text.lastIndexOf("\n", i - 1) + 1;
  for (const [start, end] of protectedRuns) {
    if (start >= line) break;
    if (end > line) return start;
  }
  return line;
}

// This pass never enables export. It can color unfinished strings and comments
// even when there is no valid parse tree yet.
export function draft(text, language, words, before) {
  if (text.length > editLimit || /[\0\ud800-\udfff]/u.test(text)) return null;
  if (before?.language === language && before.text === text) return before.tokens;
  const lang = language === "jsx" ? "javascript" : language === "tsx" ? "typescript" : language;
  const script = lang === "javascript" || lang === "typescript";
  const runs = regions(text, lang, rangeLimit, true, { all: true, until: Infinity });
  if (!runs) return null;
  const start = prefix(text, language, before, runs);
  const tokens = start ? before.tokens.filter((token) => token[1] <= start) : [];
  const dictionary = words[lang];
  const word = /[\p{L}\p{M}\p{N}_$]+/gu;
  function code(from, to) {
    if (from >= to) return;
    const slice = text.slice(from, to);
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
    code(at, from);
    const template = script && role === "string" && (text[from] === "`" || text[from] === "}");
    const a = template && text[from] === "}" ? from + 1 : from;
    const b = template && text.endsWith("${", to) ? to - 2 : to;
    if (b > a) tokens.push([a, b, role]);
    if (tokens.length > rangeLimit) return null;
    at = to;
  }
  code(at, text.length);
  return tokens.length <= rangeLimit ? tokens : null;
}
