import { painter } from "./paint.js";

const instances = new WeakMap();
export function attach(field) {
  if (instances.has(field)) return instances.get(field);
  if (!(field instanceof HTMLTextAreaElement)) throw new TypeError("Expected a textarea");
  const host = field.parentElement;
  const { layer, draw } = painter(field);
  let frame,
    timer,
    composing = false;
  const events = new AbortController();
  const listen = (target, type, handler) =>
    target?.addEventListener(type, handler, { signal: events.signal });

  function refresh() {
    cancelAnimationFrame(frame);
    frame = 0;
    let ok = false;
    try {
      ok = Boolean(
        !composing &&
          !events.signal.aborted &&
          field.isConnected &&
          field.parentElement === host &&
          host?.classList.contains("tintline-live") &&
          draw(),
      );
    } finally {
      layer.hidden = !ok;
    }
    return ok;
  }
  function schedule() {
    if (!frame && !events.signal.aborted) frame = requestAnimationFrame(refresh);
  }
  listen(field, "compositionstart", () => {
    clearTimeout(timer);
    composing = layer.hidden = true;
  });
  listen(field, "compositionend", () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      composing = false;
      schedule();
    }, 120);
  });
  for (const event of ["input", "scroll", "focus", "change", "selectionchange"])
    listen(field, event, schedule);
  listen(field.form, "reset", schedule);
  listen(window, "pageshow", schedule);
  listen(window, "resize", schedule);
  listen(document.fonts, "loadingdone", schedule);
  listen(matchMedia("(forced-colors: active)"), "change", schedule);
  listen(matchMedia("(pointer: fine)"), "change", schedule);
  listen(matchMedia("(prefers-color-scheme: dark)"), "change", schedule);
  const resize = new ResizeObserver(schedule);
  resize.observe(field);
  if (host) resize.observe(host);
  const changes = new MutationObserver(schedule);
  changes.observe(field, { attributes: true, childList: true });
  if (host) changes.observe(host, { childList: true, attributes: true });
  const controller = {
    refresh,
    get active() {
      return !layer.hidden;
    },
    destroy() {
      if (events.signal.aborted) return;
      events.abort();
      cancelAnimationFrame(frame);
      clearTimeout(timer);
      resize.disconnect();
      changes.disconnect();
      layer.hidden = true;
      layer.remove();
      instances.delete(field);
    },
  };
  instances.set(field, controller);
  schedule();
  return controller;
}
