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
  if (typeof original !== "function" || own?.configurable === false) return false;
  function changed(...args) {
    schedule();
    return original.apply(this, args);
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
  let frame, timer, paused;
  const listen = (target, type, handler = schedule) =>
    target?.addEventListener(type, handler, { signal, passive: true });
  const fine = matchMedia("(pointer: fine)");
  const touch = () => !read && !fine.matches && field.dataset.multiline === "on";
  const tracked =
    read ||
    (Object.isExtensible(field) &&
      track(field, "value", "set", schedule, signal) &&
      track(field, "setRangeText", "value", schedule, signal));

  function refresh() {
    cancelAnimationFrame(frame);
    frame = 0;
    let ok;
    try {
      ok =
        !paused &&
        tracked &&
        (fine.matches || (touch() && field.textLength <= 65536)) &&
        !signal.aborted &&
        field.parentElement === host &&
        host?.matches(".tintline-live") &&
        draw();
      return !!ok;
    } finally {
      layer.hidden = !ok;
    }
  }
  function schedule() {
    if (!frame && !signal.aborted) frame = requestAnimationFrame(refresh);
  }
  function pause(wait) {
    paused = layer.hidden = true;
    clearTimeout(timer);
    if (wait)
      timer = setTimeout(() => {
        paused = false;
        schedule();
      }, 100);
  }
  // Phone keyboards may compose every word. Keep painting the unmodified
  // textarea, but yield to native scrolling while a finger moves the text.
  const resume = () => (paused ? pause(true) : schedule());
  listen(field, "compositionstart", () => !touch() && pause());
  listen(field, "compositionend", resume);
  listen(field, "blur", resume);
  listen(field, "touchmove", () => touch() && pause(true));
  listen(field, "scroll", () => (paused && touch() ? pause(true) : schedule()));
  listen(field, "input");
  listen(field, "change");
  listen(field.form, "reset");
  listen(window, "pageshow");
  listen(window, "resize");
  // A replacement stylesheet may finish loading fonts without a loadingdone event.
  const fontsReady = () => document.fonts.ready.then(schedule);
  listen(document.fonts, "loading", fontsReady);
  fontsReady();
  listen(fine, "change");
  listen(matchMedia("(forced-colors:none)"), "change");
  const resize = new ResizeObserver(schedule);
  const changes = new MutationObserver(schedule);
  for (const node of host ? [field, host] : [field]) {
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
