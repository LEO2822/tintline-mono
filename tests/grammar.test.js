import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { parser as js } from "../.work/grammars/javascript/parser.js";
import { parser as python } from "../.work/grammars/python/parser.js";

const ts = js.configure({ dialect: "ts", strict: true });
const tsx = js.configure({ dialect: "ts jsx", strict: true });

test("typed component tags stop at the correct closing angle", () => {
  for (const source of [
    "const v = <List<T> />; let n = 2;",
    "const v = <UI.List<Map<K, V>> title='ok'>Hi</UI.List>;",
    "const v = <Grid<{ x: string }> rows={[]} />;",
    "const v = <View<Promise<string>>>{f(1)}</View>;",
  ]) {
    expect(tsx.parse(source).toString()).toContain("TypeArgList");
  }
  expect(() => js.configure({ dialect: "jsx", strict: true }).parse("<List<T> />")).toThrow();
  expect(ts.parse("const n = <number>x;").toString()).toContain("PrefixCast");
});

test("TypeScript declarations, typed catches and optional tuple members", () => {
  for (const source of [
    "let result!: ReadonlyArray<number>;",
    "try { run() } catch (e: unknown) { log(e) }",
    "export { default as run, type Config, type Flag as F } from './mod';",
    "type Row = [string, Map<K, V>?, ...boolean[]];",
    "type X<T> = T extends U ? [T?] : [boolean];",
  ]) {
    expect(ts.parse(source).length).toBe(source.length);
  }
});

test("large shorthand object exports stay expressions", () => {
  const names = Array.from({ length: 50 }, (_, i) => `item${i}`).join(", ");
  expect(ts.parse(`export default {${names}};`).toString()).toContain("ObjectExpression");
});

test("a new statement may start with ! after an omitted semicolon", () => {
  for (const parser of [js.configure({ strict: true }), ts, tsx]) {
    for (const end of ["\n", "\r", "\r\n", "\u2028", "\u2029"]) {
      const tree = parser.parse(`run()${end}!skip && show()`);
      expect(tree.toString().match(/ExpressionStatement/g)).toHaveLength(2);
    }
    expect(parser.parse("x != a && y !== b").toString()).toContain("CompareOp");
  }
  expect(ts.parse("x!.check()").toString()).toContain("PostfixExpression");
  expect(() => js.configure({ strict: true }).parse("x!.check()")).toThrow();
});

test("modern Python strings, type defaults, empty patterns and bare yield", () => {
  const py = python.configure({ strict: true });
  for (const prefix of ["t", "T", "rt", "Tr", "tR", "RT", "f", "Fr"]) {
    const tree = py.parse(`a = ${prefix}"Hi {obj['x']!r}"`);
    expect(tree.toString()).toContain("FormatReplacement");
  }
  for (const source of [
    "def wait():\n    yield\n    yield from seq",
    "def f[T: int = bool](x: T): pass",
    "type Pair[T = str] = tuple[T, T]",
    "match x:\n    case A() | [] | {} | (): pass",
  ]) {
    expect(py.parse(source).length).toBe(source.length);
  }
});

test("every bundled grammar and runtime has its notice", () => {
  const notices = readFileSync(".work/grammars/notices.txt", "utf8");
  for (const name of ["common", "highlight", "javascript", "lr", "python", "rust"]) {
    const entry = import.meta.resolve(`@lezer/${name}`);
    expect(notices).toContain(`@lezer/${name}`);
    expect(notices).toContain(readFileSync(new URL("../LICENSE", entry), "utf8").trim());
  }
});
