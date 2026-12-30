export type Language = "javascript" | "typescript" | "jsx" | "tsx" | "python" | "rust";
export type Palette = "auto" | "clay" | "duplex" | "ink" | "lagoon" | "paper" | "signal";
export type Role = "keyword" | "string" | "comment" | "number" | "call" | "type" | "value";
/** Half-open UTF-16 range in the unchanged source, including any CRLF pairs. */
export type Token = readonly [start: number, end: number, role: Role];

export const MAX_SOURCE: 65536;
export const MAX_TOKENS: 10000;

/** Return all colors or throw. The optional time budget is in milliseconds. */
export function parseCode(source: string, language: Language, budget?: number): Token[];
/** Return escaped HTML for use with tintline.css and tintline-tokens.css. */
export function renderTokens(source: string, tokens: readonly Token[], palette?: Palette): string;
