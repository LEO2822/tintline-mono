import { attach as large, sourceText } from "tintline-mono/editor";
import { attach, type LiveEditor, preview } from "tintline-mono/live";
import {
  type Language,
  type Palette,
  renderCode,
  renderTokens,
  type Token,
} from "tintline-mono/render";

const field = document.createElement("textarea");
const pre = document.createElement("pre");
pre.contentEditable = "plaintext-only";
const smallEditor: LiveEditor = attach(field);
const active: boolean = smallEditor.active && smallEditor.refresh();
smallEditor.destroy();

const editor: LiveEditor = large(pre);
const plain: string | null = sourceText(pre);
const language: Language = "typescript";
const palette: Palette = "paper";
const sample: DocumentFragment | null = preview(plain ?? field.value, language);
const html: string = renderCode(plain ?? "", language, palette);
const parsed: readonly Token[] = [[0, 3, "keyword"]];
const markup: string = renderTokens("let name", parsed, "clay");
editor.destroy();
void [active, sample, html, markup];

// @ts-expect-error Only defined color roles are accepted.
renderTokens("x", [[0, 1, "unknown"]]);

// @ts-expect-error The small editor accepts only a textarea.
attach(pre);
// @ts-expect-error Unrecognized languages must fail at compile time.
renderCode("text", "unknown");
