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
