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
    [
      '(Label ":")? type | "..." type',
      'Label ~tuple Optional? ":" type | type ~tuple Optional? | "..." (Label ":")? type',
    ],
    ['ParamList TypeAnnotation?) "=>"', 'ParamList (TypeAnnotation | TypePredicate)?) "=>"'],
    ['ParamList TypeAnnotation? "=>"', 'ParamList (TypeAnnotation | TypePredicate)? "=>"'],
    ['TypePredicate {\n  ":" (', 'TypePredicate { ":" predicateBody }\npredicateBody { ('],
    [
      'ParamTypeList "=>" type } |\n  NewSignature',
      'ParamTypeList "=>" (type | predicateBody) } |\n  NewSignature',
    ],
    [
      "ArrowFunction[@dynamicPrecedence=1] {\n    TypeParamList",
      "ArrowFunction[@dynamicPrecedence=1] {\n    async? TypeParamList",
    ],
    ['ckw<"from"> String', "$& importAttributes?", 3],
    ['ckw<"defer">? String semi', 'ckw<"defer">? String importAttributes? semi'],
    [
      "ImportGroup {",
      'importAttributes { kw<"with"> ObjectExpression { "{" commaSep<Property> "}" } }\n\nImportGroup {',
    ],
    [
      'kw<"import"> "(" expressionNoComma ")"',
      'kw<"import"> "(" expressionNoComma ("," expressionNoComma?)? ")"',
    ],
    [
      "ExportDeclaration {\n",
      '$&  Decorator+ kw<"export"> kw<"default">? ClassDeclaration |\n' +
        '  kw<"export"> ckw<"as"> tskw<"namespace"> VariableName semi |\n' +
        '  kw<"export"> kw<"import"> VariableDefinition "=" expression semi |\n',
    ],
    ["CallSignature { ParamTypeList", "CallSignature { TypeParamList? ParamTypeList"],
    [
      '@extend[@name=new]<word, "new"> ParamTypeList',
      '@extend[@name=new]<word, "new"> TypeParamList? ParamTypeList',
    ],
    ["classPropName\n  functionSignature", "classPropName Optional?\n  functionSignature"],
    // Avoid interpreting a long list of shorthand properties as an assignment.
    ["PatternProperty {", "PatternProperty[@dynamicPrecedence=-1] {"],
    [
      "(VariableName | MemberExpression | ArrayPattern | ObjectPattern) ~assign",
      "(VariableName | MemberExpression | ArrayPattern | ObjectPattern | ArrayExpression) ~assign",
    ],
    ['kw<"class"> VariableDefinition TypeParamList?\n  (', 'kw<"class"> classHeader\n  ('],
    [
      "\nClassDeclaration {\n",
      "\nclassHeader { VariableDefinition? TypeParamList? }\n\nClassDeclaration {\n",
    ],
    ["classItem { MethodDeclaration |", "classItem { IndexSignature semi | MethodDeclaration |"],
    ['("." PropertyDefinition)* Block\n', '("." PropertyDefinition)* (Block | semi)\n'],
    [
      'kw<"export"> Star (ckw<"as"> (VariableName | String))?',
      'kw<"export"> tskw<"type">? Star (ckw<"as"> (VariableName | String | kw<"default">))?',
    ],
    [
      'TypeofType { kw<"typeof"> typeofExpression }',
      'TypeofType { kw<"typeof"> (typeofExpression | ImportType { kw<"import"> "(" String ")" }) }',
    ],
    [
      'NewSignature { kw<"new"> ParamTypeList "=>" type }',
      'NewSignature { tskw<"abstract">? kw<"new"> TypeParamList? ParamTypeList "=>" type }',
    ],
    ["ImportDeclaration {\n", '$&  kw<"import"> VariableDefinition "=" expression semi |\n'],
    [
      "ClassDeclaration | expression semi)",
      "ClassDeclaration | InterfaceDeclaration | expression semi)",
    ],
    [
      '(kw<"in"> | tskw<"out"> | kw<"const">)',
      '(kw<"in"> tskw<"out">? | tskw<"out"> | kw<"const">)',
    ],
    [
      'InferredType { tskw<"infer"> TypeName }',
      'InferredType { tskw<"infer"> TypeName (!typePrefix kw<"extends"> type)? }',
    ],
  ],
  python: [
    ["$[fF]", "$[fFtT]", 3],
    ['("." @digit ("_" | @digit)*)? |', '("." (@digit ("_" | @digit)*)?)? |'],
    ['skw<"match"> "*"? expression MatchBody', 'skw<"match"> commaSep<"*"? expression> MatchBody'],
    [
      'withItem { test ~withItems (kw<"as"> VariableName)? }',
      'withItem { test ~withItems (kw<"as"> expression)? }',
    ],
    ["commaSep<testNamed | Slice>", 'commaSep<testNamed | Slice | "*" expression>'],
    ['TypeDef { ":" test }', 'TypeDef { ":" (test | "*" expression) }'],
    ["Decorator { At dottedName ArgList? newline }", "Decorator { At testNamed newline }"],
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
