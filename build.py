"""Build the entire family offline, including compressed web fonts."""

from argparse import ArgumentParser
from pathlib import Path

from tintline.base import ROOT, STYLES, make_base
from tintline.drawing import redraw
from tintline.lexer import highlight


def build(output: Path) -> None:
    output.mkdir(exist_ok=True, parents=True)
    for weight, style in STYLES.items():
        font = make_base(weight)
        redraw(font, weight)
        highlight(font)
        font["post"].formatType = 3.0
        for fmt in ("ttf", "woff2"):
            file = output / f"TintlineMono-{style}.{fmt}"
            font.flavor = None if fmt == "ttf" else fmt
            font.save(file)
            print(f"{file.name}: {file.stat().st_size:,} bytes")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "fonts")
    build(parser.parse_args().output)
