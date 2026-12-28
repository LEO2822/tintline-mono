export type Language =
  "c" | "cpp" | "go" | "javascript" | "json" | "python" | "rust" | "sql" | "typescript";
export type Palette = "auto" | "clay" | "duplex" | "ink" | "lagoon" | "paper" | "signal";

/** Return an escaped, preformatted code block for use with tintline.css. */
export function renderCode(source: string, language: Language, palette?: Palette): string;
