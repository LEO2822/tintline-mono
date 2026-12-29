import { attach as large, sourceText } from "tintline-mono/editor";
import { attach, type LiveEditor, preview } from "tintline-mono/live";
import {
  type Language,
  type Palette,
  renderCode,
  renderTokens,
  type Token,
} from "tintline-mono/render";
import {
  MAX_SOURCE,
  MAX_TOKENS,
  parseCode,
  renderTokens as renderParsed,
} from "./tintline-precision.mjs";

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
const source = "const button = <Button />;";
const colors: Token[] = parseCode(source, "tsx", 250);
const output: string = renderParsed(source, colors, palette);
const limits: [65536, 10000] = [MAX_SOURCE, MAX_TOKENS];
const dialect: string = renderCode("SELECT 42", "mysql");
const baseRenderer: typeof renderParsed = renderTokens;
const otherRenderer: typeof renderTokens = renderParsed;
void [active, sample, html, markup, output, limits, dialect, baseRenderer, otherRenderer];

// @ts-expect-error A language supported by the live scanner may have no parser.
parseCode("SELECT 42", "mysql");
// @ts-expect-error Keep the time budget numeric.
parseCode("return 42;", "javascript", "100");

// @ts-expect-error Only defined color roles are accepted.
renderTokens("x", [[0, 1, "unknown"]]);

// @ts-expect-error The small editor accepts only a textarea.
attach(pre);
// @ts-expect-error Unrecognized languages must fail at compile time.
renderCode("text", "unknown");
