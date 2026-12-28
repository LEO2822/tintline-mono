import type { LiveEditor } from "./live.js";

export { preview } from "./live.js";

/** Attach a textarea, or a plaintext-only pre in a supported Chromium context. */
export function attach(field: HTMLTextAreaElement | HTMLPreElement): LiveEditor;

/** Read an enhanced editor, or return null for unsupported markup. */
export function sourceText(field: HTMLTextAreaElement | HTMLPreElement): string | null;
