const code = document.getElementById("code");
const panel = document.getElementById("playground");
const lines = document.getElementById("lines");
const palette = document.getElementById("palette");
const weight = document.getElementById("weight");
const size = document.getElementById("size");
const highlight = document.getElementById("highlight");
const multiline = document.getElementById("multiline");
const preview = document.getElementById("preview");
const showPreview = document.getElementById("show-preview");
const live = window.Tintline?.attach(code);
const pointer = matchMedia("(pointer: fine)");
const note = document.getElementById("editor-note");
const notice = document.getElementById("notice");
const reset = document.getElementById("reset-code");
const snippet = document.getElementById("snippet");
const formats = document.querySelector(".formats");
const buttons = document.querySelectorAll("[data-example]");
const more = document.getElementById("more");
const darkMode = window.matchMedia("(prefers-color-scheme: dark)");

const examples = {
  js: code.defaultValue,
  py: `from pathlib import Path

def line_count(path: Path) -> int:
    """Read one file.
    Return the number of lines."""
    text = path.read_text()
    return len(text.splitlines())

total = line_count(Path("notes.txt"))
print(total)`,
  rs: `/* Sum the numbers.
   /* An inner note */ Still a comment. */
fn main() {
    let mut total: u32 = 0;
    for n in 1..10 {
        total += n;
    }

    println!("Total: {}", total);
}`,
  sql: `/* Loyal customers
   SELECT only recent orders. */
SELECT name, COUNT(*) AS orders
FROM users
JOIN purchases USING (user_id)
WHERE created_at > '2026-01-01'
GROUP BY name
HAVING COUNT(*) > 2
ORDER BY orders DESC
LIMIT 10;`,
  mysql: `# Recent orders
SELECT \`order\`, total
FROM purchases
WHERE customer =
  'Lina\\'s Bakery'
ORDER BY total DESC
LIMIT 5;`,
  ts: `type Pixel = { color: string; opacity: number };

function describe(pixel: Pixel) {
  return \`Color: \${pixel.color}
Opacity: \${pixel.opacity}\`;
}

describe({ color: "#9566ed", opacity: 0.75 });`,
  c: `/* Compare two values.
   Return the larger. */
int max(int a, int b) {
  return a > b ? a : b;
}

int main(void) {
  return max(12, 7);
}`,
  cpp: `#include <iostream>

int main() {
  auto text = R"doc(
    "mint"
    // still a string
  )doc";
  std::cout << text;
}`,
  go: `package main

import "fmt"

func main() {
  msg := \`Coral
Mint
Violet\`
  fmt.Println(msg)
}`,
  json: `{
  "name": "Café",
  "colors": [
    "mint",
    "coral"
  ],
  "active": true,
  "size": 16
}`,
};

const swatches = {
  ink: ["#ff829e", "#89e3ac", "#84bdff"],
  paper: ["#ac204d", "#06714f", "#005aba"],
  clay: ["#a03227", "#436422", "#2452a2"],
  lagoon: ["#f7a1db", "#83decf", "#ffc280"],
  signal: ["#ffd477", "#70ecb8", "#9dd8ff"],
  duplex: ["#ce4165", "#17865b", "#2577c9"],
};
const drafts = new Map();
const comments = {
  js: "c",
  ts: "c",
  py: "python",
  sql: "sql",
  mysql: "sql",
  rs: "rust",
  c: "c",
  cpp: "c",
  go: "c",
  json: "c",
};
const languages = { js: "javascript", ts: "typescript", py: "python", rs: "rust" };
let current = "js";
let undo = null;
let timer;
let frame = 0;
let count = 1;
let recount = true;

function showNotice(text) {
  clearTimeout(timer);
  notice.textContent = text;
  timer = setTimeout(() => {
    notice.textContent = "";
  }, 2500);
}

