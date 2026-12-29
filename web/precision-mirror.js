import { editLimit } from "./draft.js";

// Older browsers can color spans but not ranges inside a native text field.
// The keyboard, selection, undo stack and scroll position all belong to the field.
export function mirror(field) {
  const layer = document.getElementById("mirror");
  const mixedDirection =
    /[\u0590-\u08ff\u200f\u202a-\u202e\u2066-\u2069\ufb1d-\ufdff\ufe70-\ufefc\u{10800}-\u{10fff}\u{1e800}-\u{1eeff}]/u;
  let last;
  let timer;
  function scroll() {
    layer.scrollTop = field.scrollTop;
    layer.scrollLeft = field.scrollLeft;
  }
  function align() {
    if (!last || timer || !field.clientWidth || !document.fonts.check('16px "Tintline Mono"')) {
      layer.hidden = true;
      return;
    }
    layer.hidden = false;
    if (layer.clientWidth !== field.clientWidth)
      layer.style.width = field.clientWidth === field.offsetWidth ? "" : `${field.clientWidth}px`;
    if (
      Math.abs(layer.scrollHeight - field.scrollHeight) > 1 ||
      Math.abs(layer.scrollWidth - field.scrollWidth) > 1
    )
      layer.hidden = true;
    else scroll();
  }
  function pause() {
    layer.hidden = true;
    clearTimeout(timer);
    timer = setTimeout(() => {
      timer = null;
      align();
    }, 110);
  }
  field.addEventListener("touchmove", pause, { passive: true });
  field.addEventListener("scroll", () => {
    if (timer) pause();
    else if (!layer.hidden) scroll();
  });
  new ResizeObserver(align).observe(field);
  document.fonts.ready.then(align);
  document.fonts.addEventListener("loadingdone", align);
  new MutationObserver(() => {
    layer.dataset.palette = field.dataset.palette;
  }).observe(field, { attributes: true, attributeFilter: ["data-palette"] });

  // Keep a single run in sync between input and the next worker reply.
  // For a paste or deletion across runs, show the native text immediately.
  field.addEventListener("input", () => {
    if (!last) return;
    if (field.textLength > editLimit || mixedDirection.test(field.value)) {
      last = null;
      layer.hidden = true;
      return;
    }
    const text = field.value;
    let at = 0;
    for (const node of layer.children) {
      const end = at + node.textContent.length;
      if (last.slice(at, end) !== text.slice(at, end) || !node.nextSibling) {
        const to = end + text.length - last.length;
        if (to >= at && last.slice(end) === text.slice(to)) {
          node.textContent = text.slice(at, to);
          last = text;
          align();
          return;
        }
        break;
      }
      at = end;
    }
    last = null;
    layer.hidden = true;
  });

  return (tokens) => {
    last = null;
    const text = tokens?.length && field.value;
    if (!text || mixedDirection.test(text)) {
      layer.hidden = true;
      layer.replaceChildren();
      return;
    }
    let at = 0;
    let n = 0;
    function write(end, role = "") {
      if (at === end) return;
      let node = layer.children[n++];
      if (!node) {
        node = document.createElement("span");
        layer.append(node);
      }
      const part = text.slice(at, end);
      if (node.textContent !== part) node.textContent = part;
      if (node.dataset.token !== role) node.dataset.token = role;
      at = end;
    }
    for (const [from, to, role] of tokens) {
      write(from);
      write(to, role);
    }
    write(text.length);
    while (layer.childElementCount > n) layer.lastChild.remove();
    last = text;
    layer.dataset.palette = field.dataset.palette;
    align();
  };
}
