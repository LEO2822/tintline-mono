import { enableCheck } from "./device-check.js";
import { editLimit } from "./draft.js";
import { liveColors } from "./precision-colors.js";
import { createRunner, workerBlob } from "./precision-runner.js";

const samples = {
  javascript: `// A weekend in Kyoto
const city = "Kyoto";
const days = 3;

const plan = \`\${city}
\${days - 1} nights\`;

if (/Kyoto/.test(plan)) {
  console.log(plan);
}`,
  typescript: `type Route = {
  stops: string[];
  active: boolean;
};

const route = {
  stops: ["Kyoto", "Osaka"],
  active: true,
} satisfies Route;

const first = route.stops[0];`,
  jsx: `function Station({ name }) {
  return (
    <section className="station">
      {/* Labels stay readable. */}
      <h2>{name}</h2>
      {name && <span>Open</span>}
    </section>
  );
}`,
  tsx: `type Stop = { name: string };

const stops: Stop[] = [
  { name: "Kyoto" },
  { name: "Osaka" },
];

const view = (
  <List<Stop> rows={stops} />
);
const count = stops.length;`,
  python: `# A weekend in Kyoto
route = {
    "city": "Kyoto", "days": 3
}

msg = f"""{route["city"]}
{route["days"] - 1} nights"""

print(msg)`,
  rust: `/* A trip plan
   /* includes a return ticket */
   for two */
fn main() {
    let name = r#"Kyoto"#;
    let nights = 2u32;
    println!("{name}: {nights}");
}`,
};

const byId = (id) => document.getElementById(id);
const field = byId("source");
const language = byId("language");
const palette = byId("palette");
const result = byId("result");
const panes = byId("panes");
const compact = matchMedia("(max-width:48rem), (pointer:coarse) and (max-height:32rem)");
const colors = matchMedia("screen and (forced-colors:none)");
const toggle = byId("live");
const paint = liveColors(field, toggle);
const editing = () => compact.matches && panes.dataset.view === "edit";
const enabled = () => paint && toggle.checked && colors.matches && !document.hidden;
const save = byId("save");
const status = byId("status");
const notice = byId("notice");
status.setAttribute("aria-hidden", "true");
document.documentElement.dataset.running = "";
field.removeAttribute("data-language");
field.removeAttribute("data-palette");
field.dataset.highlight = "off";
const reasons = {
  syntax: "The parser could not read this code. Showing font colors.",
  worker: "This browser could not start the parser. Try opening the file in a browser tab.",
  complexity: "The code is too complex for this preview. Try a shorter section.",
  size: "The preview limit is 65,536 UTF-16 units. Try a shorter section.",
  tokens: "Too many colored words. Try a shorter section.",
  time: "The parser reached its time limit. Try a shorter section.",
  characters: "The text contains a character that HTML cannot save.",
  empty: "Paste or type some code.",
};

let program;
let pending;
let timer;
let composing = false;
let sample = null;
let dirty = false;
let fastFrame;
let savedTokens;
const load = () => (program ??= workerBlob(byId("engine").textContent));
const runner = createRunner(load, publish);
enableCheck(load);

function state(key, label, message) {
  status.dataset.state = key;
  result.setAttribute("aria-busy", String(key === "pending"));
  if (status.textContent !== message) status.textContent = message;
  if (key !== "pending" && notice.textContent !== message) notice.textContent = message;
  byId("mode").textContent = label;
}

function plainPreview(reason) {
  const pre = document.createElement("pre");
  pre.className = "tintline";
  pre.dataset.palette = palette.value;
  const basic = reason === "syntax" || reason === "worker";
  if (basic) {
    const lang = language.value;
    pre.dataset.language = { jsx: "javascript", tsx: "typescript" }[lang] ?? lang;
  } else pre.dataset.highlight = "off";
  pre.textContent = reason === "size" ? reasons.size : field.value;
  result.replaceChildren(pre);
  followSource();
  return basic;
}

function fallback(reason) {
  save.disabled = true;
  const basic = plainPreview(reason);
  state(reason, basic ? "Font only" : "Plain text", reasons[reason]);
}

function followSource() {
  cancelAnimationFrame(syncFrame);
  syncFrame = requestAnimationFrame(() => {
    if (field.clientHeight && result.clientHeight) result.scrollTop = field.scrollTop;
  });
}
let syncFrame;
field.addEventListener("scroll", followSource);

function publish({ html, reason, tokens }) {
  if (!pending || pending.text !== field.value || pending.language !== language.value) return;
  if (dirty) {
    if (editing() && enabled()) paint(tokens);
    return;
  }
  if (!html) {
    fallback(Object.hasOwn(reasons, reason) ? reason : "complexity");
    return;
  }
  // The worker produces fixed markup from validated ranges and escaped text.
  const template = document.createElement("template");
  template.innerHTML = html;
  const pre = template.content.firstElementChild;
  if (pre?.textContent !== pending.text) return fallback("characters");
  pre.dataset.palette = palette.value;
  result.replaceChildren(pre);
  savedTokens = tokens;
  if (editing() && enabled()) paint(tokens);
  followSource();
  save.disabled = false;
  state("ready", "Parser", "Ready to save.");
}