function updateSnippet() {
  const sample = {
    js: 'console.log("Hello, world!");',
    ts: 'const text: string = "Hello, world!";',
    py: 'print("Hello, world!")',
    rs: 'println!("Hello, world!");',
    sql: "SELECT 'Hello, world!';",
    mysql: "SELECT 'Hello, world!';",
    c: 'puts("Hello, world!");',
    cpp: 'std::cout &lt;&lt; "Hello, world!";',
    go: 'fmt.Println("Hello, world!")',
    json: '{"hello": "world"}',
  };
  const variable = code.hasAttribute("data-variable") ? " data-variable" : "";
  const off = highlight.checked ? "" : ' data-highlight="off"';
  const base = '<link rel="stylesheet" href="tintline.css">';
  const props = `class="tintline"${variable}
  data-palette="${palette.value}"${off}
  data-comments="${comments[current]}"
  data-language="${code.dataset.language}"`;
  const style = `font-size: ${size.value}px; font-weight: ${weight.value}`;
  const format = formats.querySelector(":checked").value;
  if (format === "block") {
    snippet.textContent = `${base}
<pre ${props}
  style="${style}">
${sample[current]}</pre>`;
    return;
  }
  const editor = format === "live";
  const field = `<textarea ${props}${editor ? ' data-multiline="on"' : ""}
  wrap="off" spellcheck="false" writingsuggestions="false"
  autocapitalize="off" autocorrect="off"
  aria-label="Source" rows="6"
  style="${style};
    line-height: ${panel.style.getPropertyValue("--row")}; width: 100%;
    box-sizing: border-box">
${sample[current]}</textarea>`;
  snippet.textContent = editor
    ? `${base}
<link rel="stylesheet" href="tintline-live.css">
<script src="tintline-live.js" defer></script>
<div class="tintline-live">
${field}
</div>`
    : `${base}
${field}`;
}

function updateGutter() {
  frame = 0;
  if (recount) {
    recount = false;
    const text = code.value;
    count = 1;
    for (let i = text.indexOf("\n"); i >= 0; i = text.indexOf("\n", i + 1)) count++;
    lines.parentElement.style.minWidth = `${String(count).length + 1}ch`;
  }
  // The browser rounds each line to a fraction of a pixel. Measure the
  // full unwrapped text so those rounding errors cannot accumulate.
  const view = preview.hidden ? code : preview;
  const style = getComputedStyle(view);
  const padding = Number.parseFloat(style.paddingTop) + Number.parseFloat(style.paddingBottom);
  const step =
    view.scrollHeight > view.clientHeight
      ? (view.scrollHeight - padding) / count
      : Number.parseFloat(style.lineHeight);
  const first = Math.max(0, Math.floor(view.scrollTop / step) - 1);
  const last = Math.min(count, first + Math.ceil(view.clientHeight / step) + 3);
  const visible = [];
  for (let i = first; i < last; i++) visible.push(i + 1);
  lines.textContent = visible.join("\n");
  lines.style.transform = `translateY(${first * step - view.scrollTop}px)`;
}

function scheduleGutter() {
  if (!frame) frame = requestAnimationFrame(updateGutter);
}

function previewMode(changed = false) {
  const available = live && !pointer.matches;
  document.getElementById("preview-option").hidden = !available;
  showPreview.disabled = !highlight.checked;
  if (!available || showPreview.disabled) showPreview.checked = false;
  const from = preview.hidden ? code : preview;
  if (showPreview.checked && (preview.hidden || changed)) {
    const output = window.Tintline.preview(code.value, code.dataset.language);
    if (output) preview.replaceChildren(output);
    else {
      showPreview.checked = false;
      showNotice("Sample too large for Preview");
    }
  }
  if (showPreview.checked) {
    Object.assign(preview.dataset, code.dataset);
    preview.toggleAttribute("data-variable", code.hasAttribute("data-variable"));
    preview.style.fontWeight = weight.value;
  }
  const to = showPreview.checked ? preview : code;
  if (from !== to) {
    const { scrollTop, scrollLeft } = from;
    from.hidden = true;
    to.hidden = false;
    to.scrollTop = scrollTop;
    to.scrollLeft = scrollLeft;
    document.querySelector(".skip").href = `#${to.id}`;
    if (to === code) preview.replaceChildren();
  }
  multiline.disabled = !highlight.checked || showPreview.checked;
  note.textContent = showPreview.checked
    ? "Read-only preview. Turn off Preview to edit."
    : live && highlight.checked && multiline.checked
      ? "Turn off Multiline to compare. Your code stays in your browser."
      : "Type or paste code above. Everything stays in your browser.";
  scheduleGutter();
}

