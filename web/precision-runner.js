// The compressed program lives in the page. No requests leave the device.
export async function workerBlob(base64) {
  const bytes = Uint8Array.from(atob(base64), (ch) => ch.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Blob([await new Response(stream).arrayBuffer()], { type: "text/javascript" });
}

// Only one parse can be in flight. Keep a warm worker for the next edit but
// stop an obsolete job immediately, including one stuck inside a parser step.
export function createRunner(load, show, timeout = 1500) {
  let revision = 0;
  let worker;
  let busy = false;
  let timer;
  function stop() {
    worker?.terminate();
    worker = undefined;
    busy = false;
  }

  function cancel() {
    revision++;
    clearTimeout(timer);
    if (busy) stop();
  }

  function close() {
    cancel();
    stop();
  }

  async function run(source, language) {
    cancel();
    const current = revision;
    function finish(result, failed = false) {
      if (current !== revision) return;
      revision++;
      clearTimeout(timer);
      busy = false;
      if (failed) stop();
      show(result);
    }
    timer = setTimeout(() => finish({ reason: "time" }, true), timeout);
    try {
      if (!worker) {
        const blob = await load();
        if (current !== revision) return;
        const url = URL.createObjectURL(blob);
        try {
          worker = new Worker(url);
        } finally {
          URL.revokeObjectURL(url);
        }
      }
      busy = true;
      worker.onmessage = ({ data }) => finish(data);
      worker.onerror = worker.onmessageerror = () => finish({ reason: "worker" }, true);
      worker.postMessage({ source, language });
    } catch {
      finish({ reason: "worker" }, true);
    }
  }

  return { run, cancel, close };
}
