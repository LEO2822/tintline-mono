"""Bundle optional parsers separately from the font and live helper."""

import subprocess

from tintline.base import ROOT


def bundle_script(entry, *, module=False):
    return subprocess.check_output(
        [
            "bun",
            "build",
            f"web/{entry}.js",
            "--target=browser",
            "--format=esm" if module else "--format=iife",
            "--minify",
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