function edited(event) {
  recount = true;
  if (!event) live?.refresh();
  if (!preview.hidden) {
    previewMode(true);
    preview.scrollTop = preview.scrollLeft = 0;
  }
  scheduleGutter();
  if (undo !== null) {
    undo = null;
    reset.title = "Reset sample";
    reset.setAttribute("aria-label", reset.title);
  }
}

function choose(key) {
  if (current === key || !Object.hasOwn(examples, key)) return;
  drafts.set(current, code.value);
  current = key;
  code.dataset.comments = comments[key];
  code.dataset.language = languages[key] ?? key;
  more.value = more.querySelector(`option[value="${key}"]`) ? key : "";
  code.value = drafts.get(key) ?? examples[key];
  code.scrollTop = code.scrollLeft = 0;
  for (const button of buttons) {
    button.setAttribute("aria-pressed", String(button.dataset.example === current));
  }
  edited();
  updateSnippet();
}

function theme() {
  const system = darkMode.matches ? "ink" : "paper";
  const active = palette.value === "auto" ? system : palette.value;
  panel.dataset.theme = active;
  code.dataset.palette = palette.value;
  preview.dataset.palette = palette.value;
  for (const [i, color] of swatches[active].entries()) {
    panel.style.setProperty(`--swatch-${i + 1}`, color);
  }
  updateSnippet();
}

function typography() {
  panel.style.setProperty("--fs", `${size.value}px`);
  panel.style.setProperty("--row", `${Math.round(Number(size.value) * 1.6)}px`);
  code.toggleAttribute("data-variable", !["400", "700"].includes(weight.value));
  code.style.fontWeight = weight.value;
  document.getElementById("px").value = `${size.value}px`;
  code.dataset.highlight = highlight.checked ? "on" : "off";
  code.dataset.multiline = multiline.checked ? "on" : "off";
  document.getElementById("live-option").hidden = !live;
  previewMode();
  live?.refresh();
  updateSnippet();
  scheduleGutter();
}

async function copy(element) {
  const text = element.value ?? element.textContent;
  try {
    await navigator.clipboard.writeText(text);
    showNotice("Copied");
  } catch {
    if (element === code) {
      code.focus({ preventScroll: true });
      code.select();
    } else window.getSelection().selectAllChildren(element);
    showNotice("Text selected. Use Copy to finish.");
  }
}

for (const button of buttons) {
  button.addEventListener("click", () => choose(button.dataset.example));
}
more.addEventListener("change", () => choose(more.value));
reset.addEventListener("click", () => {
  const saved = code.value;
  const restoring = undo !== null;
  code.value = undo ?? examples[current];
  code.scrollTop = code.scrollLeft = 0;
  edited();
  if (!restoring && saved !== code.value) {
    undo = saved;
    reset.title = "Undo reset";
    reset.setAttribute("aria-label", reset.title);
    showNotice("Sample reset. Press again to undo.");
  } else showNotice(restoring ? "Edits restored" : "Sample reset");
});
document
  .getElementById("copy-code")
  .addEventListener("click", () => copy(preview.hidden ? code : preview));
document.getElementById("copy-snippet").addEventListener("click", () => copy(snippet));
formats.addEventListener("change", updateSnippet);
code.addEventListener("input", edited);
code.addEventListener("scroll", scheduleGutter);
preview.addEventListener("scroll", scheduleGutter);
showPreview.addEventListener("change", () => previewMode());
window.addEventListener("resize", scheduleGutter);
palette.addEventListener("change", theme);
darkMode.addEventListener("change", theme);
size.addEventListener("input", typography);
highlight.addEventListener("change", typography);
multiline.addEventListener("change", typography);
pointer.addEventListener("change", typography);
weight.addEventListener("change", typography);

