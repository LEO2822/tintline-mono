import { expect, test } from "bun:test";
import { ScanIndex } from "../web/incremental.js";
import { profiles, regions } from "../web/scan.js";

function verify(text, lang, prior) {
  const index = new ScanIndex(text, lang, prior);
  index.advance(text.length);
  const actual = index.between(0, text.length);
  const reference = regions(text, lang, 25000);
  expect(actual).toEqual(reference);
  return index;
}

test("reuse the prefix and suffix for a small edit in each language", () => {
  for (const lang of Object.keys(profiles)) {
    const row = lang === "python" ? 'a = """value"""\n' : 'call("é");\n';
    const text = row.repeat(10000);
    const before = verify(text, lang);
    const edit = row.length * 5000 + 1;
    const after = verify(`${text.slice(0, edit)}longer${text.slice(edit)}`, lang, before);
    expect(after.scanned).toBeLessThan(8200);
    expect(after.scanned).toBeGreaterThan(0);
    const undo = verify(text, lang, after);
    expect(undo.scanned).toBeLessThan(8200);
    expect(before.between(0, text.length)).toEqual(undo.between(0, text.length));
  }
});

test("restart around multiline constructs, recovery, and edited lookahead", () => {
  const padding = "value = read(42);\n".repeat(400);
  for (const [lang, open, close] of [
    ["c", "// splice\\", ""],
    ["cpp", 'R"tag(', ')tag"'],
    ["go", "`", "`"],
    ["rust", 'r###"', '"###'],
    ["rust", "/* /*", "*/ */"],
    ["sql", "$body$", "$body$"],
    ["mysql", "'can\\'t", "'"],
    ["mysql", "`table", "`"],
    ["python", '"""', '"""'],
    ["json", '"', '"'],
    ["javascript", "if ((test)) {", "}/[/*]/.test(value)"],
    ["typescript", `\`head \${`, "}tail`"],
    ["javascript", "<span>hello</span", ">;"],
  ]) {
    const middle = lang === "javascript" && open.startsWith("<") ? " \n".repeat(3200) : padding;
    const start = `${padding + open}\n${middle}`;
    const end = `${close}\n${padding}`;
    let old = verify(start + end, lang);
    old = verify(`${start}x${end}`, lang, old);
    old = verify(padding + middle + end, lang, old);
    old = verify(start + end, lang, old);
    verify(start + end, "json", old);
  }
});

test("bounded steps and cancellation never expose unread or stale text", () => {
  const text = "const r = /[/*]/;\n".repeat(9000);
  const index = new ScanIndex(text, "typescript");
  index.advance(text.length, () => true);
  expect(index.end).toBeGreaterThan(0);
  expect(index.end).toBeLessThan(2200);
  expect(index.between(0, text.length)).toBeNull();
  const changed = verify(
    `${text.slice(0, 6800)}/*\nnext\n*/\n${text.slice(7000)}`,
    "typescript",
    index,
  );
  index.advance(text.length);
  expect(changed.between(0, changed.end)).toEqual(regions(changed.text, "typescript"));
  expect(index.between(0, index.end)).toEqual(regions(text, "typescript"));
  const deep = `${"(".repeat(18000)}x${")".repeat(18000)}\n${text}`;
  const prior = verify(deep, "javascript");
  verify(`${deep.slice(0, 13000)}x${deep.slice(13000)}`, "javascript", prior);
  const dense = verify('"é" '.repeat(25001), "json");
  verify('"é" '.repeat(24000), "json", dense);
});

test("edits before long JSX whitespace invalidate the closing slash", () => {
  const gap = "\n  ".repeat(1800);
  const suffix = `>${gap}/>/; /* a\nb */\n${"item();\n".repeat(600)}`;
  const expression = verify(`x =${suffix}`, "typescript");
  const component = verify(`<List<T${suffix}`, "typescript", expression);
  verify(`x =${suffix}`, "typescript", component);
});

test("seeded replacements and partial scans match a complete scan", () => {
  let seed = 848;
  const random = (n) => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed % n;
  };
  const pieces = [
    "",
    " ",
    "\n",
    "x",
    "/*",
    "*/",
    "\\",
    "'",
    '"',
    '"""',
    "//",
    "\t",
    "é",
    "🦀",
    "return ",
    "fn",
    "{",
    "}",
    "`",
    "$",
    "/",
    "a! /b",
    "((",
    ")",
    "0xAB'CD",
    "$tag$",
    "#",
    "r##",
    "<b>",
    "</p\n >",
  ];
  for (const lang of Object.keys(profiles)) {
    let text = 'x = read("é"); // test\n'.repeat(380);
    let index = verify(text, lang);
    for (let n = 0; n < 140; n++) {
      const from = random(text.length + 1);
      const to = Math.min(text.length, from + random(17));
      const addition = pieces[random(pieces.length)];
      text = text.slice(0, from) + addition + text.slice(to);
      index = new ScanIndex(text, lang, index);
      if (n % 9 === 0) {
        index.advance(text.length, () => true);
        continue;
      }
      while (index.end < text.length) index.advance(text.length, () => random(3) === 0);
      const expected = regions(text, lang);
      expect(index.between(0, text.length)).toEqual(expected);
      const end = Math.min(text.length, from + 100);
      expect(index.between(from, end)).toEqual(expected.filter(([a, b]) => a < end && b > from));
    }
  }
});
