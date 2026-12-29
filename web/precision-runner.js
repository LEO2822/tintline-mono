// The compressed program lives in the page. No requests leave the device.
export async function workerBlob(base64) {
  const bytes = Uint8Array.from(atob(base64), (ch) => ch.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Blob([await new Response(stream).arrayBuffer()], { type: "text/javascript" });
}

// Preview requests preempt old work. During typing, keep at most one active
// request and the latest replacement. New edits never extend the timeout.
export function createRunner(load, show, timeout = 1500) {
  let revision = 0;
  let worker;
  let busy = false;
  let queued;
  let obsolete;
  let timer;
  function stop() {
    worker?.terminate();
    worker = undefined;
    busy = false;
  }

  function cancel(keepWarm = false) {
    queued = null;
    if (keepWarm && busy) {
      obsolete = true;
      return;
    }
    revision++;
    clearTimeout(timer);
    if (busy) stop();
  }

  function close() {
    cancel();
    stop();
  }

  async function run(source, language, mode) {
    if (mode && busy) {
      queued = [source, language, mode];
      return;
    }
    cancel();
    busy = true;
    obsolete = false;
    const current = revision;
    function finish(result, failed = false) {
      if (current !== revision) return;
      revision++;
      clearTimeout(timer);
      busy = false;
      if (failed) {
        stop();
        // A queued keystroke cannot repair a failed worker. Let the editor
        // suspend live checks until the user explicitly retries.
        if (queued || (!obsolete && (mode === "draft" || mode === "check"))) {
          queued = null;
          return show({ reason: "worker" });
        }
      }
      if (queued) run(...queued);
      else if (!obsolete) show(result);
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
      worker.onmessage = ({ data }) => finish(data);
      worker.onerror = worker.onmessageerror = () => finish({ reason: "worker" }, true);
      worker.postMessage(mode ? { source, language, mode } : { source, language });
    } catch {
      finish({ reason: "worker" }, true);
    }
  }

  return { run, cancel, close };
}
