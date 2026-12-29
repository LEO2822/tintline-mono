import { profiles, regions } from "./scan.js";

const palettes = ["auto", "duplex", "ink", "paper", "clay", "lagoon", "signal"];
const roles = ["keyword", "string", "comment", "number", "call", "type", "value"];
const entities = { "&": "&amp;", "<": "&lt;", ">": "&gt;" };

function escapeText(text) {
  return text.replace(/[&<>]/g, (ch) => entities[ch]);
}

function checkText(source) {
  if (source.includes("\0") || /[\ud800-\udfff]/u.test(source))
    throw new RangeError("Source contains NUL or an unpaired surrogate");
}

function splitsCharacter(text, offset) {
  const unit = text.charCodeAt(offset);
  return (unit >= 0xdc00 && unit < 0xe000) || (unit === 10 && text[offset - 1] === "\r");
}

// Accept offsets in the original source. Normalize newlines only after slicing.
// The HTML parser replaces NUL and cannot round-trip a lone UTF-16 surrogate.
export function renderTokens(source, tokens, palette = "ink") {
  if (typeof source !== "string" || !Array.isArray(tokens))
    throw new TypeError("Expected text and an array of tokens");
  if (!palettes.includes(palette)) throw new RangeError("Unsupported palette");
  checkText(source);
  const parts = [`<pre class="tintline" data-highlight="tokens" data-palette="${palette}"><code>`];
  let at = 0;
  for (const token of tokens) {
    if (!Array.isArray(token) || token.length !== 3)
      throw new TypeError("Expected [start, end, role]");
    const [start, end, role] = token;
    if (
      !Number.isSafeInteger(start) ||
      !Number.isSafeInteger(end) ||
      start < at ||
      start >= end ||
      end > source.length ||
      splitsCharacter(source, start) ||
      splitsCharacter(source, end) ||
      !roles.includes(role)
    )
      throw new RangeError("Invalid token range or role");
    parts.push(
      escapeText(source.slice(at, start)),
      `<span data-token="${role}">${escapeText(source.slice(start, end))}</span>`,
    );
    at = end;
  }
  parts.push(escapeText(source.slice(at)), "</code></pre>");
  return parts.join("").replace(/\r\n?/g, "\n");
}

// Static builds can keep every script off the published page.
export function renderCode(source, language, palette = "ink") {
  if (typeof source !== "string" || typeof language !== "string")
    throw new TypeError("Expected source and language strings");
  if (!Object.hasOwn(profiles, language) || !palettes.includes(palette))
    throw new RangeError("Unsupported language or palette");
  checkText(source);
  const text = source.replace(/\r\n?/g, "\n");
  const parts = [
    `<pre class="tintline" data-comments="${profiles[language]}" data-language="${language}" data-palette="${palette}"><code>`,
  ];
  let at = 0;
  for (const [start, end, role] of regions(text, language)) {
    parts.push(
      escapeText(text.slice(at, start)),
      `<span data-tintline="${role}">${escapeText(text.slice(start, end))}</span>`,
    );
    at = end;
  }
  parts.push(escapeText(text.slice(at)), "</code></pre>");
  return parts.join("");
}
