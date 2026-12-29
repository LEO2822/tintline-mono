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
  expect(parse(`x${".a(0)".repeat(300)}`)).toHaveLength(600);
  expect(() => parse(`${"a.".repeat(1600)}b`)).toThrow("complexity");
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

test("Windows comments leave both newline units outside the token", () => {
  for (const language of ["javascript", "typescript", "jsx", "tsx", "rust", "python"]) {
    const comment = language === "python" ? "# 🌱" : "// 🌱";
    const code = language === "python" ? "x = 2" : "let x = 2;";
    const text = `${comment}\r\n\r\n${code}\r\n${comment}\r\n`;
    const tokens = parseCode(text, language);
    expect(tokens[0]).toEqual([0, comment.length, "comment"]);
    expect(tokens).toContainEqual([text.indexOf("2"), text.indexOf("2") + 1, "number"]);
    expect(renderTokens(text, tokens)).toBe(
      renderTokens(text.replaceAll("\r", ""), parseCode(text.replaceAll("\r", ""), language)),
    );
  }
});

test("script comments and hashbangs stop at every line terminator", () => {
  for (const end of ["\r", "\n", "\r\n", "\u2028", "\u2029"]) {
    const text = `#!/usr/bin/env node${end}// note${end}const x = 1;`;
    const parts = parseCode(text, "javascript").map(([a, b]) => text.slice(a, b));
    expect(parts).toEqual(["#!/usr/bin/env node", "// note", "const", "1"]);
  }
});
