"""Render plain HTML with hints for tokens that can cross shaping boundaries."""

import argparse
import re
import sys
from html import escape
from pathlib import Path

PROFILES = {
    "python": "python",
    "sql": "sql",
    "rust": "rust",
    "javascript": "c",
    "typescript": "c",
    "c": "c",
    "cpp": "c",
    "go": "c",
    "json": "c",
}
PALETTES = ("auto", "duplex", "ink", "paper", "clay", "lagoon", "signal")
RAW = {
    "rust": (re.compile(r'(?<!\w)[bc]?r(#{0,255})"'), '"{}'),
    "cpp": (re.compile(r'(?<!\w)(?:u8|[uUL])?R"([^\s()\\]{0,16})\('), '){}"'),
    "sql": (re.compile(r"(?<![\w$])(\$(?:[^\W\d]\w*)?\$)"), "{}"),
}


def _end_string(text, start, quote, language):
    multiple = len(quote) == 3 or quote == "`" or language in {"sql", "rust"}
    i = start + len(quote)
    while i < len(text):
        if text.startswith(quote, i):
            if language == "sql" and text.startswith(quote * 2, i):
                i += 2
                continue
            return i + len(quote)
        if text[i] == "\n" and not multiple:
            break
        if (
            text[i] == "\\"
            and language != "sql"
            and not (quote == "`" and language == "go")
        ):
            i += 1
        i += 1
    return min(i, len(text))


def _end_comment(text, start, nested):
    i = start + 2
    depth = 1
    while i < len(text):
        if text.startswith("*/", i):
            depth -= 1
            i += 2
            if not depth:
                break
        elif nested and text.startswith("/*", i):
            depth += 1
            i += 2
        else:
            i += 1
    return i


def regions(text, language):
    """Yield the half-open ranges that need explicit string or comment color."""
    line_comment = {"python": "#", "sql": "--", "json": None}.get(language, "//")
    raw, closing = RAW.get(language, (None, None))
    quotes = '"' if language == "json" else "\"'"
    if language in {"javascript", "typescript", "go"}:
        quotes += "`"
    i = 0
    while i < len(text):
        start = i
        force = False
        if raw and (opening := raw.match(text, i)):
            delimiter = closing.format(opening.group(1))
            end = text.find(delimiter, opening.end())
            i = len(text) if end < 0 else end + len(delimiter)
            kind, force = "string", True
        elif line_comment and text.startswith(line_comment, i):
            i = text.find("\n", i)
            if i < 0:
                i = len(text)
            kind = "comment"
        elif language not in {"python", "json"} and text.startswith("/*", i):
            nested = language in {"rust", "sql"}
            i = _end_comment(text, i, nested)
            force = nested and text.find("/*", start + 2, i) >= 0
            kind = "comment"
        elif text[i] in quotes:
            quote = text[i]
            if (
                language == "rust"
                and quote == "'"
                and i + 1 < len(text)
                and (text[i + 1].isalnum() or text[i + 1] == "_")
                and not text.startswith("'", i + 2)
            ):
                i += 1
                continue
            if language == "python" and text.startswith(quote * 3, i):
                quote *= 3
                force = True
            i = _end_string(text, i, quote, language)
            kind = "string"
        else:
            i += 1
            continue
        # A script change or fallback font can split even a single line.
        token = text[start:i]
        if force or not token.isascii() or "\n" in token or "\t" in token:
            yield start, i, kind


def render(source, language, palette="ink"):
    if language not in PROFILES or palette not in PALETTES:
        raise ValueError("Unsupported language or palette")
    text = source.replace("\r\n", "\n").replace("\r", "\n")
    profile = PROFILES[language]
    output = [
        f'<pre class="tintline" data-comments="{profile}" data-palette="{palette}"><code>'
    ]
    pos = 0
    for start, end, kind in regions(text, language):
        output.append(escape(text[pos:start], quote=False))
        output.append(
            f'<span data-tintline="{kind}">{escape(text[start:end], quote=False)}</span>'
        )
        pos = end
    output.append(escape(text[pos:], quote=False))
    output.append("</code></pre>")
    return "".join(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source",
        nargs="?",
        type=Path,
        help="UTF-8 file, or omit to read from standard input",
    )
    parser.add_argument("--language", "-l", choices=PROFILES, required=True)
    parser.add_argument("--palette", choices=PALETTES, default="ink")
    args = parser.parse_args()
    source = (
        args.source.read_text(encoding="utf-8") if args.source else sys.stdin.read()
    )
    print(render(source, args.language, args.palette))


if __name__ == "__main__":
    main()
