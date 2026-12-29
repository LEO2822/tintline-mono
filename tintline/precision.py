"""Bundle optional parsers separately from the font and live helper."""

import json
import subprocess
from base64 import b64encode
from hashlib import sha256
from html import escape

from zopfli.gzip import compress

from codeblock import embedded_css, license_details
from tintline.base import ROOT
from tintline.color import Role
from tintline.vocabulary import RUST, SCRIPT, TYPESCRIPT
from tintline.words import PYTHON, PYTHON_TYPES, TYPES, VALUES


def draft_words():
    """Share the font's vocabulary with the offline typing pass."""
    kinds = dict.fromkeys((TYPES + " " + PYTHON_TYPES).split(), "type")
    kinds.update(dict.fromkeys(VALUES.split(), "value"))
    return {
        name: {key: kinds.get(key, "keyword") for key in words.split()}
        for name, words in (
            ("javascript", SCRIPT),
            ("typescript", TYPESCRIPT),
            ("python", PYTHON),
            ("rust", RUST),
        )
    }


def bundle_script(entry, *, module=False):
    defines = []
    if entry == "precision-worker":
        words = json.dumps(draft_words(), separators=(",", ":"))
        defines = [
            "--define",
            "import.meta.compact=false",
            "--define",
            f"import.meta.words={words}",
        ]
    return subprocess.check_output(
        [
            "bun",
            "build",
            f"web/{entry}.js",
            "--target=browser",
            "--format=esm" if module else "--format=iife",
            "--minify",
            *defines,
        ],
        cwd=ROOT,
    ).decode("utf-8")


def parser_notices():
    return (ROOT / ".work/grammars/notices.txt").read_text(encoding="utf-8")


def parser_module():
    notices = parser_notices()
    if "*/" in notices:
        raise ValueError("Invalid parser notice")
    return f"/*\n{notices}*/\n" + bundle_script("precision-api", module=True)


def styles(path):
    css = subprocess.check_output(["bun", "build", "--minify", path], cwd=ROOT).decode(
        "utf-8"
    )
    if "</style" in css.lower():
        raise ValueError("Cannot inline stylesheet")
    return css


def highlight_styles():
    """Use the same roles and custom properties as the exported code."""
    rules = "".join(
        f"textarea::highlight(tl-{name}){{color:var(--tl-{name})}}"
        for name in (role.name.lower() for role in Role)
    )
    return f"@media screen and (forced-colors:none){{{rules}}}"


def editor_examples():
    data = json.loads(
        (ROOT / "web/precision-examples.json").read_text(encoding="utf-8")
    )
    return json.dumps(
        {
            "samples": {key: "\n".join(v["lines"]) for key, v in data.items()},
            "checks": [[key, *v["check"]] for key, v in data.items()],
        },
        separators=(",", ":"),
    ).replace("<", "\\u003c")


def portable_precision():
    page = (ROOT / "web/precision.html").read_text(encoding="utf-8")
    mark = (ROOT / "mark.svg").read_text(encoding="utf-8").strip()
    # Spend the compression time at build time. Browsers still read ordinary
    # gzip. Use the platform-neutral OS byte in the fixed ten-byte header.
    packed = compress(bundle_script("precision-worker").encode(), numiterations=5)
    compressed = b64encode(packed[:9] + b"\xff" + packed[10:]).decode("ascii")
    script = bundle_script("precision")
    if "</script" in script.lower() or "\r" in script:
        raise ValueError("Cannot inline parser controller")
    digest = b64encode(sha256(script.encode()).digest()).decode("ascii")
    shared = embedded_css("Regular") + styles("tintline-tokens.css")
    replacements = {
        "__SCRIPT__": digest,
        "<!-- MARK -->": mark.replace("<svg ", '<svg aria-hidden="true" '),
        "<!-- FONT -->": license_details(),
        "<!-- NOTICES -->": escape(parser_notices()),
        '<link rel="stylesheet" href="tintline-tokens.css">': f'<style id="sample-style">{shared}</style>',
        '<link rel="stylesheet" href="precision.css">': f"<style>{styles('web/precision.css')}{highlight_styles()}</style>",
        '<link rel="stylesheet" href="sample.css">': f'<style id="export-style" media="not all">{styles("web/sample.css")}</style>',
        '<script id="engine" type="application/octet-stream"></script>': (
            f'<script id="engine" type="application/octet-stream">{compressed}</script>'
        ),
        '<script id="examples" type="application/json"></script>': (
            f'<script id="examples" type="application/json">{editor_examples()}</script>'
        ),
        '<script src="precision.js"></script>': f"<script>{script}</script>",
    }
    for key, value in replacements.items():
        if page.count(key) != 1:
            raise ValueError(f"Expected one {key} in the editor")
        page = page.replace(key, value)
    return page
