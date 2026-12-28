import { profiles, regions } from "./scan.js";
import { maxLength, model, parts, visible } from "./view.js";

const metrics =
  "fontFamily fontSize fontWeight fontStyle fontStretch fontVariationSettings lineHeight letterSpacing wordSpacing tabSize textRendering webkitFontSmoothing".split(
    " ",
  );
const px = (n) => `${n}px`;

function shown(style) {
  return style.visibility === "visible" && style.opacity === "1" && style.display !== "none";
}

function ready(field, style) {
  const family = style.fontFamily;
  const primary = family.split(",")[0].replaceAll('"', "");
  return (
    style.getPropertyValue("--tintline-live").trim() === "1" &&
    style.getPropertyValue("--tintline-ink").trim() &&
    field.dataset.palette &&
    field.offsetParent === field.parentElement &&
    field.clientWidth &&
    field.clientHeight &&
    shown(style) &&
    style.direction === "ltr" &&
    ["left", "start"].includes(style.textAlign) &&
    style.writingMode === "horizontal-tb" &&
    style.textIndent === "0px" &&
    style.textTransform === "none" &&
    style.textShadow === "none" &&
    (!style.webkitTextFillColor || style.webkitTextFillColor === style.color) &&
    !parseFloat(style.webkitTextStrokeWidth) &&
    style.transform === "none" &&
    (!style.zoom || style.zoom === "1" || style.zoom === "normal") &&
    style.whiteSpace === "pre" &&
    primary.startsWith("Tintline ") &&
    document.fonts.check(`${style.fontWeight} ${style.fontSize} ${family}`) &&
    [...document.fonts].some((f) => f.status === "loaded" && primary === f.family)
  );
}

function fragment(runs) {
  const content = document.createDocumentFragment();
  for (const [text, kind] of runs) {
    if (!kind) content.append(text);
    else {
      const token = document.createElement("span");
      token.dataset.tintline = kind;
      token.textContent = text;
      content.append(token);
    }
  }
  return content;
}

export function preview(text, language) {
  if (typeof text !== "string" || typeof language !== "string")
    throw new TypeError("Expected strings");
  if (text.length > 65536) return null;
  const ranges = regions(text, language, 1000);
  return ranges && fragment(parts(text, ranges, 0, text.length));
}

export function painter(field, read, build = model) {
  const layer = document.createElement("div");
  layer.className = "tintline-layer";
  layer.setAttribute("aria-hidden", "true");
  layer.inert = true;
  layer.translate = false;
  layer.hidden = true;
  // Changing only color avoids re-shaping every row on Chromium.
  if (navigator.userAgentData?.brands?.some(({ brand }) => brand === "Chromium"))
    layer.dataset.fill = "";
  const ink = document.createElement("div");
  ink.className = "tintline";
  layer.append(ink);
  let text, lang, doc, first, last;
  function draw() {
    if (
      (!read && field.wrap !== "off") ||
      field.disabled ||
      field.textLength > maxLength ||
      field.dataset.highlight === "off" ||
      field.dataset.multiline === "off" ||
      !Object.hasOwn(profiles, field.dataset.language)
    )
      return false;
    const value = read ? read() : field.value;
    const language = field.dataset.language;
    if (value !== text || lang !== language) {
      doc = build(value, language);
      text = value;
      lang = language;
      first = -1;
    }
    if (!doc || doc.disabled) return false;
    const style = getComputedStyle(field);
    if (!ready(field, style)) return false;
    const top = parseFloat(style.paddingTop),
      bottom = parseFloat(style.paddingBottom);
    const line = parseFloat(style.lineHeight),
      height = field.clientHeight;
    const count = doc.starts.length;
    const step = field.scrollHeight > height ? (field.scrollHeight - top - bottom) / count : line;
    // Some engines change rounding precision partway down very tall fields.
    if (
      !line ||
      (!Number.isInteger(line) && field.scrollHeight > 131072) ||
      Math.abs(step - line) > 0.05 + 1 / count
    )
      return false;
    const start = Math.max(0, Math.floor(field.scrollTop / step) - 3);
    const end = Math.min(count, start + Math.ceil(height / step) + 7);
    if (start >= end) return false;
    if (first !== start || last !== end) {
      const runs = doc.view ? doc.view(start, end) : visible(doc, start, end);
      if (!runs) return false;
      ink.replaceChildren(fragment(runs));
      first = start;
      last = end;
    }
    for (const key of metrics) ink.style[key] = style[key];
    ink.dataset.palette = field.dataset.palette;
    ink.dataset.comments = field.dataset.comments ?? "";
    ink.dataset.language = lang;
    ink.style.top = px(top + start * step - field.scrollTop);
    ink.style.left = px(parseFloat(style.paddingLeft) - field.scrollLeft);
    Object.assign(layer.style, {
      top: px(field.offsetTop + field.clientTop),
      left: px(field.offsetLeft + field.clientLeft),
      width: px(field.clientWidth),
      height: px(height),
    });
    if (layer.nextSibling !== field) field.before(layer);
    // A site's stronger color rule must never leave two copies of the text.
    layer.hidden = false;
    return (
      getComputedStyle(field).color === "rgba(0, 0, 0, 0)" &&
      shown(getComputedStyle(layer)) &&
      shown(getComputedStyle(ink))
    );
  }
  return { layer, draw };
}
