export const profiles = Object.freeze({
  javascript: "c",
  typescript: "c",
  python: "python",
  rust: "rust",
  c: "c",
  cpp: "c",
  go: "c",
  sql: "sql",
  json: "c",
});

const raw = {
  rust: /(?<![\p{L}\p{N}_])[bc]?r(#{0,255})"/uy,
  cpp: /(?<![\p{L}\p{N}_])(?:u8|[uUL])?R"([^\s()\\]{0,16})\(/uy,
  sql: /(?<![\p{L}\p{N}_$])(\$(?:[\p{L}_][\p{L}\p{N}_]*)?\$)/uy,
};
const digits = /(?<![\p{L}\p{N}_])(?:0[xX][\da-fA-F']+|0[bB][01']+|\d[\d']*)/uy;
const escapeSQL = /(?<![\p{L}\p{N}_$])[Ee]'/uy;
const lifetime = /'[\p{L}\p{N}_](?!')/uy;
const word = /[\p{L}\p{N}_$]+/uy;
const jsxSlash = /(?<=<)\/[\p{L}\p{N}_$.:-]*\s*>|(?<=>)\/(?=<\/)/uy;
const contraction = /(?<=\p{L})'(?=\p{L})/uy;
const operandWord =
  /^(return|throw|case|yield|await|void|typeof|delete|new|in|of|instanceof|else|do|default)$/;
const controlWord = /^(if|while|for|with|switch|catch)$/;
const blockWord = /^(else|do|try|finally)$/;
// Skip stretches of code that cannot open a protected token.
const nextToken = {
  python: /["'#]/g,
  rust: /["'/rbc]/g,
  sql: /["'/$eE-]/g,
  c: /["'/\d]/g,
  cpp: /["'/\dRuUL]/g,
  go: /["'/`]/g,
  json: /"/g,
};

function at(pattern, source, offset) {
  pattern.lastIndex = offset;
  return pattern.exec(source);
}

function regexEnd(text, start) {
  let i = start + 1;
  let bracket = false;
  const line = /[\r\n\u2028\u2029]/;
  while (i < text.length && !line.test(text[i])) {
    const c = text[i++];
    if (c === "\\") {
      if (i === text.length || line.test(text[i])) break;
      i++;
    } else if (c === "[") bracket = true;
    else if (c === "]") bracket = false;
    else if (c === "/" && !bracket) {
      while (i < text.length && "dgimsuvy".includes(text[i])) i++;
      break;
    }
  }
  return i;
}

// Only emit intervals that can lose context in a separate shaping run.
// Offsets use UTF-16, the same units as textarea selectionStart and slice.
export function regions(text, language, limit = Infinity, full = false, task) {
  if (!Object.hasOwn(profiles, language)) throw new RangeError("Unknown language");
  const script = language === "javascript" || language === "typescript";
  const cFamily = language === "c" || language === "cpp";
  const rust = language === "rust";
  const sql = language === "sql";
  const python = language === "python";
  const json = language === "json";
  const opener = raw[language];
  // Most code needs only delimiters. If an expression needs operator context,
  // restart once with the full scanner, including everything before it.
  const next =
    script && !full && !task && !text.startsWith("#!") ? nextToken.go : nextToken[language];
  const comment = python ? "#" : sql ? "--" : "//";
  const ranges = [];
  let [i, statement, operand, control, member, templates, parens, blocks] = task?.resume ?? [
    0,
    true,
    true,
    false,
    false,
    [],
    [],
    [],
  ];
  while (i < text.length) {
    // Pause only between tokens. Offsets and lookarounds stay relative to the full text.
    if (task && i >= task.until) {
      task.resume = [i, statement, operand, control, member, templates, parens, blocks];
      return ranges;
    }
    if (next) {
      const hit = at(next, text, i);
      if (!hit) break;
      i = hit.index;
    }
    const start = i;
    const ch = text[i];
    if (script && /\s/.test(ch)) {
      i++;
      continue;
    }
    let kind = "string";
    let force = false;
    const match = opener && at(opener, text, i);
    if (match) {
      const tag = match[1];
      const close = sql ? tag : rust ? `"${tag}` : `)${tag}"`;
      const end = text.indexOf(close, opener.lastIndex);
      i = end < 0 ? text.length : end + close.length;
      force = true;
    } else if (
      !json &&
      (text.startsWith(comment, i) || (script && i === 0 && text.startsWith("#!")))
    ) {
      kind = "comment";
      force = script && ch === "#";
      while (true) {
        const end = text.indexOf("\n", i);
        i = end < 0 ? text.length : end;
        if (!cFamily || end < 0) break;
        let last = i - 1;
        while (text[last] === " " || text[last] === "\t") last--;
        if (text[last] !== "\\") break;
        i++;
      }
    } else if (!python && !json && text.startsWith("/*", i)) {
      kind = "comment";
      let depth = 1;
      i += 2;
      while (depth && i < text.length) {
        if (text.startsWith("*/", i)) {
          depth--;
          i += 2;
        } else if ((rust || sql) && text.startsWith("/*", i)) {
          depth++;
          i += 2;
          force = true;
        } else i++;
      }
    } else if (script && (ch === "`" || (ch === "}" && templates.at(-1) === 0))) {
      if (ch === "}") templates.pop();
      operand = false;
      i++;
      while (i < text.length) {
        const c = text[i++];
        if (c === "\\") i = Math.min(i + 1, text.length);
        else if (c === "`") break;
        else if (c === "$" && text[i] === "{") {
          if (next) return regions(text, language, limit, true);
          operand = true;
          templates.push(0);
          i++;
          break;
        }
      }
      force = operand || ch === "}";
      statement = member = control = false;
    } else if (script && next && (ch === "/" || (ch === "'" && at(contraction, text, i)))) {
      return regions(text, language, limit, true);
    } else if (script && operand && ch === "/" && !at(jsxSlash, text, i)) {
      i = regexEnd(text, i);
      force = true;
      statement = member = control = operand = false;
    } else if (cFamily && at(digits, text, i)) {
      i = digits.lastIndex;
      continue;
    } else if (rust && ch === "'" && at(lifetime, text, i)) {
      i++;
      continue;
    } else {
      const escaped = sql && at(escapeSQL, text, i);
      if (escaped || ch === '"' || (!json && ch === "'") || (language === "go" && ch === "`")) {
        if (escaped) i++;
        const triple = python && text.startsWith(ch.repeat(3), i);
        const quote = triple ? ch.repeat(3) : text[i];
        const character = rust && ch === "'";
        i += quote.length;
        force = triple || !!escaped;
        while (i < text.length) {
          if (text.startsWith(quote, i)) {
            i += quote.length;
            if (!sql || text[i] !== quote) break;
          } else if (text[i] === "\n" && !triple && (!rust || character) && !sql && ch !== "`")
            break;
          else if (
            text[i] === "\\" &&
            (!sql || escaped) &&
            ch !== "`" &&
            !(character && text[i + 1] === "\n")
          ) {
            i = Math.min(i + 2, text.length);
            continue;
          }
          i++;
        }
        statement = member = control = operand = false;
      } else if (script) {
        const token = at(word, text, i);
        if (token) {
          statement = !member && blockWord.test(token[0]);
          operand = !member && operandWord.test(token[0]);
          control = !member && controlWord.test(token[0]);
          member = false;
          i = word.lastIndex;
          // A JSX contraction can look like a quote. Keep adjacent literals
          // after keywords such as return or import.
          if (
            text[i] === "'" &&
            !operand &&
            !/^(from|import|extends|as)$/.test(token[0]) &&
            at(contraction, text, i)
          )
            i++;
        } else {
          if (ch === "(") parens.push(control);
          // A closing statement block can be followed by a regex. An object
          // literal followed by a slash usually starts a division instead.
          if (ch === "{") blocks.push(statement);
          const afterBlock = ch === "}" && !!blocks.pop();
          statement = afterBlock || ch === ")" || ch === "{" || ch === ";";
          if (templates.length && (ch === "{" || ch === "}"))
            templates[templates.length - 1] += ch === "{" ? 1 : -1;
          control = false;
          member = ch === ".";
          if ((ch === "+" || ch === "-") && ch === text[i + 1]) i++;
          else if (ch !== "!" || language !== "typescript")
            operand =
              afterBlock ||
              (ch === ")" && parens.length ? parens.pop() : "([{:;,=!?&|~+-*/%<>^".includes(ch));
          i++;
        }
        continue;
      } else {
        i++;
        continue;
      }
    }
    if (force || /[\n\t\u0080-\uffff]/.test(text.slice(start, i))) {
      if (ranges.length >= limit) return null;
      ranges.push([start, i, kind]);
    }
  }
  if (task) task.resume = null;
  return ranges;
}
