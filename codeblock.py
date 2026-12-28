"""Render plain HTML with hints for tokens that can cross shaping boundaries."""

import argparse
import base64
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
CPP_NUMBER = re.compile(r"(?:0[xX][\da-fA-F']+|\d[\d']*)")


def _end_string(text, start, quote, language, escapes=False):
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
            and (language != "sql" or escapes)
            and not (quote == "`" and language == "go")
        ):
            i += 1
        i += 1
    return min(i, len(text))


def _end_line(text, start, splice):
    end = text.find("\n", start)
    while splice and end >= 0 and text[start:end].rstrip(" \t").endswith("\\"):
        start = end + 1
        end = text.find("\n", start)
    return len(text) if end < 0 else end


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
    c_family = language in {"cpp", "c"}
    script = language in {"javascript", "typescript"}
    quotes = '"' if language == "json" else "\"'"
    if language in {"javascript", "typescript", "go"}:
        quotes += "`"
    i = 0
    while i < len(text):
        start = i
        force = False
        # A separator in 1'000 or 0xF'F must not start a character literal.
        if (
            c_family
            and text[i].isdigit()
            and (not i or not (text[i - 1].isalnum() or text[i - 1] == "_"))
            and (number := CPP_NUMBER.match(text, i))
        ):
            i = number.end()
            continue
        if raw and (opening := raw.match(text, i)):
            delimiter = closing.format(opening.group(1))
            end = text.find(delimiter, opening.end())
            i = len(text) if end < 0 else end + len(delimiter)
            kind, force = "string", True
        elif line_comment and text.startswith(line_comment, i):
            i = _end_line(text, i, c_family)
            kind = "comment"
        elif script and i == 0 and text.startswith("#!"):
            i = _end_line(text, i, False)
            kind, force = "comment", True
        elif (
            language == "sql"
            and text[i] in "Ee"
            and text.startswith("'", i + 1)
            and (not i or not (text[i - 1].isalnum() or text[i - 1] in "_$"))
        ):
            i = _end_string(text, i + 1, "'", language, escapes=True)
            kind, force = "string", True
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


def web_face(text):
    if text.isascii():
        return "ASCII"
    return "Latin" if all(ord(ch) <= 255 for ch in text) else "Regular"


def embedded_css(face):
    root = Path(__file__).resolve().parent
    binary = (root / "fonts" / f"TintlineMono-{face}.woff2").read_bytes()
    data = base64.b64encode(binary).decode("ascii")
    css = (root / "tintline.css").read_text(encoding="utf-8")
    common = re.sub(r"@font-face\s*\{[^}]*\}\s*", "", css)
    return (
        '@font-face{font-family:"Tintline Mono";'
        f'src:url("data:font/woff2;base64,{data}") format("woff2")}}\n{common}'
    )


def license_details():
    license_text = Path(__file__).with_name("OFL.txt").read_text(encoding="utf-8")
    return (
        "<details><summary>Tintline Mono · Font license</summary>"
        f"<pre>{escape(license_text)}</pre></details>"
    )


def standalone(source, language, palette="ink"):
    block = render(source, language, palette)
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Code sample · Tintline Mono</title>
<style>
{embedded_css(web_face(source))}
:root {{ color-scheme: light dark; font: 100%/1.6 system-ui, sans-serif; }}
body {{ max-width: 58rem; margin: 5vw auto; padding: 0 4vw; }}
pre.tintline {{ font-size: 1rem; overflow: auto; padding: 1.3em; border-radius: .55em; tab-size: 4; }}
details {{ font-size: .8rem; }}
summary {{ cursor: pointer; }}
details pre {{ white-space: pre-wrap; overflow-wrap: anywhere; }}
</style>
<main>
{block}
{license_details()}
</main>
</html>"""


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
    parser.add_argument(
        "--standalone",
        action="store_true",
        help="Include the stylesheet, one embedded web font and its license.",
    )
    args = parser.parse_args()
    source = (
        args.source.read_text(encoding="utf-8") if args.source else sys.stdin.read()
    )
    export = standalone if args.standalone else render
    print(export(source, args.language, args.palette))


if __name__ == "__main__":
    main()
