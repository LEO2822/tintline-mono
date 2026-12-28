import { background } from "./background.js";
import { attach as connect } from "./live.js";

export { preview } from "./live.js";

// Chromium inserts a final placeholder BR when the caret needs an empty line.
// Pasted newlines may instead be literal characters in a text node.
export function sourceText(field) {
  if (field instanceof HTMLTextAreaElement) return field.value;
  if (!(field instanceof HTMLPreElement) || field.contentEditable !== "plaintext-only") return null;
  let text = "";
  for (const child of field.childNodes) {
    if (child.nodeType === Node.TEXT_NODE) text += child.data;
    else if (child.nodeName !== "BR") return null;
    else if (child.nextSibling) text += "\n";
  }
  return text;
}

function configure(field, schedule, signal) {
  const build = background(schedule, signal);
  if (field instanceof HTMLTextAreaElement) return { build };
  if (sourceText(field) === null) throw new TypeError("Expected a plain-text editor");
  const changes = new MutationObserver(schedule);
  changes.observe(field, { subtree: true, characterData: true });
  signal.addEventListener("abort", () => changes.disconnect());
  return { build, read: () => sourceText(field) ?? "" };
}

export function attach(field) {
  return connect(field, { configure });
}
