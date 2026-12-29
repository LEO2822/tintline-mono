import { expect, test } from "bun:test";
import {
  MAX_SOURCE,
  MAX_TOKENS,
  parseCode,
  renderTokens,
} from "../downloads/tintline-precision.mjs";

const fragments = [
  "abc\n",
  "f(",
  "x.",
  "=;",
  "(/",
  "a+",
  "({",
  "/*",
  "<!--",
  "fn f(){}\n",
  "a=>",
  "foo:",
  "(a) => ",
  "a ? b : ",
  "type T= ",
  "/*not closed ",
  "<div>",
  "<T>",
  "!(0) && ",
  "1; ",
  "a = ",
  "1 + ",
  "class C{",
  "}{{",
  "a, ",
  "(()=>1) + ",
  "([)",
  "``",
  "`${",
  "[",
];

let seed = 267;
const alphabet = "012abc DEF='*/;()<>”$`# ?+-_\\\n";
const mixed = Array.from({ length: MAX_SOURCE }, () => {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return alphabet[seed % alphabet.length];
}).join("");

for (const language of ["javascript", "typescript", "jsx", "tsx", "python", "rust"]) {
  test(`${language} returns a complete result or a known fallback near the source limit`, () => {
    for (const part of [...fragments, mixed]) {
      const source = part.repeat(Math.floor(MAX_SOURCE / part.length));
      let tokens;
      try {
        tokens = parseCode(source, language);
      } catch (error) {
        // A runtime stack overflow is also a RangeError. Never count it as a controlled stop.
        if (error instanceof RangeError) {
          expect(["complexity", "time", "tokens"]).toContain(error.message);
        } else {
          expect(error).toBeInstanceOf(SyntaxError);
        }
        continue;
      }
      expect(tokens.length).toBeLessThanOrEqual(MAX_TOKENS);
      const body = renderTokens(source, tokens)
        .replace(/<[^>]+>/g, "")
        .replaceAll("&lt;", "<")
        .replaceAll("&gt;", ">")
        .replaceAll("&amp;", "&");
      expect(body).toEqual(source);
    }
    const line = language === "python" ? "#" : "//";
    const comment = line.padEnd(MAX_SOURCE, "a");
    expect(parseCode(comment, language, 2000)).toEqual([[0, MAX_SOURCE, "comment"]]);
  });
}
