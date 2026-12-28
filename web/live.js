import { painter } from "./paint.js";

export { preview } from "./paint.js";

const instances = new WeakMap();

// Neither API dispatches input. Keep hooks local to this field and preserve
// accessors installed by the host application.
function track(field, name, key, schedule, signal) {
  const read = Object.getOwnPropertyDescriptor;
  const write = Object.defineProperty;
  const own = read(field, name);
  let descriptor = own;
  for (let target = field; !descriptor; ) {
    target = Object.getPrototypeOf(target);
    if (!target) return false;
    descriptor = read(target, name);
  }
  const original = descriptor[key];
  if (typeof original !== "function" || (own && !own.configurable)) return false;
  function changed(...args) {
    const result = original.apply(this, args);
    schedule();
    return result;
  }
  write(field, name, { ...descriptor, enumerable: !!own?.enumerable, [key]: changed });
  signal.addEventListener("abort", () => {
    if (read(field, name)?.[key] !== changed) return;
    if (own) write(field, name, own);
    else Reflect.deleteProperty(field, name);
  });
  return true;
}

export function attach(field, { configure } = {}) {
  const previous = instances.get(field);
  if (previous) return previous;
  const events = new AbortController();
  const { signal } = events;
  const { read, build } = configure?.(field, schedule, signal) ?? {};
  if (!read && !(field instanceof HTMLTextAreaElement)) throw new TypeError("Expected textarea");
  const host = field.parentElement;
  const { layer, draw } = painter(field, read, build);
  let frame,
    timer,
    composing = false;
  const listen = (target, type, handler = schedule) =>
    target?.addEventListener(type, handler, { signal });
  const capable = matchMedia("screen and (forced-colors: none) and (pointer: fine)");
  const tracked =
    read ||
    (Object.isExtensible(field) &&
      track(field, "value", "set", schedule, signal) &&
      track(field, "setRangeText", "value", schedule, signal));

  function refresh() {
    cancelAnimationFrame(frame);
    frame = 0;
    let ok = false;
    try {
      ok = !!(
        !composing &&
        tracked &&
        capable.matches &&
        !signal.aborted &&
        field.isConnected &&
        field.parentElement === host &&
        host?.classList.contains("tintline-live") &&
        draw()
      );
    } finally {
      layer.hidden = !ok;
    }
    return ok;
  }
  function schedule() {
    if (!frame && !signal.aborted) frame = requestAnimationFrame(refresh);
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
    listen(field, event);
  listen(field.form, "reset");
  listen(window, "pageshow");
  listen(window, "resize");
  // A replacement stylesheet may finish loading fonts without a loadingdone event.
  const fontsReady = () => document.fonts.ready.then(schedule);
  listen(document.fonts, "loading", fontsReady);
  fontsReady();
  listen(capable, "change");
  listen(matchMedia("(prefers-color-scheme: dark)"), "change");
  const resize = new ResizeObserver(schedule);
  const changes = new MutationObserver(schedule);
  for (const node of [field, host]) {
    if (!node) continue;
    resize.observe(node);
    changes.observe(node, { attributes: true, childList: true });
  }
  const controller = {
    refresh,
    get active() {
      return !layer.hidden;
    },
    destroy() {
      if (signal.aborted) return;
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
