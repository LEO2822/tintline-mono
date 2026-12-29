import { expect, test } from "bun:test";
import { inspect } from "../checks/lexical.js";

test("the independent reference counts code points and checks lexical boundaries", () => {
  const { expected, actual } = inspect("example.js", "javascript", '/*🌱*/ "abc"; 23n');
  expect(expected).toBe("CCCCC-SSSSS--NNN");
  expect(actual).toBe(expected);
  const jsx = inspect("view.js", "javascript", "const el = <em>42 // x</em>;");
  expect(jsx.language).toBe("jsx");
  expect(jsx.expected).toMatch(/^-+$/);
  expect(jsx.actual).toBe(jsx.expected);
});

test("typed values, regexes and literal text agree with the independent parser", () => {
  for (const [language, input] of [
    ["javascript", `const s = \`A \${ /ab/i.test(x) ? "x" : 42 } B\`;`],
    ["typescript", "const r = <string>t + '2'; // note\r\nlet a=2;"],
    ["jsx", "const v = <p>Don't // color this {x / 3}</p>;"],
    ["tsx", "const v = <List<Item> size={2} label='a' />;"],
  ]) {
    const result = inspect("example", language, input);
    expect(result.expected).not.toBeNull();
    expect(result.actual).toBe(result.expected);
  }
});
