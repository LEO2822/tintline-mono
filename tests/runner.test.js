import { afterEach, beforeEach, expect, test } from "bun:test";
import { gzipSync } from "node:zlib";
import { createRunner, workerBlob } from "../web/precision-runner.js";

const original = globalThis.Worker;
let workers;
let outcomes;
let runner;

beforeEach(() => {
  workers = [];
  outcomes = [];
  globalThis.Worker = class {
    constructor(url) {
      expect(url.startsWith("blob:")).toBe(true);
      workers.push(this);
    }
    postMessage(data) {
      this.sent = data;
    }
    terminate() {
      this.closed = true;
    }
  };
  runner = createRunner(
    () => new Blob([""]),
    (result) => outcomes.push(result),
  );
});

afterEach(() => {
  runner.close();
  globalThis.Worker = original;
});

test("the offline program round-trips compressed Unicode", async () => {
  const code = "const text = '🌱';";
  const blob = await workerBlob(gzipSync(code).toString("base64"));
  expect(blob.type).toBe("text/javascript");
  expect(await blob.text()).toBe(code);
});

test("a new edit stops pending work and suppresses stale results", async () => {
  await runner.run("first", "jsx");
  const [old] = workers;
  await runner.run("second", "tsx");
  expect(old.closed).toBe(true);
  old.onmessage({ data: { html: "old" } });
  old.onerror();
  expect(outcomes).toEqual([]);
  expect(workers[1].sent).toEqual({ source: "second", language: "tsx" });
  workers[1].onmessage({ data: { html: "new" } });
  await runner.run("third", "rust");
  expect(workers.length).toBe(2);
  runner.close();
  workers[1].onmessage({ data: { html: "late" } });
  expect(workers[1].closed).toBe(true);
  expect(outcomes).toEqual([{ html: "new" }]);
});

test("late startup, blocked workers and stalled code never replace a newer job", async () => {
  const job = runner.run("init", "javascript");
  runner.cancel();
  await job;
  expect(workers).toHaveLength(0);
  await runner.run("code", "python");
  workers[0].onmessageerror();
  expect(workers[0].closed).toBe(true);
  expect(outcomes).toEqual([{ reason: "worker" }]);

  const done = Promise.withResolvers();
  runner = createRunner(() => new Blob([""]), done.resolve, 5);
  await runner.run("stalled", "typescript");
  expect(await done.promise).toEqual({ reason: "time" });
  expect(workers[1].closed).toBe(true);
});

test("a failed decompression leaves the application usable", async () => {
  runner = createRunner(
    () => Promise.reject(new Error("corrupted program")),
    (r) => outcomes.push(r),
  );
  await runner.run("code", "tsx");
  expect(outcomes).toEqual([{ reason: "worker" }]);
  expect(workers).toHaveLength(0);
});

test("rapid edits reuse one worker and keep only the latest text", async () => {
  await runner.run("first", "tsx", "draft");
  const [worker] = workers;
  const stale = worker.onmessage;
  for (let n = 1; n <= 100; n++) {
    runner.cancel(true);
    await runner.run(String(n), "tsx", "draft");
  }
  expect(worker.sent.source).toBe("first");
  stale({ data: { tokens: [] } });
  expect(worker.sent).toEqual({ source: "100", language: "tsx", mode: "draft" });
  stale({ data: { reason: "syntax" } });
  expect(workers).toHaveLength(1);
  expect(outcomes).toBeEmpty();
  worker.onmessage({ data: { tokens: [[0, 3, "number"]] } });
  expect(outcomes).toEqual([{ tokens: [[0, 3, "number"]] }]);
});

test("discarding an edit also drops its queued follow-up", async () => {
  await runner.run("typing", "jsx", "draft");
  runner.run("latest", "jsx", "check");
  runner.cancel(true);
  workers[0].onmessage({ data: { reason: "syntax" } });
  expect(outcomes).toBeEmpty();
  expect(workers[0].sent.source).toBe("typing");
  await runner.run("ready", "jsx");
  expect(workers).toHaveLength(1);
  expect(workers[0].sent).toEqual({ source: "ready", language: "jsx" });
});

test("a stalled typing job drops all queued work until a manual retry", async () => {
  const next = Promise.withResolvers();
  runner = createRunner(() => new Blob([""]), next.resolve, 20);
  await runner.run("stalled", "javascript", "check");
  runner.run("obsolete", "javascript", "draft");
  runner.run("last", "python", "draft");
  expect(await next.promise).toEqual({ reason: "worker" });
  expect(workers).toHaveLength(1);
  expect(workers[0].closed).toBe(true);
  await runner.run("retry", "python", "view");
  expect(workers[1].sent.source).toBe("retry");
});

test("a discarded worker failure never suspends a later session", async () => {
  await runner.run("first", "javascript", "draft");
  runner.cancel(true);
  workers[0].onerror();
  await runner.run("new", "python", "check");
  workers[1].onmessage({ data: { tokens: [] } });
  expect(outcomes).toEqual([{ tokens: [] }]);
});

test("a preview cuts ahead of queued edits even during worker startup", async () => {
  const program = Promise.withResolvers();
  runner = createRunner(
    () => program.promise,
    (result) => outcomes.push(result),
  );
  const first = runner.run("1", "jsx", "draft");
  runner.run("11", "jsx", "check");
  const preview = runner.run("12", "jsx");
  program.resolve(new Blob([""]));
  await Promise.all([first, preview]);
  expect(workers).toHaveLength(1);
  expect(workers[0].sent).toEqual({ source: "12", language: "jsx" });
  workers[0].onmessage({ data: { html: "preview" } });
  expect(outcomes).toEqual([{ html: "preview" }]);
});
