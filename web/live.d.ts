import type { Language } from "./render.js";

export interface LiveEditor {
  readonly active: boolean;
  /** Repaint immediately, for example after changing layout. Returns false in native mode. */
  refresh(): boolean;
  /** Remove the layer and all attached listeners. */
  destroy(): void;
}

export function attach(field: HTMLTextAreaElement): LiveEditor;

/** Build a read-only preview from plain text. Returns null over the preview limits. */
export function preview(text: string, language: Language): DocumentFragment | null;
