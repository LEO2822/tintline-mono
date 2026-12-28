import { profiles, regions } from "./scan.js";

const palettes = ["auto", "duplex", "ink", "paper", "clay", "lagoon", "signal"];
const entities = { "&": "&amp;", "<": "&lt;", ">": "&gt;" };

function escapeText(text) {
  return text.replace(/[&<>]/g, (ch) => entities[ch]);
}

// Static builds can keep every script off the published page.
export function renderCode(source, language, palette = "ink") {
  if (typeof source !== "string" || typeof language !== "string")
    throw new TypeError("Expected source and language strings");
  if (!Object.hasOwn(profiles, language) || !palettes.includes(palette))
    throw new RangeError("Unsupported language or palette");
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
