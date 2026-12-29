export type Language =
  "c" | "cpp" | "go" | "javascript" | "json" | "mysql" | "python" | "rust" | "sql" | "typescript";
export type Palette = "auto" | "clay" | "duplex" | "ink" | "lagoon" | "paper" | "signal";

/** Return an escaped, preformatted code block for use with tintline.css. */
export function renderCode(source: string, language: Language, palette?: Palette): string;

export type Role = "keyword" | "string" | "comment" | "number" | "call" | "type" | "value";
/** The end is exclusive. Both offsets count UTF-16 code units in the original string. */
export type Token = readonly [start: number, end: number, role: Role];
/** Render non-overlapping tokens with tintline.css and tintline-tokens.css. */
export function renderTokens(source: string, tokens: readonly Token[], palette?: Palette): string;
