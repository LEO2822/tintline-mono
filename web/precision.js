import { enableCheck } from "./device-check.js";
import { editLimit } from "./draft.js";
import { liveColors } from "./precision-colors.js";
import { createRunner, workerBlob } from "./precision-runner.js";

const byId = (id) => document.getElementById(id);
const listen = (target, event, handler) => target.addEventListener(event, handler);
const { samples, checks } = JSON.parse(byId("examples").textContent);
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
const reasons = notice.dataset;

let program;
let pending;
let timer;
let composing = false;
let sample = null;
let dirty = false;
let fastFrame;
let savedTokens;
function load() {
  program ??= workerBlob(byId("engine").textContent).catch((error) => {
    program = null;
    throw error;
  });
  return program;
}
const runner = createRunner(load, publish);
enableCheck(load, checks);

function state(key, label, message) {
  if (status.dataset.state === key && status.textContent === message) return;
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
  if (compact.matches) return;
  cancelAnimationFrame(syncFrame);
  syncFrame = requestAnimationFrame(() => {
    if (field.clientHeight && result.clientHeight) result.scrollTop = field.scrollTop;
  });
}
let syncFrame;
listen(field, "scroll", followSource);

function editNote(paused) {
  state(
    "editing",
    "Editing",
    paused
      ? "Live color paused. Tap Preview to check this code."
      : "Tap Preview to check and save.",
  );
}

function publish({ html, reason, tokens }) {
  if (!pending || pending.text !== field.value || pending.language !== language.value) return;
  if (dirty) {
    if (reason === "worker") {
      toggle.checked = false;
      syncColors();
      state("editing", "Editing", "Live color stopped. Turn it on to retry.");
      return;
    }
    if (editing() && enabled()) {
      paint(tokens);
      editNote(!tokens);
    }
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
  if (!save.disabled) save.disabled = true;
  const size = field.textLength;
  const counter = byId("lines");
  if (!edit || !size || size > editLimit) paint?.();
  if (!size || size > 65_536) {
    counter.textContent = "";
    return fallback(size ? "size" : "empty");
  }
  const text = field.value;
  let lines = 1;
  for (let i = text.indexOf("\n"); i >= 0; i = text.indexOf("\n", i + 1)) lines++;
  const label = `${lines} ${lines === 1 ? "line" : "lines"}`;
  if (counter.textContent !== label) counter.textContent = label;
  if (edit) {
    dirty = true;
    if (result.firstChild) result.replaceChildren();
    if (!enabled() || size > editLimit) return editNote(enabled());
    if (status.dataset.state !== "editing") editNote(false);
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
  if (composing || document.hidden) return;
  pending = { text, language: language.value };
  timer = setTimeout(
    () => runner.run(text, language.value, paint && text.length <= editLimit ? "view" : undefined),
    delay,
  );
}

function syncColors() {
  const active = editing() && enabled();
  // A long field can take seconds to restyle. Leave it alone behind Preview.
  if (editing() || !compact.matches) {
    field.dataset.highlight = active ? "tokens" : "off";
    if (active) field.dataset.palette = palette.value;
    else field.removeAttribute("data-palette");
  }
  paint?.(active ? savedTokens : null);
  if (dirty || (active && !savedTokens && field.textLength <= editLimit && save.disabled))
    refresh();
}

listen(toggle, "change", syncColors);
listen(colors, "change", syncColors);
listen(document, "visibilitychange", () => {
  if (document.hidden) {
    clearTimeout(timer);
    cancelAnimationFrame(fastFrame);
    runner.close();
    paint?.();
  } else if (status.dataset.state === "pending") refresh();
  else syncColors();
});

listen(field, "compositionstart", () => {
  composing = true;
  refresh();
});
listen(field, "compositionend", () => {
  composing = false;
  refresh();
});
listen(field, "blur", () => {
  if (composing) {
    composing = false;
    refresh();
  }
});
listen(field, "input", () => {
  sample = null;
  refresh(140);
});
listen(language, "change", () => {
  paint?.();
  if (sample !== null && field.value === sample) {
    sample = samples[language.value];
    field.value = sample;
  }
  refresh();
});
listen(palette, "change", () => {
  if (editing() && enabled()) field.dataset.palette = palette.value;
  const pre = result.firstElementChild;
  if (pre) pre.dataset.palette = palette.value;
});
function setView(view) {
  panes.dataset.view = view;
  for (const id of ["edit", "preview"]) byId(id).setAttribute("aria-pressed", String(id === view));
}
// Mark the focused wide pane before a keyboard or rotation shrinks the screen.
listen(field, "focus", () => setView("edit"));
listen(result, "focus", () => setView("preview"));
for (const view of ["edit", "preview"]) {
  listen(byId(view), "click", () => {
    if (panes.dataset.view === view) return;
    const opening = view === "preview";
    if (opening) {
      field.blur();
      composing = false;
    }
    const offset = (opening ? field : result).scrollTop;
    setView(view);
    syncColors();
    (opening ? result : field).scrollTop = offset;
  });
}
// A rapid resize can return to the original media query before its change
// event runs, with the focused pane changed in between.
function syncLayout() {
  if (
    (field.dataset.highlight === "tokens") !== !!(editing() && enabled()) ||
    (dirty && !editing())
  )
    syncColors();
}
listen(compact, "change", syncLayout);
listen(window, "resize", syncLayout);
listen(window, "beforeprint", () => {
  if (dirty) plainPreview();
});

listen(save, "click", () => {
  if (save.disabled || pending?.text !== field.value || pending?.language !== language.value) {
    refresh();
    return;
  }
  const page = `<!doctype html><html lang="en">${byId("export-meta").innerHTML}
<style>${byId("sample-style").textContent}${byId("export-style").textContent}</style>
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

listen(window, "pagehide", () => {
  composing = false;
  cancelAnimationFrame(fastFrame);
  paint?.();
  cancelAnimationFrame(syncFrame);
  clearTimeout(timer);
  runner.close();
});
listen(window, "pageshow", (event) => {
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
