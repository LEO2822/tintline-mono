import { attach, preview, sourceText } from "./editor.js";

// Upgrade only the standalone demo's unedited field. Never replace a form
// control, move focus, or switch editing surfaces while someone is typing.
function surface(field) {
  if (
    !field.hasAttribute("data-fast-paste") ||
    field.form ||
    field.name ||
    field.disabled ||
    field.readOnly ||
    field === document.activeElement ||
    field.defaultValue !== field.value ||
    !matchMedia("(pointer: fine)").matches ||
    !navigator.userAgentData?.brands?.some(({ brand }) => brand === "Chromium")
  )
    return field;
  const editor = document.createElement("pre");
  editor.setAttribute("contenteditable", "plaintext-only");
  if (editor.contentEditable !== "plaintext-only") return field;
  for (const { name, value } of field.attributes) editor.setAttribute(name, value);
  editor.setAttribute("role", "textbox");
  editor.setAttribute("aria-multiline", "true");
  editor.setAttribute("writingsuggestions", "false");
  editor.translate = false;
  editor.textContent = field.value;
  if (field.value.endsWith("\n")) editor.append(document.createElement("br"));
  field.replaceWith(editor);
  return editor;
}

window.Tintline = { attach, preview, sourceText };
for (const field of document.querySelectorAll(".tintline-live > textarea.tintline[data-language]"))
  attach(surface(field));
