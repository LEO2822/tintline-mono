"""Build the entire family offline, including compressed web fonts."""

from argparse import ArgumentParser
from io import BytesIO
from pathlib import Path

from fontTools.ttLib.woff2 import WOFF2FlavorData

from tintline.base import ROOT, STYLES, WEB_CUTS, make_base
from tintline.color import share_layers
from tintline.lexer import highlight
from tintline.variable import make_variable


def compressed(font, *, subset):
    font.flavor = "woff2"
    font.flavorData = WOFF2FlavorData(transformedTables={"glyf", "loca", "hmtx"})
    # For small alphabets either first use or glyph order can compress best.
    # Keep the shorter lossless encoding without changing the glyphs or rules.
    candidates = []
    for first_use in (False, True) if subset else (False,):
        share_layers(font, first_use=first_use)
        stream = BytesIO()
        font.save(stream)
        candidates.append(stream.getvalue())
    return min(candidates, key=len)


def build(output: Path) -> None:
    output.mkdir(exist_ok=True, parents=True)
    for style in [*STYLES.values(), *WEB_CUTS, "Variable"]:
        cut = style if style in WEB_CUTS else None
        if style == "Variable":
            font = make_variable()
        else:
            weight = 700 if style == "Bold" else 400
            font = make_base(weight, cut)
        # The tiny web cut uses CSS to pick features and palettes. It can
        # skip the optional menu labels while keeping the same settings.
        highlight(font, labels=cut != "ASCII")
        if cut == "ASCII":
            # Printable ASCII has no combining marks or positioning lookups.
            del font["GDEF"], font["GPOS"]
        # Several variant sets are only used as classes by contextual rules.
        font["GSUB"].prune_lookups()
        font["post"].formatType = 3.0
        for fmt in ("woff2",) if cut else ("woff2", "ttf"):
            file = output / f"TintlineMono-{style}.{fmt}"
            if fmt == "woff2":
                file.write_bytes(compressed(font, subset=bool(cut)))
            else:
                font.flavor = font.flavorData = None
                font.save(file)
            print(f"{file.name}: {file.stat().st_size:,} bytes")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "fonts")
    build(parser.parse_args().output)
