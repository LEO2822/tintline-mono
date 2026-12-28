import { ScanIndex } from "./incremental.js";
import { lineStarts, model, parts } from "./view.js";

function idle(run) {
  if (globalThis.requestIdleCallback && globalThis.cancelIdleCallback) {
    const ticket = requestIdleCallback(run, { timeout: 80 });
    return () => cancelIdleCallback(ticket);
  }
  const ticket = setTimeout(run, 16);
  return () => clearTimeout(ticket);
}

// A field owns at most one pending scan. During a far scroll the native text
// remains visible until the scanner has reached the end of the new viewport.
export function background(repaint, signal, queue = idle, now = () => performance.now()) {
  let current, cancel;
  signal.addEventListener("abort", () => {
    current = null;
    cancel?.();
  });
  return (text, language) => {
    cancel?.();
    cancel = null;
    const previous = current;
    current = null;
    if (text.length <= 16384) return model(text, language);
    const starts = lineStarts(text);
    if (!starts) return null;
    const scan = new ScanIndex(text, language, previous);
    current = scan;
    let waiting = 0;
    const doc = {
      starts,
      view(first, last) {
        const from = starts[first];
        const stop = starts[last] === undefined ? text.length : starts[last] - 1;
        if (scan.end < stop) {
          const until = now() + 3;
          scan.advance(stop, () => now() >= until);
        }
        waiting = scan.end < stop ? stop : 0;
        if (waiting || !scan.count || scan.count > 25000) return null;
        return parts(text, scan.between(from, stop), from, stop);
      },
    };
    function step(deadline) {
      if (current !== scan) return;
      cancel = null;
      const until = now() + 4;
      scan.advance(
        text.length,
        () => now() >= until || (!deadline?.didTimeout && deadline?.timeRemaining() < 1),
      );
      if (scan.count > 25000) {
        doc.disabled = true;
        repaint();
        return;
      }
      if (waiting && scan.end >= waiting) {
        waiting = 0;
        repaint();
      }
      if (scan.end < text.length) cancel = queue(step);
    }
    cancel = queue(step);
    return doc;
  };
}
