import { regions } from "./scan.js";

export const maxLength = 524288;

// Beyond these limits the field keeps its native font-only behavior.
export function lineStarts(text) {
  if (
    !text ||
    text.length > maxLength ||
    /[\u0590-\u08ff\u200e\u200f\u2028-\u202e\u2066-\u2069\ufb1d-\ufdff\ufe70-\ufeff]/.test(text)
  )
    return null;
  const starts = [0];
  let start = 0;
  while (true) {
    const end = text.indexOf("\n", start);
    if ((end < 0 ? text.length : end) - start > 8192 || starts.length > 25000) return null;
    if (end < 0) break;
    start = end + 1;
    starts.push(start);
  }
  return starts;
}

export function model(text, language) {
  const starts = lineStarts(text);
  if (!starts) return null;
  const ranges = regions(text, language, 25000);
  return ranges?.length ? { text, starts, ranges } : null;
}

// Both line and token intervals are half-open. A range may begin long before
// the visible rows and end long after them.
export function visible({ text, starts, ranges }, first, last) {
  const stop = last < starts.length ? starts[last] - 1 : text.length;
  return parts(text, ranges, starts[first], stop);
}

export function parts(text, ranges, at, stop) {
  if (stop - at > 65536) return null;
  const result = [];
  let low = 0,
    high = ranges.length;
  while (low < high) {
    const middle = (low + high) >>> 1;
    if (ranges[middle][1] <= at) low = middle + 1;
    else high = middle;
  }
  for (let n = low; n < ranges.length && ranges[n][0] < stop; n++) {
    if (n - low >= 1000) return null;
    const [from, to, kind] = ranges[n];
    if (from > at) result.push([text.slice(at, from)]);
    const end = Math.min(to, stop);
    if (end > at) result.push([text.slice(Math.max(at, from), end), kind]);
    at = end;
  }
  if (at < stop) result.push([text.slice(at, stop)]);
  return result;
}
