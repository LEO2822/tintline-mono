import type { LiveEditor } from "./live.js";

export { preview } from "./live.js";

/** Attach the editor with incremental scans and idle work for large inputs. */
export function attach(field: HTMLTextAreaElement | HTMLPreElement): LiveEditor;

/** Read an enhanced editor, or return null for unsupported markup. */
export function sourceText(field: HTMLTextAreaElement | HTMLPreElement): string | null;
