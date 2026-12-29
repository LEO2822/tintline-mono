import { getStyleTags, styleTags, tags as t, tagHighlighter } from "@lezer/highlight";
import { ExternalTokenizer } from "@lezer/lr";
import { parser as js } from "../.work/grammars/javascript/parser.js";
import { parser as python } from "../.work/grammars/python/parser.js";
import { legacyPrint } from "../.work/grammars/python/tokens.js";
import { parser as rust } from "../.work/grammars/rust/parser.js";

export const MAX_SOURCE = 65_536;
export const MAX_TOKENS = 10_000;

const script = js.configure({
  props: [
    styleTags({
      "CallExpression/InstantiationExpression/VariableName TaggedTemplateExpression/InstantiationExpression/VariableName":
        t.function(t.variableName),
      "CallExpression/InstantiationExpression/MemberExpression/PropertyName TaggedTemplateExpression/InstantiationExpression/MemberExpression/PropertyName":
        t.function(t.propertyName),
      "NewExpression/InstantiationExpression/VariableName NewExpression/MemberExpression/PropertyName NewExpression/InstantiationExpression/MemberExpression/PropertyName":
        t.className,
      "ClassExpression/VariableDefinition ClassDeclaration/VariableName ClassExpression/VariableName ClassDeclaration/MemberExpression/PropertyName ClassExpression/MemberExpression/PropertyName":
        t.className,
      "CallExpression/MemberExpression/PrivatePropertyName CallExpression/InstantiationExpression/MemberExpression/PrivatePropertyName TaggedTemplateExpression/MemberExpression/PropertyName TaggedTemplateExpression/MemberExpression/PrivatePropertyName":
        t.function(t.propertyName),
      "MethodType/PropertyDefinition MethodDeclaration/PropertyDefinition MethodDeclaration/PrivatePropertyDefinition":
        t.function(t.propertyName),
      "FunctionExpression/VariableDefinition": t.function(t.variableName),
      "IndexedType/PropertyName": t.typeName,
      TemplateType: t.string,
      "out accessor": t.modifier,
    }),
  ],
});

const parsers = {
  javascript: script,
  typescript: script.configure({ dialect: "ts" }),
  jsx: script.configure({ dialect: "jsx" }),
  tsx: script.configure({ dialect: "ts jsx" }),
  python: python.configure({
    tokenizers: [{ from: legacyPrint, to: new ExternalTokenizer(() => {}) }],
    props: [
      styleTags({
        "FormatConversion FormatSpec": t.string,
        type: t.definitionKeyword,
        '"*" "**"': t.operator,
      }),
    ],
  }),
  rust: rust.configure({
    props: [
      styleTags({
        Escape: t.escape,
        "CallExpression/ScopedIdentifier/Identifier CallExpression/GenericFunction/Identifier CallExpression/GenericFunction/ScopedIdentifier/Identifier":
          t.function(t.variableName),
        "CallExpression/GenericFunction/FieldExpression/FieldIdentifier": t.function(
          t.propertyName,
        ),
        '"!"': t.operator,
        'MacroInvocation/"!"': t.macroName,
      }),
    ],
  }),
};

// Do not try to repair broken code. Recovery on repeated fragments can
// consume far more memory than parsing the entire valid document.
for (const [name, parser] of Object.entries(parsers)) {
  parsers[name] = parser.configure({ strict: true });
}

const highlighter = tagHighlighter([
  { tag: t.keyword, class: "keyword" },
  { tag: [t.string, t.escape, t.character, t.regexp, t.attributeValue], class: "string" },
  { tag: t.comment, class: "comment" },
  { tag: t.number, class: "number" },
  { tag: [t.function(t.variableName), t.function(t.propertyName), t.macroName], class: "call" },
  { tag: [t.typeName, t.className], class: "type" },
  { tag: [t.null, t.bool], class: "value" },
]);

// Reject extreme nesting before allocating parser stacks. This deliberately
// counts brackets inside quoted text as well. The original code stays readable.
function guardDepth(source) {
  let opens = 0;
  for (const ch of source) {
    if ("([{".includes(ch)) {
      if (++opens > 192) throw new RangeError("complexity");
    } else if (opens && ")]}".includes(ch)) opens--;
  }
}

