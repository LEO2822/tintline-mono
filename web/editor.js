import { background } from "./background.js";
import { attach as connect } from "./live.js";

export { preview } from "./live.js";

// Chromium inserts a final placeholder BR when the caret needs an empty line.
// Pasted newlines may instead be literal characters in a text node.
export function sourceText(field) {
  if (field instanceof HTMLTextAreaElement) return field.value;
  if (
    !(field instanceof HTMLPreElement) ||
    field.contentEditable !== "plaintext-only" ||
    !navigator.userAgentData?.brands?.some(({ brand }) => brand === "Chromium")
  )
    return null;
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
  field.setAttribute("writingsuggestions", "false");
  field.translate = false;
  const changes = new MutationObserver(schedule);
  changes.observe(field, { subtree: true, characterData: true });
  signal.addEventListener("abort", () => changes.disconnect());
  // Browser rich-text copies can include the transparent overlay color and
  // convert nonbreaking spaces. Keep the exact selected characters instead.
  function copy(event) {
    if (!event.isTrusted || event.defaultPrevented) return;
    const selected = getSelection();
    const data = event.clipboardData ?? event.dataTransfer;
    if (!data || selected.isCollapsed) return;
    if (!field.contains(selected.anchorNode) || !field.contains(selected.focusNode)) {
      // Let the browser serialize a page selection with the real text color.
      const layer = field.previousElementSibling;
      if (layer?.matches(".tintline-layer") && selected.containsNode(field, true)) {
        layer.hidden = true;
        schedule();
      }
      return;
    }
    data.clearData("text/html");
    data.setData("text/plain", selected.toString());
    if (event.clipboardData) {
      event.preventDefault();
      // The browser's editing command keeps cut in the native undo history.
      if (event.type === "cut") document.execCommand("delete");
    }
  }
  for (const type of ["copy", "cut", "dragstart"])
    (type === "copy" ? document : field).addEventListener(type, copy, { signal });
  function read() {
    const text = sourceText(field) ?? "";
    // A literal final newline without a placeholder has no painted row.
    // Exclude it only from layout. The public text and the DOM stay intact.
    return text.endsWith("\n") && field.lastChild.nodeName !== "BR" ? text.slice(0, -1) : text;
  }
  return { build, read };
}

export function attach(field) {
  return connect(field, { configure });
}
