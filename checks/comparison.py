"""Compare two unconfigured fonts against the same text and independent lexers."""

from argparse import ArgumentParser
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

from checks.accuracy import code_samples
from checks.benchmark import FONT, identity
from checks.examples import report, samples
from tests.shaping import Shape
from tintline.color import Role

# The demo's palette labels are blank. Restrict the mapping to the measured build.
DEMO = "c615ddc52e1d5af6b2e8cb4e6f984ab309ddbe6cd4e98615c227da8a53e84ab8"
ROLES = (
    Role.COMMENT,
    Role.STRING,
    Role.NUMBER,
    Role.KEYWORD,
    Role.TYPE,
    Role.CALL,
    Role.VALUE,
    None,  # punctuation and operators
)


class DemoFont:
    def __init__(self, path):
        if identity(path)["sha256"] != DEMO:
            raise ValueError(
                "Expected the Geist Mono Highlight TTF with SHA-256 " + DEMO
            )
        self.font = hb.Font(hb.Face(path.read_bytes()))
        self.colors_by_id = {}
        with TTFont(path) as font:
            for record in font["COLR"].table.BaseGlyphList.BaseGlyphPaintRecord:
                # Each composite stacks themes over a foreground fallback.
                # At the default axes only one theme layer has nonzero alpha.
                paint = record.Paint.Paint
                while paint.SourcePaint.Alpha == 0:
                    paint = paint.BackdropPaint
                solid = paint.SourcePaint
                if solid.Alpha != 1:
                    raise ValueError("Unexpected blend between themes")
                self.colors_by_id[font.getGlyphID(record.BaseGlyph)] = ROLES[
                    solid.PaletteIndex
                ]
        for text, token, role in (
            ("/* note */", "note", Role.COMMENT),
            ('return "ok";', "ok", Role.STRING),
            ("return 42;", "42", Role.NUMBER),
            ("const a = 1;", "const", Role.KEYWORD),
            ("def hi(x: int) -> str:", "int", Role.TYPE),
            ("print(True)", "print", Role.CALL),
            ("let b = true;", "true", Role.VALUE),
            ("return 42;", ";", None),
        ):
            start = text.index(token)
            if self.colors(text)[start : start + len(token)] != [role] * len(token):
                raise ValueError(f"Palette mapping failed for {token!r}")

    def colors(self, text):
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(self.font, buffer, {})
        return [self.colors_by_id.get(item.codepoint) for item in buffer.glyph_infos]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="Local Geist Mono Highlight TTF")
    parser.add_argument("--archive", type=Path, help="Locked Pygments source archive")
    options = parser.parse_args()
    demo = DemoFont(options.reference)
    with TTFont(FONT) as font:
        tintline = Shape(font)
    print("Geist Mono Highlight", DEMO)
    print("Tintline Mono Regular", identity(FONT)["sha256"])
    files = list(samples(options.archive) if options.archive else code_samples(False))
    for label, shape in [
        ("Geist Mono Highlight", demo),
        ("Tintline Mono Regular", tintline),
    ]:
        print("\n" + label)
        report(
            shape,
            files,
            hints=False,
            auto=True,
            sql_lexer="postgresql" if options.archive else "sql",
        )


if __name__ == "__main__":
    main()