for (const element of document.querySelectorAll(".js")) element.hidden = false;
if (window.matchMedia("(max-width:620px)").matches) {
  size.value = "16";
  examples.js = `const ink = "#7546ed";
/* A comment
 * return "mint" */
function tint(text) {
  const size = 16;
  return { text, ink,
    size, bold: true };
}

tint("Hello, world!");`;
  examples.py = `def pages(total, size):
    # Count full pages
    return total // size

items = 48
per_page = 12
n = pages(
    items, per_page
)
print(n)`;
  examples.rs = `fn main() {
    let mut sum = 0;

    for n in 1..10 {
        sum += n;
    }

    println!("{sum}");
}`;
  examples.sql = `-- Popular colors
SELECT name, COUNT(*)
FROM swatches
WHERE active = TRUE
GROUP BY name
HAVING COUNT(*) > 2
ORDER BY name
LIMIT 10;`;
  examples.ts = `type Pixel = {
  color: string;
  opacity: number;
};

const dot: Pixel = {
  color: "#9566ed",
  opacity: 0.75,
};`;
  if (code.value === code.defaultValue) code.value = examples.js;
} else if (window.matchMedia("(min-width:1000px)").matches) size.value = "22";
if (!live) comments.js = "doc";
code.dataset.comments = comments[current];
theme();
typography();
edited();
// Form controls can return after pageshow without input or change events.
window.addEventListener("pageshow", () => {
  setTimeout(() => {
    recount = true;
    theme();
    typography();
    if (!preview.hidden) previewMode(true);
  }, 0);
});

function setWeight(section, value) {
  section.style.setProperty("--weight", value);
  if (section.classList.contains("vf") || section.hasAttribute("aria-busy")) return;
  // Keep Regular on screen while the variable font loads.
  const face = '1em "Tintline Mono VF"';
  if (document.fonts.check(face)) {
    section.classList.add("vf");
    return;
  }
  section.setAttribute("aria-busy", "true");
  document.fonts
    .load(face)
    .then(() => section.classList.add("vf"))
    .catch(() => showNotice("Variable font unavailable. Showing Regular."))
    .finally(() => section.removeAttribute("aria-busy"));
}

const stack = document.getElementById("stack");
const marks = document.getElementById("marks");
const tags = document.querySelectorAll(".tag");
const marked = stack.textContent;
const roles = [...tags].map((tag) => tag.textContent);
marks.addEventListener("click", () => {
  const plain = stack.textContent === marked;
  // Replace each mark with a space so the word stays in its columns.
  stack.textContent = plain ? marked.replace(/["/]/g, " ") : marked;
  for (const [i, tag] of tags.entries()) tag.textContent = plain ? roles[0] : roles[i];
  marks.setAttribute("aria-checked", String(!plain));
});

const proof = document.getElementById("glyphs");
const alphabet = proof.querySelector(".alphabet");
const proofWeight = document.getElementById("proof-weight");
const sets = document.querySelectorAll("[data-set]");
const samples = {
  latin: "ABCDEFGHIJKLMNOPQRSTUVWXYZ\nabcdefghijklmnopqrstuvwxyz\n0123456789 &@#$%/?!*+-_=()<>",
  accents: "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÑÒÓÔÕÖØÙÚÜ\nàáâãäåæçèéêëìíîïñòóôõöøùúü\nŁł Ĳĳ Ŀŀ Ĕĕ Ŏŏ Ǯǯ Ǿǿ Ȟȟ ß",
  cyrillic: "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧ\nабвгдеёжзийклмнопрстуфхцч\nШш Щщ Ъъ Ыы Ьь Ээ Юю Яя Її",
  symbols: "←↑→↓↔↕↖↗↘↙↩↪↰↱↳↴↵⇤⇥⇧\n∂∆∏∑−√∞∫≈≠≤≥ ⅓⅔⅕⅛⅜⅝⅞\n₹€$£¥₽₱₪₴ ©®™ № ⌦⌧⌫⏎",
  boxes: "┌─────┬─────┬─────┬─────┐\n│ ░░░ │ ▒▒▒ │ ▓▓▓ │ ███ │\n└─────┴─────┴─────┴─────┘",
};
function showSet(key) {
  for (const button of sets)
    button.setAttribute("aria-pressed", String(button.dataset.set === key));
  alphabet.dataset.set = key;
  alphabet.textContent = samples[key];
}
for (const button of sets) button.addEventListener("click", () => showSet(button.dataset.set));
function updateProof() {
  document.getElementById("weight-value").value = proofWeight.value;
  if (proofWeight.value !== "400" || proof.style.getPropertyValue("--weight"))
    setWeight(proof, proofWeight.value);
}
proofWeight.addEventListener("input", updateProof);
showSet("latin");
updateProof();
window.addEventListener("pageshow", () => {
  setTimeout(() => {
    updateProof();
  }, 0);
});