const typeNodes = new Set(["TypeDef", "TypeParam", "TypeDefinition"]);

function tagName(source, tag) {
  let child = tag.firstChild.nextSibling;
  while (child.name === "BlockComment" || child.name === "LineComment") child = child.nextSibling;
  if (child.name === "JSXEndTag") return "";
  return source.slice(child.from, child.to).replace(/\s/g, "");
}

function collect(tree, source, language, checkTime) {
  const tokens = [];
  const stack = [];
  let count = 0;
  let previous = 0;
  const annotations = [];
  function paint(end) {
    // Some lexers include the CR in a line comment and leave LF outside it.
    // Move both adjacent ranges together so HTML sees a single line break.
    if (source[end - 1] === "\r" && source[end] === "\n") end--;
    const start = previous;
    previous = end;
    const role = stack.at(-1);
    if (!role || start >= end) return;
    const last = tokens.at(-1);
    if (last && last[1] === start && last[2] === role) last[1] = end;
    else {
      if (tokens.length === MAX_TOKENS) throw new RangeError("tokens");
      tokens.push([start, end, role]);
    }
  }

  // Entering a child suspends its parent's color. Leaving it restores the
  // previous color, including for nested strings, comments and interpolation.
  tree.iterate({
    enter(node) {
      if ((++count & 127) === 0) checkTime();
      if (stack.length >= 1024) throw new RangeError("complexity");
      if (node.type.isError) throw new SyntaxError("syntax");
      if (node.name === "JSXElement") {
        const element = node.node;
        if (
          element.lastChild.name === "JSXCloseTag" &&
          tagName(source, element.firstChild) !== tagName(source, element.lastChild)
        )
          throw new SyntaxError("mismatched JSX tags");
      }
      paint(node.from);
      // A cursor may lose a parent selector across a packed tree boundary.
      // Resolve the syntax node so calls still match after a long chain.
      const current = node.node;
      const rule = getStyleTags(current);
      let role = rule && highlighter.style(rule.tags);
      if (language === "python") {
        const annotation =
          typeNodes.has(node.name) || (node.name !== "ArgList" && annotations.at(-1));
        annotations.push(annotation);
        if (annotation && !role && (node.name === "VariableName" || node.name === "PropertyName"))
          role = "type";
      } else if (node.name === "PropertyDefinition" && current.parent.name === "Property") {
        // Object methods and ordinary keys share the same syntax node.
        if (current.parent.getChild("ParamList")) role = "call";
      } else if (
        node.name === "Star" ||
        ((role === "keyword" || role === "value") && current.parent?.name === "TupleType")
      )
        role = null;
      else if (
        !role &&
        node.name === "VariableName" &&
        /^(undefined|Infinity|NaN)$/.test(source.slice(node.from, node.to))
      )
        role = "value";
      stack.push(role);
    },
    leave(node) {
      paint(node.to);
      stack.pop();
      if (language === "python") annotations.pop();
    },
  });
  return tokens;
}

export function parseCode(source, language, budget = 300) {
  if (
    typeof source !== "string" ||
    typeof language !== "string" ||
    !Object.hasOwn(parsers, language)
  )
    throw new TypeError("Expected source code and a supported language");
  if (source.length > MAX_SOURCE) throw new RangeError("size");
  if (source.includes("\0") || /[\ud800-\udfff]/u.test(source)) throw new RangeError("characters");
  if (!Number.isFinite(budget) || budget <= 0) throw new RangeError("time");
  guardDepth(source);
  const until = performance.now() + budget;
  function checkTime() {
    if (performance.now() >= until) throw new RangeError("time");
  }
  const parse = parsers[language].startParse(source);
  let tree;
  for (let steps = 0; !tree; steps++) {
    if ((steps & 63) === 0) checkTime();
    if (steps >= 300_000) throw new RangeError("complexity");
    tree = parse.advance();
  }

  const tokens = collect(tree, source, language, checkTime);
  checkTime();
  return tokens;
}
