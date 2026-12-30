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
const tiles = document.querySelectorAll(".palettes button");
const darkMode = window.matchMedia("(prefers-color-scheme: dark)");
const still = window.matchMedia("(prefers-reduced-motion: reduce)");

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
  for (const tile of tiles) tile.setAttribute("aria-pressed", String(tile.value === active));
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

async function copy(element, text = element.value ?? element.textContent) {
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
palette.addEventListener("change", () => {
  theme();
  if (still.matches) return;
  // The new colors are already in place. The slashes only pass over them.
  const lean = "skewX(-21.8deg)";
  document.querySelector(".sweep").animate(
    [
      { visibility: "visible", transform: `translateX(-120vw) ${lean}` },
      { visibility: "visible", transform: `translateX(220vw) ${lean}` },
    ],
    { duration: 700, easing: "cubic-bezier(0.4, 0, 0.3, 1)" },
  );
});
darkMode.addEventListener("change", theme);
for (const tile of tiles)
  tile.addEventListener("click", () => {
    if (palette.value === tile.value) return;
    palette.value = tile.value;
    palette.dispatchEvent(new Event("change"));
  });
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

const poster = document.getElementById("poster");
const slashes = [...poster.querySelectorAll(".slash")];
const LEAN = 0.4; // The logo moves 8 units across for every 20 up.
const spots = []; // Left edges at mid height, as a share of the poster width.
const speeds = [0, 0, 0];
let share = 0; // Width of one slash, as a share of the poster width.
let held = -1;
let finger = 0; // The pointer that holds the slash. Other fingers are ignored.
let goal = null;
let grabbed = 0;
let tick = 0;
let last = 0;

// Read the slashes from the screen, so a grab during the entrance does not jump.
function place() {
  if (poster.classList.contains("placed")) return;
  const box = poster.getBoundingClientRect();
  share = slashes[0].offsetWidth / box.width;
  for (const [i, slash] of slashes.entries()) {
    const open = Number.parseFloat(slash.style.getPropertyValue("--open")) || 0;
    const left = slash.getBoundingClientRect().left - box.left + open;
    spots[i] = (left + (box.height * LEAN) / 2) / box.width;
  }
  poster.classList.add("placed");
}

function drawSlashes() {
  for (const [i, slash] of slashes.entries()) {
    slash.style.setProperty("--x", `${spots[i] * 100}cqw`);
    slash.setAttribute("aria-valuenow", Math.round((spots[i] / (1 - share)) * 100));
  }
}

// Every slash keeps room for its neighbors. A push moves them and passes on speed.
function settle() {
  const gap = share * 1.2;
  const room = (i) => [i * gap, 1 - share - (slashes.length - 1 - i) * gap];
  for (const i of spots.keys()) {
    const [low, high] = room(i);
    if (spots[i] > low && spots[i] < high) continue;
    spots[i] = Math.min(high, Math.max(low, spots[i]));
    speeds[i] *= -0.15;
  }
  const order = held === 0 ? [0, 1] : [1, 0];
  for (const i of order) {
    const overlap = spots[i] + gap - spots[i + 1];
    if (overlap <= 0) continue;
    const fixed = goal ? goal.index : held;
    if (fixed <= i && fixed >= 0) spots[i + 1] += overlap;
    else if (fixed > i) spots[i] -= overlap;
    else {
      spots[i] -= overlap / 2;
      spots[i + 1] += overlap / 2;
    }
    if (speeds[i] > speeds[i + 1])
      [speeds[i], speeds[i + 1]] = [speeds[i + 1] * 0.9, speeds[i] * 0.9];
  }
}

function step(now) {
  const time = Math.min(0.032, (now - last) / 1000);
  last = now;
  for (const i of spots.keys()) {
    if (i === held) continue;
    if (goal?.index === i) {
      spots[i] += (goal.spot - spots[i]) * (1 - Math.exp(-time * 9));
      if (Math.abs(goal.spot - spots[i]) < 0.001) goal = null;
      continue;
    }
    spots[i] += speeds[i] * time;
    speeds[i] *= Math.exp(-time * 2.4);
  }
  settle();
  drawSlashes();
  const moving = Boolean(goal) || speeds.some((speed) => Math.abs(speed) > 0.01);
  tick = moving ? requestAnimationFrame(step) : 0;
  poster.classList.toggle("moving", moving);
}

// Go to the end of the movement at once.
function rest() {
  cancelAnimationFrame(tick);
  tick = 0;
  if (goal) spots[goal.index] = goal.spot;
  settle();
  goal = null;
  speeds.fill(0);
  poster.classList.remove("moving");
  drawSlashes();
}

function roll() {
  if (still.matches) rest();
  else if (!tick) {
    last = performance.now();
    poster.classList.add("moving");
    tick = requestAnimationFrame(step);
  }
}

function pointed(event) {
  const box = poster.getBoundingClientRect();
  // Undo the lean, so the whole parallelogram answers to a finger.
  return (event.clientX - box.left + LEAN * (event.clientY - box.top - box.height / 2)) / box.width;
}

let trail = [];
poster.addEventListener("pointerdown", (event) => {
  if (event.button !== 0 || held >= 0) return;
  place();
  const spot = pointed(event);
  const away = (i) => Math.abs(spots[i] + share / 2 - spot);
  held = [0, 1, 2].reduce((best, i) => (away(i) < away(best) ? i : best));
  grabbed = spot - spots[held];
  finger = event.pointerId;
  goal = null;
  speeds.fill(0);
  trail = [[event.timeStamp, spot]];
  poster.setPointerCapture(finger);
});
poster.addEventListener("pointermove", (event) => {
  if (held < 0 || event.pointerId !== finger) return;
  const spot = pointed(event);
  if (!poster.classList.contains("held")) {
    if (Math.abs(spot - trail[0][1]) * poster.clientWidth < 4) return;
    poster.classList.add("held", "moving");
  }
  trail = [...trail.filter(([time]) => event.timeStamp - time < 80), [event.timeStamp, spot]];
  const before = spots[held];
  // Someone who grabs the gap pulls the nearest slash to the finger.
  if (Math.abs(grabbed - share / 2) > share / 2) grabbed = share / 2;
  spots[held] = spot - grabbed;
  settle();
  if (spots[held] === before) return;
  drawSlashes();
});
for (const type of ["pointerup", "pointercancel"])
  poster.addEventListener(type, (event) => {
    if (held < 0 || event.pointerId !== finger) return;
    const index = held;
    held = -1;
    if (poster.classList.contains("held")) {
      poster.classList.remove("held");
      const [time, spot] = trail[0];
      const [end, stop] = trail.at(-1);
      if (type === "pointerup" && event.timeStamp - end < 60 && end > time)
        speeds[index] = Math.max(-3, Math.min(3, ((stop - spot) / (end - time)) * 1000));
    } else if (type === "pointerup") {
      // A tap brings the nearest slash to the finger, so nobody has to drag.
      goal = { index, spot: pointed(event) - share / 2 };
    }
    roll();
  });
for (const [i, slash] of slashes.entries()) {
  slash.tabIndex = 0;
  slash.setAttribute("role", "slider");
  slash.setAttribute("aria-label", `${["Coral", "Yellow", "Mint"][i]} slash`);
  slash.setAttribute("aria-valuemin", 0);
  slash.setAttribute("aria-valuemax", 100);
  const at = Number(getComputedStyle(slash).getPropertyValue("--at")) / 100;
  const free = 1 - slash.offsetWidth / poster.clientWidth;
  slash.setAttribute("aria-valuenow", Math.round((at / free) * 100));
  slash.addEventListener("keydown", (event) => {
    const move = { ArrowLeft: -0.04, ArrowDown: -0.04, ArrowRight: 0.04, ArrowUp: 0.04 }[event.key];
    const edge = { Home: 0, End: 1 }[event.key];
    if (move === undefined && edge === undefined) return;
    event.preventDefault();
    place();
    const from = goal?.index === i ? goal.spot : spots[i];
    goal = { index: i, spot: Math.min(1 - share, Math.max(0, edge ?? from + move)) };
    roll();
  });
}
window.addEventListener("resize", () => {
  if (!spots.length) return;
  share = slashes[0].offsetWidth / poster.clientWidth;
  roll();
});
poster.classList.add("live");

// Scrolling opens the yellow slash until it becomes the yellow section below.
// It also pulls the tint line across the seven colors.
const card = document.getElementById("card");
const tinted = document.createElement("div");
tinted.className = "lens";
tinted.setAttribute("aria-hidden", "true");
tinted.append(card.firstElementChild.cloneNode(true));
card.append(tinted);
let scrolled = 0;
let gone = false;
function openPoster() {
  const height = poster.clientHeight;
  const width = poster.clientWidth;
  const past = still.matches ? 0 : Math.min(height, Math.max(0, scrollY));
  const open = Math.min(1, Math.max(0, past / (height * 0.8) - 0.1));
  slashes[1].style.setProperty("--open", `${open ** 2 * (width + height * LEAN)}px`);
  poster.classList.toggle("open", open > 0);
  // The name leaves more slowly than the page, so it is still there when the color fills.
  poster.style.translate = still.matches ? "" : `0 ${past * 0.4}px`;
}
function scrollLenses() {
  scrolled = 0;
  const left = gone;
  gone = scrollY >= poster.clientHeight;
  // Nothing in the poster moves while it is off the screen.
  if (gone && tick) rest();
  if (!gone || !left) openPoster();
  const box = card.getBoundingClientRect();
  if (box.top > innerHeight || box.bottom < 0) return;
  const reach = box.height * LEAN;
  const done = (innerHeight * 0.85 - box.top) / (innerHeight * 0.75);
  const seen = still.matches ? 0.5 : Math.min(1, Math.max(0, done));
  tinted.style.setProperty("--x", `${box.width + reach / 2 - seen * (box.width + reach)}px`);
}
function scheduleLenses() {
  if (!scrolled) scrolled = requestAnimationFrame(scrollLenses);
}
window.addEventListener("scroll", scheduleLenses, { passive: true });
window.addEventListener("resize", () => {
  gone = false;
  scheduleLenses();
});
still.addEventListener("change", () => {
  // Keep the slashes where they are, so the entrance cannot play again.
  place();
  if (still.matches) {
    rest();
    for (const animation of document.getAnimations()) animation.cancel();
  }
  gone = false;
  scheduleLenses();
});
scheduleLenses();

const mover = document.getElementById("mover");
const moved = document.getElementById("moved");
const moverLine = moved.parentElement;
const chips = document.querySelectorAll(".chips button");
const sentence = moved.textContent.replace("//", "");
let mark = "//";
function moveMark() {
  const at = Number(mover.value);
  // One text node. The font finds the comment or the string by itself.
  moved.textContent = sentence.slice(0, at) + mark + sentence.slice(at);
  moverLine.style.setProperty("--i", at);
  moverLine.style.setProperty("--span", mark.length);
  mover.setAttribute("aria-valuetext", moved.textContent);
}
mover.addEventListener("input", moveMark);
for (const chip of chips)
  chip.addEventListener("click", () => {
    mark = chip.value;
    for (const other of chips) other.setAttribute("aria-pressed", String(other === chip));
    moveMark();
  });
moveMark();
// Show once that the mark moves. Any input takes over from where the mark is.
let demo = 0;
let home = 0;
function stopDemo() {
  demoView.disconnect();
  clearInterval(demo);
  demo = 0;
}
function endDemo() {
  if (!demo) return;
  stopDemo();
  mover.value = home;
  moveMark();
}
const demoView = new IntersectionObserver(
  ([entry]) => {
    if (demo && !entry.isIntersecting) endDemo();
    if (demo || still.matches || entry.intersectionRatio < 0.98) return;
    home = Number(mover.value);
    mover.value = mover.max;
    moveMark();
    demo = setInterval(() => {
      mover.value = Number(mover.value) - 1;
      moveMark();
      if (Number(mover.value) <= home) stopDemo();
    }, 130);
  },
  { threshold: [0, 0.98] },
);
demoView.observe(moverLine);
still.addEventListener("change", endDemo);
for (const type of ["pointerdown", "keydown", "focusin", "input", "click"])
  moverLine.parentElement.addEventListener(type, stopDemo);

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

const tester = document.getElementById("tester");
const line = document.getElementById("test");
const lineWeight = document.getElementById("test-weight");
const lineSize = document.getElementById("test-size");
const lineColor = document.getElementById("test-color");
const styles = tester.querySelectorAll(".styles button");
const restore = document.getElementById("restore-line");
let savedLine;
const lineSamples = [
  line.defaultValue,
  'type("type") // type',
  'return "return"; // return',
  "let glyphs = 913;",
  'if (ink) return "wet";',
  "0O 1lI i!j {} []",
  "// Добрый день, мир",
  'new Color("coral", 100)',
];

for (const button of styles) button.firstElementChild.style.fontWeight = button.value;

function updateTester() {
  const name = weight.options[Math.round(lineWeight.value / 100) - 1].text;
  document.getElementById("test-weight-value").value = `${lineWeight.value} ${name}`;
  lineWeight.setAttribute("aria-valuetext", `${lineWeight.value}, ${name}`);
  tester.style.setProperty("--weight", lineWeight.value);
  for (const button of styles)
    button.setAttribute("aria-pressed", String(button.value === lineWeight.value));
  // Size is a share of the page width, so a line keeps its fit on any screen.
  line.style.setProperty("--size", lineSize.value);
  const pixels = `${Math.round(Number.parseFloat(getComputedStyle(line).fontSize))}px`;
  document.getElementById("test-size-value").value = pixels;
  lineSize.setAttribute("aria-valuetext", pixels);
  line.dataset.highlight = lineColor.checked ? "on" : "off";
}
for (const control of [lineSize, lineWeight, lineColor])
  control.addEventListener("input", updateTester);
window.addEventListener("resize", updateTester);
for (const button of styles)
  button.addEventListener("click", () => {
    lineWeight.value = button.value;
    updateTester();
  });
restore.addEventListener("click", () => {
  line.value = savedLine.text;
  lineSize.value = savedLine.size;
  restore.hidden = true;
  updateTester();
  line.focus({ preventScroll: true });
  line.scrollLeft = 0;
});
document.getElementById("next-line").addEventListener("click", () => {
  const index = lineSamples.indexOf(line.value);
  if (index < 0 && line.value) {
    savedLine = { text: line.value, size: lineSize.value };
    restore.hidden = false;
  }
  line.value = lineSamples[(index + 1) % lineSamples.length];
  // Each cell is 0.6 em. Leave room for the caret and subpixel rounding.
  lineSize.value = Math.floor(1620 / line.value.length) / 10;
  updateTester();
  line.scrollLeft = 0;
});

const proof = document.getElementById("glyphs");
const alphabet = proof.querySelector(".alphabet");
const specimen = document.getElementById("specimen");
const proofWeight = document.getElementById("proof-weight");
const sets = document.querySelectorAll("[data-set]");
// Every visible character in the font, as hexadecimal code point ranges.
const characters = {
  latin: "21-7e",
  accents:
    "c0-d6 d8-f6 f8-17f 18f 192 1a0-1a1 1af-1b0 1b7 1cd-1ce 1d3-1d4 1e4-1e9 1ee-1ef 1fe-1ff 218-21b 21e-21f 237 259 292 1e20-1e21 1e80-1e85 1e9e 1ea0-1ef9 a78b-a78c 300-304 306-30c 312 31b 323 326-328 335-338",
  cyrillic:
    "400-45f 462-463 46a-46b 472-475 490-493 496-497 49a-49b 4a2-4a3 4ae-4b3 4b6-4b7 4ba-4bb 4c0 4cf 4d8-4d9 4e2-4e3 4e8-4e9 4ee-4ef",
  symbols:
    "a1-ac ae-bf d7 f7 2b9 2bb-2bc 2c6-2c8 2d8-2dd 39b 3a9 3bb-3bc 3c0 e3f 2013-2014 2018-201a 201c-201e 2020-2022 2026 2030 2032-2033 2039-203a 2044 2070 2074-2079 2080-2089 20aa 20ac 20b1 20b4 20b9 20bd 2107 2116-2117 2122 2153-2155 215b-215e 2190-2199 219d 21a9-21aa 21b0-21b1 21b3-21b5 21e4-21e5 21e7 2202 2206 220f 2211-2212 221a 221e 222b 2236 2248 2260 2264-2265 2326-2327 232b 23ce 240b-240c 2423 2460-2468 24ea 24ff 25b2-25b3 25b6-25b7 25bc-25bd 25c0-25c1 25ca-25cc 25cf 2776-277e 3003 301c",
  boxes: "2500-259f",
};
let glyph = specimen.textContent;

function expand(ranges) {
  return ranges.split(" ").flatMap((range) => {
    const [first, last = first] = range.split("-").map((hex) => Number.parseInt(hex, 16));
    return Array.from({ length: last - first + 1 }, (_, i) => String.fromCodePoint(first + i));
  });
}

function showGlyph(button, stamp = true) {
  const previous = alphabet.querySelector("[aria-current]");
  previous?.removeAttribute("aria-current");
  if (previous) previous.tabIndex = -1;
  button.setAttribute("aria-current", "true");
  button.tabIndex = 0;
  glyph = button.value;
  const hex = glyph.codePointAt(0).toString(16).toUpperCase();
  // The plate draws the dotted circle in CSS so a manual copy gets only the mark.
  specimen.toggleAttribute("data-combining", glyph !== button.textContent);
  specimen.textContent = glyph;
  if (stamp) {
    for (const animation of specimen.getAnimations()) animation.cancel();
    if (!still.matches)
      specimen.animate([{ fontWeight: 100 }, { fontWeight: proofWeight.value }], {
        duration: 220,
        easing: "ease-out",
      });
  }
  document.getElementById("codepoint").value = `U+${hex.padStart(4, "0")}`;
  document.getElementById("entity").textContent = `&#x${hex};`;
}

function showSet(key) {
  for (const button of sets)
    button.setAttribute("aria-pressed", String(button.dataset.set === key));
  alphabet.dataset.set = key;
  alphabet.replaceChildren(
    ...expand(characters[key]).map((character) => {
      const button = document.createElement("button");
      button.type = "button";
      button.value = character;
      button.tabIndex = -1;
      // Combining marks have no width. Show them on a dotted circle.
      button.textContent = /\p{M}/u.test(character) ? `\u25cc${character}` : character;
      button.setAttribute(
        "aria-label",
        `${character} U+${character.codePointAt(0).toString(16).toUpperCase().padStart(4, "0")}`,
      );
      return button;
    }),
  );
  alphabet.scrollTop = 0;
  showGlyph(alphabet.querySelector('[value="&"]') ?? alphabet.firstChild, false);
}

function pickGlyph(event) {
  const button = event.target.closest("button");
  if (button && button.value !== glyph) showGlyph(button);
}
for (const type of ["click", "focusin"]) alphabet.addEventListener(type, pickGlyph);
alphabet.addEventListener("keydown", (event) => {
  const columns = getComputedStyle(alphabet).gridTemplateColumns.split(" ").length;
  const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -columns, ArrowDown: columns }[event.key];
  if (!step || event.ctrlKey || event.metaKey || event.altKey) return;
  event.preventDefault();
  alphabet.children[[...alphabet.children].indexOf(event.target) + step]?.focus();
});
for (const button of sets) button.addEventListener("click", () => showSet(button.dataset.set));
document.getElementById("copy-glyph").addEventListener("click", () => copy(specimen, glyph));

function updateProof() {
  for (const animation of specimen.getAnimations()) animation.cancel();
  document.getElementById("weight-value").value = proofWeight.value;
  proof.style.setProperty("--weight", proofWeight.value);
}
proofWeight.addEventListener("input", updateProof);
showSet("latin");
updateTester();
updateProof();
window.addEventListener("pageshow", () => {
  setTimeout(() => {
    updateTester();
    updateProof();
    moveMark();
  }, 0);
});
