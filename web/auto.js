import { attach } from "./live.js";

window.Tintline = { attach };
for (const field of document.querySelectorAll(
  ".tintline-live > textarea.tintline[data-language]",
)) {
  attach(field);
}
