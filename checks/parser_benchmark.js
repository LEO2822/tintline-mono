import { deepStrictEqual, ok } from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import {
  MAX_SOURCE,
  MAX_TOKENS,
  parseCode,
  renderTokens,
} from "../downloads/tintline-precision.mjs";

const programs = {
  javascript: (i) => `// A row for the next station
function row${i}(city, nights) {
  return /[a-z]/i.test(city) ? \`\${city}:
\${nights + 1} nights\` : "unknown";
}
`,
  typescript: (i) => `interface Route${i} { name: string; duration: number }
function load${i}(data: Route${i}) {
  return display<Route${i}>(data) ?? "unknown";
}
`,
  jsx: (i) => `function Result${i}({ title, days }) {
  return <section aria-label="Trip">{/* Destination */}
    <h3>{title}</h3><p>{days + 1} days</p>
  </section>;
}
`,
  tsx: (i) => `function Route${i}<T extends Stop>({ stop }: { stop: T }) {
  return <Station<T> name={stop.name} active={true} count={stop.days + 1} />;
}
`,
  python: (i) => `def trip_${i}(city: str, nights: int) -> str:
    # Count the first day
    return f"""Destination {city}
Duration {nights + 1} days"""
`,
  rust: (i) => `fn trip_${i}(name: &str, nights: u32) -> String {
    /* compute /* days */ before checkout */
    let days = nights + 1;
    format!("{name}: {days}")
}
`,
};

function stats(values) {
  values.sort((a, b) => a - b);
  return {
    median_ms: Number(values[Math.floor(values.length / 2)].toFixed(3)),
    p95_ms: Number(values[Math.ceil(0.95 * values.length) - 1].toFixed(3)),
  };
}

function sourceFor(language, limit) {
  let text = "";
  for (let i = 0; ; i++) {
    const next = programs[language](i);
    if (next.length + text.length > limit) return text;
    text += next;
  }
}

const samples = 41;

function measure(language, limit) {
  const source = sourceFor(language, limit);
  const expected = parseCode(source, language);
  ok(expected.length && expected.length <= MAX_TOKENS);
  const parse = [];
  const render = [];
  const total = [];
  for (let i = 0; i < samples + 5; i++) {
    const start = performance.now();
    const tokens = parseCode(source, language);
    const after = performance.now();
    const html = renderTokens(source, tokens);
    const end = performance.now();
    deepStrictEqual(tokens, expected);
    const restored = html
      .replace(/<[^>]+>/g, "")
      .replaceAll("&lt;", "<")
      .replaceAll("&gt;", ">")
      .replaceAll("&amp;", "&");
    deepStrictEqual(restored, source);
    if (i < 5) continue;
    parse.push(after - start);
    render.push(end - after);
    total.push(end - start);
  }
  return {
    language,
    characters: source.length,
    tokens: expected.length,
    parse: stats(parse),
    render: stats(render),
    total: stats(total),
  };
}

const measurements = [];
for (const limit of [1024, 8192, MAX_SOURCE])
  for (const language of Object.keys(programs)) measurements.push(measure(language, limit));
const file = readFileSync(new URL("../downloads/tintline-precision.mjs", import.meta.url));
const sha256 = createHash("sha256").update(file).digest("hex");
console.log(JSON.stringify({ bun: process.versions.bun, samples, sha256, measurements }, null, 2));