function refresh(delay = 0) {
  clearTimeout(timer);
  cancelAnimationFrame(fastFrame);
  const edit = editing();
  runner.cancel(edit);
  pending = null;
  savedTokens = null;
  dirty = false;
  save.disabled = true;
  byId("lines").textContent = "";
  if (!edit || !field.textLength || field.textLength > editLimit) paint?.();
  if (field.textLength > 65_536) return fallback("size");
  const text = field.value;
  if (!text) return fallback("empty");
  const lines = text.split("\n").length;
  byId("lines").textContent = `${lines} ${lines === 1 ? "line" : "lines"}`;
  if (edit) {
    dirty = true;
    if (result.firstChild) result.replaceChildren();
    state("editing", "Editing", "Tap Preview to check and save.");
    if (!enabled() || text.length > editLimit) return;
    pending = { text, language: language.value };
    fastFrame = requestAnimationFrame(() => runner.run(text, language.value, "draft"));
    if (composing) return;
    timer = setTimeout(() => {
      cancelAnimationFrame(fastFrame);
      runner.run(text, language.value, "check");
    }, 180);
    return;
  }
  plainPreview();
  state("pending", "Checking…", "Checking code…");
  if (composing) return;
  pending = { text, language: language.value };
  timer = setTimeout(
    () =>
      runner.run(text, language.value, enabled() && text.length <= editLimit ? "view" : undefined),
    delay,
  );
}

function syncColors() {
  const active = editing() && enabled();
  field.dataset.highlight = active ? "tokens" : "off";
  if (active) field.dataset.palette = palette.value;
  else field.removeAttribute("data-palette");
  paint?.(active ? savedTokens : null);
  if (dirty || (active && !savedTokens && field.textLength <= editLimit && save.disabled))
    refresh();
}

toggle.addEventListener("change", syncColors);
colors.addEventListener("change", syncColors);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    clearTimeout(timer);
    cancelAnimationFrame(fastFrame);
    runner.close();
    paint?.();
  } else if (status.dataset.state === "pending") refresh();
  else syncColors();
});

field.addEventListener("compositionstart", () => {
  composing = true;
  refresh();
});
field.addEventListener("compositionend", () => {
  composing = false;
  refresh();
});
field.addEventListener("blur", () => {
  if (composing) {
    composing = false;
    refresh();
  }
});
field.addEventListener("input", () => {
  sample = null;
  refresh(140);
});
language.addEventListener("change", () => {
  paint?.();
  if (sample !== null && field.value === sample) {
    sample = samples[language.value];
    field.value = sample;
  }
  refresh();
});
palette.addEventListener("change", () => {
  if (editing() && enabled()) field.dataset.palette = palette.value;
  const pre = result.firstElementChild;
  if (pre) pre.dataset.palette = palette.value;
});
function setView(view) {
  panes.dataset.view = view;
  for (const id of ["edit", "preview"]) byId(id).setAttribute("aria-pressed", String(id === view));
}
// Mark the focused wide pane before a keyboard or rotation shrinks the screen.
field.addEventListener("focus", () => setView("edit"));
result.addEventListener("focus", () => setView("preview"));
for (const view of ["edit", "preview"]) {
  byId(view).addEventListener("click", () => {
    if (panes.dataset.view === view) return;
    const opening = view === "preview";
    const offset = (opening ? field : result).scrollTop;
    setView(view);
    syncColors();
    (opening ? result : field).scrollTop = offset;
  });
}
compact.addEventListener("change", syncColors);
window.addEventListener("beforeprint", () => {
  if (dirty) plainPreview();
});

save.addEventListener("click", () => {
  if (save.disabled || pending?.text !== field.value || pending?.language !== language.value) {
    refresh();
    return;
  }
  const page = `<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; font-src data:; base-uri 'none'">
<title>Code sample · Tintline Mono</title><style>${byId("sample-style").textContent}${byId("export-style").textContent}</style>
<main>${result.firstElementChild.outerHTML}${byId("license").innerHTML}</main></html>`;
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([page], { type: "text/html;charset=utf-8" }));
  link.download = `tintline-${language.value}.html`;
  document.body.append(link);
  link.click();
  link.remove();
  // Give browsers time to show a download confirmation.
  setTimeout(() => URL.revokeObjectURL(link.href), 40_000);
});

window.addEventListener("pagehide", () => {
  composing = false;
  cancelAnimationFrame(fastFrame);
  paint?.();
  cancelAnimationFrame(syncFrame);
  clearTimeout(timer);
  runner.close();
});
window.addEventListener("pageshow", (event) => {
  // History can restore form values after pageshow. Wait one task before
  // choosing a sample. Keep even an empty draft on a back/forward visit.
  timer = setTimeout(() => {
    if (!event.persisted && (!field.value || field.value === samples[language.value])) {
      sample = samples[language.value];
      field.value = sample;
    }
    refresh();
  }, 0);
});
