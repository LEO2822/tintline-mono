import { expect, test } from "bun:test";
import { profiles, regions } from "../web/scan.js";

const cases = (await Bun.file(new URL("regions.jsonl", import.meta.url)).text())
  .trim()
  .split("\n")
  .map((line) => JSON.parse(line));
for (const [index, [language, ...parts]] of cases.entries()) {
  test(`case ${index + 1} | ${language}`, () => {
    let text = "";
    const expected = [];
    for (const part of parts) {
      if (typeof part === "string") text += part;
      else {
        const [[role, body]] = Object.entries(part);
        expected.push([text.length, text.length + body.length, role]);
        text += body;
      }
    }
    expect(regions(text, language)).toEqual(expected);
  });
}

test("only named languages can select a grammar", () => {
  for (const name of ["", "constructor", "__proto__", "unknown"])
    expect(() => regions("text", name)).toThrow(RangeError);
});

test("suspended scans retain every stack and full-document offset", () => {
  const fixtures = cases.map(([language, ...parts]) => [
    language,
    parts.map((v) => (typeof v === "string" ? v : Object.values(v)[0])).join(""),
  ]);
  fixtures.push(
    ["javascript", `if ((x)) { a /= \`hi \${v ? \`\${x/y}\` : /[/*]/g}\`; }\n/a/.test(x)`],
    ["typescript", "const view = <a>Don’t</a\n >; /* 🦀\n*/"],
    ["javascript", `${"#!/bin/js\n".repeat(10)}x / y /\nreturn /[\\/]/;`],
    ["sql", "select $abc$ one\ntwo $abc$, E'\\'' /* nested /* note */ s */;"],
  );
  for (const [language, text] of fixtures) {
    const expected = regions(text, language);
    for (const size of [1, 3, 13, 100]) {
      const task = { until: size };
      const found = [];
      do {
        found.push(...regions(text, language, Infinity, false, task));
        if (task.resume) {
          expect(task.resume[0]).toBeGreaterThanOrEqual(task.until);
          task.until = task.resume[0] + size;
        }
      } while (task.resume);
      expect(found).toEqual(expected);
    }
  }
});

test("large nesting does not require recursion", () => {
  const source = `${"/*".repeat(5000)}return${"*/".repeat(5000)}`;
  expect(regions(source, "rust")).toEqual([[0, source.length, "comment"]]);
  const nested = `${"`${".repeat(10000)}value${"}`".repeat(10000)}`;
  const tokens = regions(nested, "javascript");
  expect(tokens.length).toBe(20000);
  expect(tokens.at(-1)[1]).toBe(nested.length);
});

test("long expressions stop at the right character without dropping text", () => {
  for (const ending of ["\n", "\r", "\r\n", "\u2028", "\u2029"]) {
    for (const token of [
      `/a${"a".repeat(524_280)}/dgv`,
      `/[${"/".repeat(524_280)}\\`,
      `/a${"\\/".repeat(262_140)}/u`,
      `/a${"[]".repeat(262_140)}/i`,
    ]) {
      const next = token.length + ending.length + 1;
      expect(regions(`${token}${ending};/ok/`, "javascript")).toEqual([
        [0, token.length, "string"],
        [next, next + 4, "string"],
      ]);
    }
  }
  const comment = `//${"\\\t\n".repeat(100_000)}end`;
  expect(regions(`${comment}\nint i;`, "cpp")).toEqual([[0, comment.length, "comment"]]);
});

test("the editor interval limit leaves published examples unrestricted", () => {
  for (const text of ['"é"', `\`start \${name}\``, "/token/"]) {
    const source = `${text};\n`.repeat(33);
    const all = regions(source, "javascript");
    expect(regions(source, "javascript", all.length)).toEqual(all);
    expect(regions(source, "javascript", all.length - 1)).toBeNull();
  }
});

test("the delimiter scan agrees after a late change of context", () => {
  const prefix = 'say("/*"); // a slash /\\n\n/* 開\n end */\n'.repeat(200);
  for (const suffix of ["", "if (x) /[/*]/.test(a);", "a / b", `\`a \${\`\${b}\`}\``, "</p>"]) {
    const text = prefix + suffix;
    expect(regions(text, "typescript")).toEqual(regions(text, "typescript", Infinity, true));
  }
});

test("incomplete text always makes progress and produces disjoint intervals", () => {
  const alphabet = Array.from("a ₹ 🦀 b¹ 123\\'/`*{}$\n\t#-");
  let seed = 73;
  for (const language of Object.keys(profiles)) {
    for (let j = 0; j < 200; j++) {
      let text = "";
      for (let i = 0; i < 100; i++) {
        seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
        text += alphabet[seed % alphabet.length];
      }
      let last = 0;
      for (const [start, end] of regions(text, language)) {
        if (start < last || end <= start || end > text.length)
          throw new Error(`Bad range for ${text}`);
        last = end;
      }
    }
  }
});
