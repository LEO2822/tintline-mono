import { attach, preview } from "./live.js";

window.Tintline = { attach, preview };
for (const field of document.querySelectorAll(
  ".tintline-live > textarea.tintline[data-language]",
)) {
  attach(field);
}
