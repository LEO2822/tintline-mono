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
    "mysql": "sql",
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
CPP_NUMBER = re.compile(r"(?:0[xX][0-9a-fA-F']+|0[bB][01']+|[0-9][0-9']*)")
JS_WORD = re.compile(r"[\w$]+")
JS_LINE = re.compile(r"[^\r\n\u2028\u2029]*")
JSX_SLASH = re.compile(r"(?<=<)/[\w$.:-]*\s*>")
OPERAND = frozenset(
    [
        "return",
        "throw",
        "case",
        "yield",
        "await",
        "void",
        "typeof",
        "delete",
        "new",
        "in",
        "of",
        "instanceof",
        "else",
        "do",
        "default",
    ]
)
CONTROL = frozenset(["if", "while", "for", "with", "switch", "catch"])
BLOCK = frozenset(["else", "do", "try", "finally"])


def _end_string(text, start, quote, language, escapes=False):
    character = language == "rust" and quote == "'"
    multiple = (
        len(quote) == 3
        or quote == "`"
        or (language in {"sql", "mysql", "rust"} and not character)
    )
    i = start + len(quote)
    while i < len(text):
        if text.startswith(quote, i):
            if language in {"sql", "mysql"} and text.startswith(quote * 2, i):
                i += 2
                continue
            return i + len(quote)
        if text[i] == "\n" and not multiple:
            break
        if (
            text[i] == "\\"
            and (language != "sql" or escapes)
            and quote != "`"
            and not (character and text.startswith("\n", i + 1))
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


def _regex_end(text, start):
    """A slash inside a character class does not close the literal."""
    i, bracket = start + 1, False
    while i < len(text) and text[i] not in "\n\r\u2028\u2029":
        ch = text[i]
        i += 1
        if ch == "\\":
            if i == len(text) or text[i] in "\n\r\u2028\u2029":
                break
            i += 1
        elif ch == "[":
            bracket = True
        elif ch == "]":
            bracket = False
        elif ch == "/" and not bracket:
            while i < len(text) and text[i] in "dgimsuvy":
                i += 1
            break
    return i


def _template_end(text, start):
    i = start + 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
        elif text[i] == "`":
            return i + 1, False
        elif text.startswith("${", i):
            return i + 2, True
        else:
            i += 1
    return len(text), False


def _jsx_slash(text, i):
    if JSX_SLASH.match(text, i):
        return True
    # A generic component can end in <List<Item> />. An arrow expression
    # such as x => />/.test(x) still starts a regex.
    if not text.startswith(("/>", "/</"), i):
        return False
    j = i
    while j and text[j - 1].isspace():
        j -= 1
    return j >= 2 and text[j - 1] == ">" and text[j - 2] != "="


def _script_tokens(text, language):
    # Numeric depths, rather than recursion, handle nested template expressions.
    templates, parentheses, blocks = [], [], []
    statement = True
    operand, control, member = True, False, False
    i = 0
    while i < len(text):
        start = i
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if text.startswith("//", i) or (i == 0 and text.startswith("#!")):
            i = JS_LINE.match(text, i).end()
            force = ch == "#" or (i < len(text) and text[i] != "\n")
            yield start, i, "comment", force
            continue
        if text.startswith("/*", i):
            i = _end_comment(text, i, False)
            yield start, i, "comment", False
            continue
        if word := JS_WORD.match(text, i):
            i = word.end()
            statement = not member and word[0] in BLOCK
            operand = not member and word[0] in OPERAND
            control = not member and word[0] in CONTROL
            member = False
            if (
                text.startswith("'", i)
                and not operand
                and word[0] not in {"from", "import", "extends", "as"}
                and text[i - 1].isalpha()
                and text[i + 1 : i + 2].isalpha()
            ):
                i += 1
            continue
        was_control, after_block = control, False
        if ch == "{":
            blocks.append(statement)
        elif ch == "}" and not (templates and templates[-1] == 0):
            after_block = bool(blocks and blocks.pop())
        statement = after_block or ch in "){;"
        control, member = False, ch == "."
        if ch in "\"'":
            i = _end_string(text, i, ch, "javascript")
            yield start, i, "string", False
            operand = False
        elif ch == "`" or (ch == "}" and templates and templates[-1] == 0):
            if ch == "}":
                templates.pop()
            i, operand = _template_end(text, i)
            if operand:
                templates.append(0)
            yield start, i, "string", operand or ch == "}"
        elif ch == "/" and operand and not _jsx_slash(text, i):
            i = _regex_end(text, i)
            yield start, i, "string", True
            operand = False
        elif ch in "+-" and text.startswith(ch * 2, i):
            i += 2
        elif ch == "!" and language == "typescript":
            i += 1
        else:
            if templates and ch in "{}":
                templates[-1] += 1 if ch == "{" else -1
            if ch == "(":
                parentheses.append(was_control)
            operand = after_block or (
                parentheses.pop()
                if ch == ")" and parentheses
                else ch in "([{:;,=!?&|~+-*/%<>^"
            )
            i += 1


def _tokens(text, language):
    if language in {"javascript", "typescript"}:
        yield from _script_tokens(text, language)
        return
    line_comment = {"python": "#", "sql": "--", "mysql": "--", "json": None}.get(
        language, "//"
    )
    mysql = language == "mysql"
    raw, closing = RAW.get(language, (None, None))
    c_family = language in {"cpp", "c"}
    quotes = '"' if language == "json" else "\"'"
    if language == "go" or mysql:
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
        elif (
            mysql
            and text.startswith("--", i)
            and i + 2 < len(text)
            and not (ord(text[i + 2]) <= 32 or text[i + 2] == "\x7f")
        ):
            kind = "plain"
            i += 1
        elif (mysql and text[i] == "#") or (
            line_comment and text.startswith(line_comment, i)
        ):
            i = _end_line(text, i, c_family)
            kind = "comment"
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
            kind = "plain" if mysql and quote == "`" else "string"
        else:
            i += 1
            continue
        yield start, i, kind, force or mysql


def regions(text, language):
    """Yield half-open ranges that need a string, comment or plain-text override."""
    for start, end, kind, force in _tokens(text, language):
        # A script change or fallback font can split even a single line.
        token = text[start:end]
        if force or not token.isascii() or not token.isprintable():
            yield start, end, kind


def render(source, language, palette="ink"):
    if language not in PROFILES or palette not in PALETTES:
        raise ValueError("Unsupported language or palette")
    if "\0" in source or re.search(r"[\ud800-\udfff]", source):
        raise ValueError("HTML cannot preserve NUL or an unpaired surrogate.")
    text = source.replace("\r\n", "\n").replace("\r", "\n")
    profile = PROFILES[language]
    output = [
        f'<pre class="tintline" data-comments="{profile}" data-language="{language}" data-palette="{palette}"><code>'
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


def sample_styles(css, language, palette):
    """Keep the shared rules and the settings used by this fixed sample."""
    values = {"palette": palette, "language": language, "comments": PROFILES[language]}

    def selected(rule):
        header = rule[1]
        if header.startswith("@font-palette-values"):
            return rule[0] if header.endswith("--tintline-" + palette) else ""
        if "[data-variable]" in header or "[data-subset=" in header:
            return ""
        settings = re.findall(r'\[data-(palette|language|comments)="(\w+)"\]', header)
        if settings and not any(values[name] == value for name, value in settings):
            return ""
        return rule[0]

    # Match only leaf rules in our own stylesheet. Media queries keep their
    # wrapping braces and the print and high-contrast overrides stay last.
    css = re.sub(
        r"((?:@font-palette-values|\.tintline)[^{}]*?)\s*\{[^{}]*\}", selected, css
    )
    return re.sub(r"\s*([{}:;,])\s*", r"\1", css).strip()


def embedded_css(face, language=None, palette=None):
    root = Path(__file__).resolve().parent
    binary = (root / "fonts" / f"TintlineMono-{face}.woff2").read_bytes()
    data = base64.b64encode(binary).decode("ascii")
    css = (root / "tintline.css").read_text(encoding="utf-8")
    common = re.sub(r"@font-face\s*\{[^}]*\}\s*", "", css)
    if language:
        common = sample_styles(common, language, palette)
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
{embedded_css(web_face(source), language, palette)}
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
        "--output", "-o", type=Path, help="Write UTF-8 HTML directly to this file."
    )
    parser.add_argument(
        "--standalone",
        action="store_true",
        help="Include the stylesheet, one embedded web font and its license.",
    )
    args = parser.parse_args()
    try:
        if args.source:
            if (
                args.output
                and args.output.exists()
                and args.output.samefile(args.source)
            ):
                parser.error("Choose an output file different from the source.")
            source = args.source.read_text(encoding="utf-8")
        else:
            sys.stdin.reconfigure(encoding="utf-8", errors="strict")
            source = sys.stdin.read()
        export = standalone if args.standalone else render
        html = export(source, args.language, args.palette)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.output:
        args.output.write_text(html + "\n", encoding="utf-8", newline="\n")
    else:
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
        print(html)


if __name__ == "__main__":
    main()
