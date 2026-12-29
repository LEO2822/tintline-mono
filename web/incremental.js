import { regions } from "./scan.js";

const stride = 2048;

// Use native string comparisons and whole values so undo, resets, programmatic
// edits and replacements do not depend on a particular sequence of input events.
function changed(before, after) {
  const size = Math.min(before.length, after.length);
  let first = 0;
  while (first + stride <= size && after.startsWith(before.slice(first, first + stride), first))
    first += stride;
  while (first < size && before[first] === after[first]) first++;
  let same = 0;
  while (
    same + stride <= size - first &&
    after.startsWith(
      before.slice(before.length - same - stride, before.length - same),
      after.length - same - stride,
    )
  )
    same += stride;
  while (same < size - first && before.at(-same - 1) === after.at(-same - 1)) same++;

  // A JSX closing tag may look across whitespace for its final >. Include
  // the preceding nonempty row, even when the edit is after blank lines.
  while (first && /\s/.test(before[first - 1])) first--;
  const start = first ? before.lastIndexOf("\n", first - 1) + 1 : 0;
  // A self-closing slash can look back over blank lines to a generic
  // component or an arrow. Do not reuse a checkpoint inside that gap.
  while (same && /[\s>]/.test(after[after.length - same])) same--;
  const line = after.indexOf("\n", after.length - same);
  return [start, line < 0 ? Infinity : line + 1];
}

function snapshot(state, offset) {
  if (!state) return null;
  const [, statement, operand, control, member, templates, parens, blocks] = state;
  if (templates.length + parens.length + blocks.length > 128) return null;
  return [
    offset,
    statement,
    operand,
    control,
    member,
    templates.slice(),
    parens.slice(),
    blocks.slice(),
  ];
}

function agrees(left, right) {
  if (!left || !right) return false;
  for (let i = 1; i < 5; i++) if (left[i] !== right[i]) return false;
  for (let i = 5; i < 8; i++) {
    const a = left[i],
      b = right[i];
    if (a.length !== b.length || a.some((value, n) => value !== b[n])) return false;
  }
  return true;
}

// Each chunk ends between tokens. Its ranges use the original positions plus
// a shift, so inserting near the top never rewrites thousands of later tokens.
export class ScanIndex {
  chunks = [];
  end = 0;
  scanned = 0;
  count = 0;
  #task = {};
  #previous;
  #next = 0;
  #shift = 0;

  constructor(text, language, previous) {
    this.text = text;
    this.language = language;
    if (!previous || previous.language !== language || previous.count > 25000) return;
    const [first, last] = changed(previous.text, text);
    const chunks = previous.chunks;
    let keep = 0;
    while (keep < chunks.length && chunks[keep].end <= first) keep++;
    while (keep && !chunks[keep - 1].state) keep--;
    for (let i = 0; i < keep; i++) this.#append(chunks[i]);
    if (keep) this.#task.resume = snapshot(chunks[keep - 1].state, this.end);
    if (previous.end !== previous.text.length || last === Infinity) return;
    this.#shift = text.length - previous.text.length;
    // Retain only the data, never the old editor or its chain of previous versions.
    this.#previous = chunks;
    while (this.#next < chunks.length && chunks[this.#next].end + this.#shift < last) this.#next++;
  }

  #append(chunk) {
    this.count += chunk.ranges.length;
    this.chunks.push(chunk);
    this.end = chunk.end;
  }

  advance(stop, shouldYield) {
    stop = Math.min(stop, this.text.length);
    while (this.end < stop && this.count <= 25000) {
      const prior = this.#previous;
      while (prior && this.#next < prior.length && prior[this.#next].end + this.#shift <= this.end)
        this.#next++;
      const target = prior?.[this.#next];
      // A small insertion can push the next checkpoint just past the normal
      // step. Finish that chunk in one pass instead of making a tiny fragment.
      const boundary = target ? target.end + this.#shift : Infinity;
      this.#task.until = boundary <= this.end + stride * 1.5 ? boundary : this.end + stride;
      const ranges = regions(this.text, this.language, 25000 - this.count, true, this.#task);
      if (!ranges) {
        this.count = 25001;
        this.#previous = null;
        return;
      }
      const end = this.#task.resume?.[0] ?? this.text.length;
      this.scanned += end - this.end;
      const state = snapshot(this.#task.resume, end);
      this.#append({ end, state, ranges, shift: 0 });
      if (target && end === boundary && agrees(state, target.state)) {
        for (let i = this.#next + 1; i < prior.length; i++) {
          const old = prior[i];
          this.#append({ ...old, end: old.end + this.#shift, shift: old.shift + this.#shift });
        }
      }
      if (this.end === this.text.length) this.#previous = null;
      if (shouldYield?.()) return;
    }
  }

  between(start, stop) {
    if (this.count > 25000 || this.end < stop) return null;
    const matches = [];
    for (const { end, shift, ranges } of this.chunks) {
      if (end <= start) continue;
      for (const [from, to, kind] of ranges) {
        if (from + shift >= stop) return matches;
        if (to + shift > start) matches.push([from + shift, to + shift, kind]);
      }
      if (end >= stop) break;
    }
    return matches;
  }
}
