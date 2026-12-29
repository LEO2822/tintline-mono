// Generate local tables from the pinned upstream grammars. Keep their tokenizers
// and highlighting definitions paired with the generated term numbers.
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { buildParserFile } from "@lezer/generator";

const destination = resolve(".work/grammars");
// All additions reuse the original grammar's terms. TypeArgList checks the
// TypeScript dialect. Python template strings have the same shape as f-strings.
const additions = {
  javascript: [
    ["![\\n]*", "![\\n\\r\\u2028\\u2029]*", 2],
    ['JSXEscape { "{" "..."? expression "}" }', 'JSXEscape { "{" ("..."? expression)? "}" }'],
    ["jsxElementName jsxAttribute*", "jsxElementName TypeArgList? jsxAttribute*", 2],
    ['kw<"catch"> ("(" pattern ")"', 'kw<"catch"> ("(" pattern TypeAnnotation? ")"'],
    ['ExportGroup {\n  "{" commaSep<', 'ExportGroup {\n  "{" commaSep<tskw<"type">? '],
    ["patternForAssign Optional?", 'patternForAssign (Optional | LogicOp<"!">)?'],
    ['(Label ":")? type | "..." type', '(Label ":")? type Optional? | "..." type'],
  ],
  python: [
    ["$[fF]", "$[fFtT]", 3],
    ['kw<"yield"> (kw<"from"> test | commaSep<test | "*" expression>)', "$&?"],
    ['VariableName "=" pattern }> ")"', 'VariableName "=" pattern }>? ")"'],
    [
      'commaSep<pattern> "]" | "(" commaSep<pattern> ")"',
      'commaSep<pattern>? "]" | "(" commaSep<pattern>? ")"',
    ],
    [
      '(VariableName | LiteralPattern) ":" pattern> "}"',
      '(VariableName | LiteralPattern) ":" pattern>? "}"',
    ],
    [
      '("*" | "**") VariableName |\n  VariableName TypeDef?',
      '(("*" | "**") VariableName | VariableName TypeDef?) ("=" "*"? test)?',
    ],
  ],
};
const notices = new Map();
for (const name of ["common", "highlight", "javascript", "lr", "python", "rust"]) {
  const entry = fileURLToPath(import.meta.resolve(`@lezer/${name}`));
  const root = resolve(dirname(entry), "..");
  const notice = readFileSync(join(root, "LICENSE"), "utf8").trim();
  const group = notices.get(notice) ?? [];
  group.push(`@lezer/${name}`);
  notices.set(notice, group);
  if (!Object.hasOwn(additions, name)) continue;

  const src = join(root, "src");
  let grammar = readFileSync(join(src, `${name}.grammar`), "utf8");
  for (const [before, after, expected = 1] of additions[name]) {
    if (grammar.split(before).length !== expected + 1)
      throw new Error(`Review the ${name} grammar at ${before}`);
    grammar = grammar.replaceAll(before, after);
  }
  const { parser, terms } = buildParserFile(grammar);
  const out = join(destination, name);
  mkdirSync(out, { recursive: true });
  for (const file of ["tokens.js", "highlight.js"]) copyFileSync(join(src, file), join(out, file));
  writeFileSync(join(out, "parser.js"), parser);
  writeFileSync(join(out, "parser.terms.js"), terms);
}
writeFileSync(
  join(destination, "notices.txt"),
  [...notices].map(([text, names]) => `${names.join(", ")}\n\n${text}\n`).join("\n"),
);
