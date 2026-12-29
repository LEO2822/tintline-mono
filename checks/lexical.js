import { readFileSync } from "node:fs";
import { parse } from "@babel/parser";
import { parseCode, renderTokens } from "../downloads/tintline-precision.mjs";

const lexical = new Map([
  ["CommentBlock", "C"],
  ["CommentLine", "C"],
  ["#!...", "C"],
  ["regexp", "S"],
  ["template", "S"],
  ["`", "S"],
  ["string", "S"],
  ["num", "N"],
  ["bigint", "N"],
  ["decimal", "N"],
]);

// JavaScript offsets count UTF-16 units. The Python scorer counts code points.
function labels(text, regions) {
  const roles = new Array(text.length).fill("-");
  for (const [start, end, role] of regions) if (role) roles.fill(role, start, end);
  let i = 0;
  return Array.from(text, (c) => {
    const role = roles[i];
    i += c.length;
    return role;
  }).join("");
}

function reference(language, source, path) {
  const plugins = ["decorators-legacy", "importAttributes"];
  if (language === "typescript" || language === "tsx")
    plugins.push(["typescript", { dts: path.endsWith(".d.ts") }]);
  if (language === "jsx" || language === "tsx") plugins.push("jsx");
  const file = parse(source, { plugins, sourceType: "unambiguous", tokens: true });
  return labels(
    source,
    file.tokens.map(({ start, end, type }) => [start, end, lexical.get(type.label ?? type)]),
  );
}

const codes = { comment: "C", string: "S", number: "N" };

export function inspect(name, mode, text) {
  let language = mode;
  let expected = null;
  let actual = null;
  let reason = null;
  if (language !== "python" && language !== "rust") {
    // Some projects store JSX in .js files. Select using only the reference.
    for (const candidate of mode === "javascript" ? [mode, "jsx"] : [mode]) {
      try {
        expected = reference(candidate, text, name);
        language = candidate;
        break;
      } catch (err) {
        if (!(err instanceof SyntaxError)) throw err;
      }
    }
    if (expected === null) return { language, expected, actual, reason: "unscored" };
  }
  let tokens;
  try {
    tokens = parseCode(text, language);
  } catch (err) {
    if (!(err instanceof SyntaxError || err instanceof RangeError)) throw err;
    reason = err.message;
  }
  if (tokens) {
    renderTokens(text, tokens);
    actual = labels(
      text,
      tokens.map(([a, b, r]) => [a, b, codes[r]]),
    );
  }
  return { language, expected, actual, reason };
}

if (import.meta.main) {
  for (const line of readFileSync(0, "utf8").trimEnd().split("\n")) {
    console.log(JSON.stringify(inspect(...JSON.parse(line))));
  }
}
