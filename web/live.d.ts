export interface LiveEditor {
  readonly active: boolean;
  /** Repaint after assigning value or calling setRangeText. Returns false in native mode. */
  refresh(): boolean;
  /** Remove the layer and all attached listeners. */
  destroy(): void;
}

export function attach(field: HTMLTextAreaElement): LiveEditor;
