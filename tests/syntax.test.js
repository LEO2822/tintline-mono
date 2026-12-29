import { expect, test } from "bun:test";
import { inspect } from "../checks/lexical.js";
import { parseCode } from "../downloads/tintline-precision.mjs";

const literals = [
  "1_000n",
  "0o12",
  ".2e+4",
  "1.e2",
  "0X1f_FFn",
  "0B11",
  "0O777",
  String.raw`'/* \' */'`,
  '"// ... \\" 🚲"',
  "/[/*]/gi",
  "/foo\\/bar/du",
  "/[a\\]b]/u",
  "``",
  `\`a \${item + 5} // text\``,
  `\`line\n\${fn(\`t \${3}\`)}\``,
];

const scripts = [
  "const x = EXPR;",
  "if (test) { show(EXPR); }",
  "const x = [/*ok*/ EXPR, 'z'];",
  `const x = \`prefix \${EXPR} end\`;`,
  "function f() { return EXPR; }",
  "const fn = (x) => x ? EXPR : null;",
  "const x = 10 / 2 / 5; const ok = EXPR;",
];
const typed = ["const val = get<T>(EXPR);", "obj.call?.<string>(EXPR);"];
const tags = ["const el = <A x={EXPR} />;", "const el = <UI.B>/* raw */{EXPR}</UI.B>;"];

test("import types accept options without swallowing the next statement", () => {
  for (const mode of ["typescript", "tsx"]) {
    for (const prefix of ["", "typeof "]) {
      for (const attr of ['type: "json"', '"resolution-mode": "import"']) {
        const src = `type A = ${prefix}import("m", {with:{${attr}}}).default;\nlet i = 42;`;
        const { expected, actual } = inspect("a.ts", mode, src);
        expect(expected).not.toBeNull();
        expect(actual).toEqual(expected);
      }
      for (const incomplete of ['"pkg", {with: {', '"pkg").', '"pkg", 1)']) {
        expect(() => parseCode(`type T = ${prefix}import(${incomplete}`, mode)).toThrow(
          SyntaxError,
        );
      }
    }
  }
});

for (const [language, wrappers] of [
  ["javascript", scripts],
  ["typescript", [...scripts, ...typed]],
  ["jsx", [...scripts, ...tags]],
  ["tsx", [...scripts, ...typed, ...tags, "const el = <Card<Data> x={EXPR} />;"]],
]) {
  test(`${language} comments, numbers and string boundaries match the reference parser`, () => {
    for (const end of ["\n", "\r\n", "\u2028", "\u2029"]) {
      for (const wrap of wrappers) {
        for (const expr of literals) {
          const source = `// before${end}${wrap.replace("EXPR", () => expr)} /* after */`;
          const result = inspect("test", language, source);
          expect(result.expected, source).not.toBeNull();
          expect(result.language).toBe(language);
          expect(result.actual, source).toBe(result.expected);
        }
      }
    }
  });
}

test("unfinished literals cannot be exported as complete code", () => {
  for (const source of ["const re = /alpha", "v=/abc[/]", `const t = \`x \${}\`;`])
    expect(() => parseCode(source, "javascript")).toThrow(SyntaxError);
  for (const end of ["\n", "\r\n", "\r", "\u2028", "\u2029"]) {
    for (const raw of ["/x?Y/", "/[a?b]/", "/a\\?b/"])
      expect(() => parseCode(`v=${raw.replace("?", end)};`, "javascript")).toThrow(SyntaxError);
  }
  for (const language of ["python", "javascript"]) {
    for (const end of ["\n", "\r", "\r\n"]) {
      for (const quote of ["'", '"']) {
        const broken = `x = ${quote}part${end}y = 1`;
        expect(() => parseCode(broken, language)).toThrow(SyntaxError);
        const text = `${quote}a\\${end}b${quote}`;
        expect(parseCode(text, language)).toEqual([[0, text.length, "string"]]);
        const raw = `r${text}`;
        expect(parseCode(raw, "python")).toEqual([[0, raw.length, "string"]]);
      }
    }
  }
});

test("JSX open and close tags match, including fragments and member names", () => {
  for (const source of ["<a></b>", "<A></a>", "<X.A></X.B>", "<></div>", "<A></>"])
    expect(() => parseCode(source, "tsx")).toThrow(SyntaxError);
  for (const source of ["<A.B></A.B>", "<><a>x</a></>", "<a:b></a:b>", "<Row<T>></Row>"])
    expect(() => parseCode(source, "tsx")).not.toThrow();
});
