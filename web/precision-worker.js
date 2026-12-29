import { parseCode, renderTokens } from "./precision-api.js";

self.onmessage = ({ data: { source, language } }) => {
  try {
    const tokens = parseCode(source, language);
    self.postMessage({ html: renderTokens(source, tokens) });
  } catch (error) {
    const reason = error instanceof SyntaxError ? "syntax" : error.message;
    self.postMessage({ reason });
  }
};
