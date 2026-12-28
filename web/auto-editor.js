import { attach, preview, sourceText } from "./editor.js";

// Upgrade only the standalone demo's unedited field. Never replace a form
// control, move focus, or switch editing surfaces while someone is typing.
function surface(field) {
  if (
    !field.matches('textarea[data-fast-paste][wrap="off"]') ||
    field.matches(
      ":disabled,[readonly],[form],[autofocus],[minlength],[maxlength],[required],[contenteditable]",
    ) ||
    field.form ||
    field.name ||
    field.labels.length ||
    field === document.activeElement ||
    field.defaultValue !== field.value ||
    !matchMedia("(pointer: fine)").matches
  )
    return field;
  const editor = document.createElement("pre");
  editor.setAttribute("contenteditable", "plaintext-only");
  if (sourceText(editor) === null) return field;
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
