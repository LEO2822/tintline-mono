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
  // Browser rich-text copies can include the transparent overlay color and
  // convert nonbreaking spaces. Keep the exact selected characters instead.
  function copy(event) {
    if (!event.isTrusted || event.defaultPrevented) return;
    const selected = getSelection();
    const data = event.clipboardData ?? event.dataTransfer;
    if (
      !data ||
      selected.isCollapsed ||
      !field.contains(selected.anchorNode) ||
      !field.contains(selected.focusNode)
    )
      return;
    data.clearData("text/html");
    data.setData("text/plain", selected.toString());
    if (event.clipboardData) {
      event.preventDefault();
      // The browser's editing command keeps cut in the native undo history.
      if (event.type === "cut") document.execCommand("delete");
    }
  }
  for (const type of ["copy", "cut", "dragstart"]) field.addEventListener(type, copy, { signal });
  return { build, read: () => sourceText(field) ?? "" };
}

export function attach(field) {
  return connect(field, { configure });
}
