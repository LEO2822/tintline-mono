import { expect, test } from "bun:test";
import { background } from "../web/background.js";
import { model, visible } from "../web/view.js";

function field() {
  const events = new AbortController();
  const queue = new Set();
  let draws = 0;
  let now = 0;
  const build = background(
    () => draws++,
    events.signal,
    (step) => {
      queue.add(step);
      return () => queue.delete(step);
    },
    () => {
      now += 5;
      return now;
    },
  );
  const drain = () => {
    let steps = 0;
    while (queue.size) {
      expect(queue.size).toBe(1);
      const step = queue.values().next().value;
      queue.delete(step);
      step({ timeRemaining: () => 0 });
      if (++steps > 400) throw new Error("No progress");
    }
    return steps;
  };
  return { events, queue, build, drain, draws: () => draws };
}

const text = `${"x = 3 / 2;\n".repeat(9000)}/*\nline\n*/\n`;

test("show native text until the requested rows are ready", () => {
  const control = field();
  const doc = control.build(text, "javascript");
  expect(doc.view(9000, 9004)).toBeNull();
  expect(control.drain()).toBeGreaterThan(5);
  expect(control.draws()).toBe(1);
  expect(doc.view(9000, 9004)).toEqual(visible(model(text, "javascript"), 9000, 9004));
  const newText = text.replace("3 /", "44 /");
  const changed = control.build(newText, "javascript");
  expect(changed.view(9000, 9004)).toEqual(doc.view(9000, 9004));
  expect(control.drain()).toBe(1);
});

test("older idle callbacks cannot repaint after edits, switches or teardown", () => {
  const control = field();
  for (const next of [text, text.slice(94), "/*\nhi */", "x".repeat(25000)]) {
    control.build(text, "javascript").view(9000, 9004);
    const old = control.queue.values().next().value;
    control.build(next, "rust");
    old();
    control.drain();
    expect(control.draws()).toBe(0);
  }
  control.build(text, "javascript").view(9000, 9004);
  const old = control.queue.values().next().value;
  control.events.abort();
  expect(control.queue.size).toBe(0);
  old();
  expect(control.draws()).toBe(0);
  expect(control.queue.size).toBe(0);
});

test("regional limits discard the active layer even when reached offscreen", () => {
  const control = field();
  const doc = control.build('x="é";\n'.repeat(16000) + '"é""é"\n'.repeat(6000), "json");
  expect(doc.view(0, 1)).toEqual([["x="], ['"é"', "string"], [";"]]);
  control.drain();
  expect(doc.disabled).toBe(true);
  expect(control.draws()).toBe(1);
  expect(doc.view(0, 1)).toBeNull();
  for (const value of ["\n".repeat(25000), "x".repeat(8200), `${text}אב`]) {
    expect(control.build(value, "rust")).toBeNull();
  }
  expect(control.queue.size).toBe(0);
});
