import { expect, test } from "bun:test";
import { lineStarts, model, visible } from "../web/view.js";

test("line positions use textarea offsets, including final blank lines", () => {
  expect(lineStarts("🪐\nabc\n\n")).toEqual([0, 3, 7, 8]);
  expect(lineStarts("x".repeat(8192))).toEqual([0]);
  expect(lineStarts("x".repeat(8193))).toBeNull();
  expect(lineStarts("\n".repeat(24999))).toHaveLength(25000);
  expect(lineStarts("\n".repeat(25000))).toBeNull();
  expect(lineStarts("code\n\u202e")).toBeNull();
});

test("only activate the extra layer when it can help", () => {
  for (const source of [
    "",
    "const x = 3;",
    'let x = "ok";\n// return',
    "/*\na אב\n*/",
    "/*\n\u202e\n*/",
    "/*\n\u2028\n*/",
    "/*\n\u2029\n*/",
    `/*\n${"x".repeat(8193)}`,
    `/*\n${"\n".repeat(25000)}`,
    `/*\n${"text ".repeat(105000)}`,
    `${'"é" '.repeat(1000)}\n`.repeat(26),
  ]) {
    expect(model(source, "javascript")).toBeNull();
  }
});

test("slicing any viewport preserves the source and each region", () => {
  const source = '\nreturn `one\n\n🦀\nend`; /* next\none */ value = "café";\n';
  const rows = source.split("\n");
  const doc = model(source, "javascript");
  for (let a = 0; a < rows.length; a++) {
    for (let b = a + 1; b <= rows.length; b++) {
      const runs = visible(doc, a, b);
      expect(runs.map(([part]) => part).join("")).toBe(rows.slice(a, b).join("\n"));
      let i = doc.starts[a];
      for (const [part, role] of runs) {
        for (let n = 0; n < part.length; n++, i++)
          expect(role).toBe(doc.ranges.find(([s, e]) => s <= i && i < e)?.[2]);
      }
    }
  }
});

test("jump into the middle of a very long comment", () => {
  const doc = model(`return 1; /*\n${"line\n".repeat(20000)}*/ return 2;`, "cpp");
  expect(visible(doc, 10000, 10002)).toEqual([["line\nline", "comment"]]);
  expect(visible(doc, 20001, 20002)).toEqual([["*/", "comment"], [" return 2;"]]);
});

test("limit DOM work on dense and very wide views", () => {
  const dense = model('"é" '.repeat(1200), "json");
  expect(visible(dense, 0, 1)).toBeNull();
  const wide = model(`/*\n${(`${"x".repeat(8000)}\n`).repeat(10)}*/`, "c");
  expect(visible(wide, 0, 12)).toBeNull();
});
