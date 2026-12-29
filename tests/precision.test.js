import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import * as shipped from "../downloads/tintline-precision.mjs";
import { parseCode } from "../web/parse.js";
import { renderTokens } from "../web/render.js";

const cases = readFileSync(new URL("precision.jsonl", import.meta.url), "utf8")
  .trim()
  .split("\n");
for (const [i, line] of cases.entries()) {
  const [language, ...parts] = JSON.parse(line);
  const source = parts
    .map((part) => (typeof part === "string" ? part : Object.values(part)[0]))
    .join("");
  test(`precision ${i + 1} ${language} ${JSON.stringify(source)}`, () => {
    const tokens = parseCode(source, language);
    const exported = shipped.parseCode(source, language);
    expect(exported).toEqual(tokens);
    expect(shipped.renderTokens(source, exported)).toBe(renderTokens(source, tokens));
    const actual = Array(source.length).fill("plain");
    for (const [a, b, role] of tokens) actual.fill(role, a, b);
    let index = 0;
    for (const part of parts) {
      if (typeof part === "string") index += part.length;
      else {
        const [[role, text]] = Object.entries(part);
        expect(text.length).toBeGreaterThan(0);
        const end = index + text.length;
        expect([...new Set(actual.slice(index, end))], text).toEqual([role]);
        index = end;
      }
    }
  });
}
