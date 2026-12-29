// Generate local tables from the pinned upstream grammars. Keep their tokenizers
// and highlighting definitions paired with the generated term numbers.
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { buildParserFile } from "@lezer/generator";

const destination = resolve(".work/grammars");
// TypeArgList and the non-null assertion check the
// TypeScript dialect. Python template strings have the same shape as f-strings.
const additions = {
  javascript: [
    // The editor grammar accepts unfinished patterns while the user types.
    // A saved preview must close every pattern on the same line.
    [
      String.raw`RegExp[isolate] { "/" (![/\\\n[] | "\\" ![\n] | "[" (![\n\\\]] | "\\" ![\n])* "]")+ ("/" $[dgimsuvy]*)? }`,
      String.raw`RegExp[isolate] { "/" (![/\\\n\r\u2028\u2029[] | "\\" ![\n\r\u2028\u2029] | "[" (![\n\r\u2028\u2029\\\]] | "\\" ![\n\r\u2028\u2029])* "]")+ "/" $[dgimsuvy]* }`,
    ],
    [String.raw`('"' | "\n")`, `'"'`],
    [String.raw`("'" | "\n")`, `"'"`],
    [String.raw`stringContentSingle { ![\\\n'`, String.raw`stringContentSingle { ![\\\n\r'`],
    [String.raw`stringContentDouble { ![\\\n"`, String.raw`stringContentDouble { ![\\\n\r"`],
    ["| ![xu])", String.raw`| "\r\n" | ![xu])`],
    [
      "InterpolationStart expression? InterpolationEnd",
      "InterpolationStart expression InterpolationEnd",
    ],
    ["InterpolationStart type? InterpolationEnd", "InterpolationStart type InterpolationEnd"],
    ['"0x" (hex', '"0" $[xX] (hex'],
    ['"0b" $[01_]', '"0" $[bB] $[01_]'],
    ['"0o" $[0-7_]', '"0" $[oO] $[0-7_]'],
    ["else @right,", "$& doSemi @right,"],
    [
      'kw<"while"> ParenthesizedExpression semi',
      'kw<"while"> ParenthesizedExpression (!doSemi ";")?',
    ],
    [
      '(Star ckw<"as"> VariableDefinition | commaSep<VariableDefinition | ImportGroup>)',
      'commaSep<Star ckw<"as"> VariableDefinition | VariableDefinition | ImportGroup>',
    ],
    [
      'commaSep<PropertyName ("=" expressionNoComma)',
      'commaSep<(PropertyName | String) ("=" expressionNoComma)',
    ],
    [
      "expressionNoComma !call questionDot? ArgList",
      "expressionNoComma !call (questionDot TypeArgList?)? ArgList",
    ],
    [
      'PostfixExpression { expressionNoComma !postfix (incdec | LogicOp<"!">) }',
      "PostfixExpression { expressionNoComma !postfix incdec } | nonNullExpression",
    ],
    [
      "AssignmentExpression {",
      "nonNullExpression[@name=PostfixExpression] { expressionNoComma !postfix nonNull }\n\n$&",
    ],
    [
      "(VariableName | MemberExpression) !assign",
      "(VariableName | MemberExpression | ParenthesizedExpression | nonNullExpression) !assign",
    ],
    ["incdecPrefix[@name=ArithOp]", "$&\n nonNull[@name=LogicOp]"],
    ["![\\n]*", "![\\n\\r\\u2028\\u2029]*", 2],
    ['JSXEscape { "{" "..."? expression "}" }', 'JSXEscape { "{" ("..."? expression)? "}" }'],
    ["jsxElementName jsxAttribute*", "jsxElementName TypeArgList? jsxAttribute*", 2],
    ['kw<"catch"> ("(" pattern ")"', 'kw<"catch"> ("(" pattern TypeAnnotation? ")"'],
    ['ExportGroup {\n  "{" commaSep<', 'ExportGroup {\n  "{" commaSep<tskw<"type">? '],
    ["patternForAssign Optional?", 'patternForAssign (Optional | LogicOp<"!">)?'],
    [
      '(Label ":")? type | "..." type',
      'tupleLabel ~tuple Optional? ":" type | type ~tuple Optional? | "..." (tupleLabel ":")? type',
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
        '  kw<"export"> kw<"import"> tskw<"type">? VariableDefinition "=" expression semi |\n',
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
      "(VariableName | MemberExpression | ArrayPattern | ObjectPattern | ArrayExpression | ParenthesizedExpression | nonNullExpression) ~assign",
    ],
    ['kw<"class"> VariableDefinition TypeParamList?\n  (', 'kw<"class"> classHeader\n  ('],
    [
      "\nClassDeclaration {\n",
      "\nclassHeader { VariableDefinition? TypeParamList? }\n\nClassDeclaration {\n",
    ],
    [
      "classItem { MethodDeclaration |",
      "classItem { propModifier* IndexSignature semi | MethodDeclaration |",
    ],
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
      'kw<"import"> "(" String ")"',
      'kw<"import"> "(" String ("," ObjectExpression { "{" commaSep<Property> "}" } ","?)? ")"',
      2,
    ],
    // A qualified type can refer to a reserved name such as a default export.
    ['"." TypeName | noSemiType', '"." PropertyName | noSemiType'],
    [
      'NewSignature { kw<"new"> ParamTypeList "=>" type }',
      'NewSignature { tskw<"abstract">? kw<"new"> TypeParamList? ParamTypeList "=>" type }',
    ],
    [
      "ImportDeclaration {\n",
      '$&  kw<"import"> tskw<"type">? VariableDefinition "=" expression semi |\n',
    ],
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
  rust: [
    ["RangePattern {", 'RangePattern {\n    (literalPattern | path) ".." |'],
    ['"u{" hex+ "}"', '"u{" hex (hex | "_")* "}"'],
    // Like the script grammar, treat non-ASCII text as part of an identifier.
    // Keep Rust whitespace and the byte order mark as separate tokens.
    [
      "identBase { $[a-zA-Zα-ωΑ-Ωµ_] $[a-zA-Zα-ωΑ-Ωµ0-9_]* }",
      String.raw`identHead { $[a-zA-Z_] | ![\u{0}-\u{a0}\u{200e}\u{200f}\u{2028}\u{2029}\u{feff}] }
  identBase { identHead (identHead | $[0-9])* }`,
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
// The postfix non-null operator is only legal in TypeScript, on the same
// line as the preceding expression. A new line can start a negated call.
const tokenChanges = {
  python: [
    [
      "skipEscape(input, escaped)",
      "if (escaped == carriageReturn && input.next == newline) input.advance()\n          $&",
    ],
    ["peeked == backslash))", "peeked == backslash || isLineBreak(peeked)))"],
    [
      "input.advance(2)\n    } else if (input.next == quote",
      "input.advance(2)\n      if (peeked == carriageReturn && input.next == newline) input.advance()\n    } else if (input.next == quote",
    ],
    [
      `} else if (input.next == newline) {
      if (long) {
        input.advance()
      } else if (input.pos == start) {
        input.acceptToken(stringEnd)
        return
      }`,
      `} else if (isLineBreak(input.next)) {
      if (long) input.advance()`,
    ],
  ],
  rust: [
    ["const _b = 98,", "$& _c = 99,"],
    ["input.next == _b", "(input.next == _b || input.next == _c)", 2],
  ],
  javascript: [
    ["incdec, incdecPrefix,", "$& nonNull, Dialect_ts,"],
    [
      "if (next == plus || next == minus)",
      `if (next == 33 && input.peek(1) != 61 && !stack.context &&
      stack.dialectEnabled(Dialect_ts) && stack.canShift(nonNull)) {
    input.acceptToken(nonNull, 1)
  } else $&`,
    ],
  ],
};

function replaceRules(name, source, rules) {
  for (const [before, after, expected = 1] of rules) {
    if (source.split(before).length !== expected + 1)
      throw new Error(`Review ${name} at ${before}`);
    source = source.replaceAll(before, after);
  }
  return source;
}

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
  grammar = replaceRules(name, grammar, additions[name]);
  if (name === "javascript") {
    // Any reserved word can name a tuple element. Reuse the grammar's
    // complete vocabulary so declarations and labels cannot drift apart.
    const keywords = new Set(grammar.match(/\bkw<"\w+">/g));
    grammar += `\ntupleLabel { Label | boolean | ${[...keywords].join(" | ")} }\n`;
  }
  const { parser, terms } = buildParserFile(grammar);
  const out = join(destination, name);
  mkdirSync(out, { recursive: true });
  copyFileSync(join(src, "highlight.js"), join(out, "highlight.js"));
  const tokens = readFileSync(join(src, "tokens.js"), "utf8");
  writeFileSync(join(out, "tokens.js"), replaceRules(name, tokens, tokenChanges[name] ?? []));
  writeFileSync(join(out, "parser.js"), parser);
  writeFileSync(join(out, "parser.terms.js"), terms);
}
writeFileSync(
  join(destination, "notices.txt"),
  [...notices].map(([text, names]) => `${names.join(", ")}\n\n${text}\n`).join("\n"),
);
