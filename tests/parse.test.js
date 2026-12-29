import { expect, test } from "bun:test";
import { MAX_SOURCE, MAX_TOKENS, parseCode } from "../web/parse.js";
import { renderTokens } from "../web/render.js";

test("a nested expression exits and resumes the right string", () => {
  const source = `const x = \`start \${f(\`hi \${x + 2}\`)} end\`;`;
  expect(parseCode(source, "javascript").map(([a, b, r]) => [source.slice(a, b), r])).toEqual([
    ["const", "keyword"],
    ["`start ", "string"],
    ["f", "call"],
    ["`hi ", "string"],
    ["2", "number"],
    ["`", "string"],
    [" end`", "string"],
  ]);
});

test("failed parses discard the entire result", () => {
  for (const [source, language] of [
    ["if (", "javascript"],
    ["x = ", "python"],
    ["fn f() {{", "rust"],
    ["<Button title=", "tsx"],
    ["type T = ", "typescript"],
    ["</", "jsx"],
  ])
    expect(() => parseCode(source, language)).toThrow(SyntaxError);
  for (const lang of ["constructor", "__proto__", "", ["tsx"], null]) {
    expect(() => parseCode("a", lang)).toThrow(TypeError);
  }
  expect(() => parseCode(1, "javascript")).toThrow(TypeError);
  for (const input of ["\0", "\ud800", "'\udc00'"])
    expect(() => parseCode(input, "javascript")).toThrow("characters");
});

test("limits apply before returning any markup", () => {
  const parse = (source) => parseCode(source, "javascript", 2000);
  expect(parse("//".padEnd(MAX_SOURCE, "a"))).toEqual([[0, MAX_SOURCE, "comment"]]);
  expect(() => parse(" ".repeat(MAX_SOURCE + 1))).toThrow("size");
  expect(() => parse("({".repeat(10_000))).toThrow("complexity");
  expect(() => parse(`${"a.".repeat(300)}b`)).toThrow("complexity");
  expect(parse("1;".repeat(MAX_TOKENS))).toHaveLength(MAX_TOKENS);
  expect(() => parse("1;".repeat(MAX_TOKENS + 1))).toThrow("tokens");
  for (const budget of [0, -1, 1e-12, NaN, Infinity])
    expect(() => parseCode("1;".repeat(500), "javascript", budget)).toThrow("time");
});

test("renderer offsets survive astral characters, CRLF and markup", () => {
  const text = 'const a = "🌱";\r\n/*</code><script>*/\r\nconst 𝒙 = 5n;';
  const tokens = parseCode(text, "javascript");
  expect(tokens.at(-1)).toEqual([text.indexOf("5n"), text.indexOf("5n") + 2, "number"]);
  expect(renderTokens(text, tokens)).toContain("/*&lt;/code&gt;&lt;script&gt;*/");
});
