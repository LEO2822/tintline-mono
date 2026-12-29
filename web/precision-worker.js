import { draft, editLimit, rangeLimit } from "./draft.js";
import { parseCode, renderTokens } from "./precision-api.js";

const words = import.meta.words;
let previous;

self.onmessage = ({ data: { source, language, mode } }) => {
  const editing = mode === "draft" || mode === "check";
  const rough = () => ({ tokens: draft(source, language, words, previous), draft: true });
  try {
    if (editing && source.length > editLimit) throw new RangeError("size");
    if (mode === "draft") return self.postMessage(rough());
    const tokens = parseCode(source, language, editing ? 80 : 300);
    previous =
      source.length <= editLimit && tokens.length <= rangeLimit
        ? { text: source, language, tokens }
        : null;
    if (editing) return self.postMessage({ tokens: previous?.tokens });
    const html = renderTokens(source, tokens);
    self.postMessage(mode === "view" ? { html, tokens: previous?.tokens } : { html });
  } catch (error) {
    const reason = error instanceof SyntaxError ? "syntax" : error.message;
    if (editing && reason === "syntax") return self.postMessage(rough());
    self.postMessage({ reason });
  }
};
