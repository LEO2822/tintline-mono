"""Create a static cut while keeping the source's character map and mark anchors."""

from hashlib import sha256
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.ttLib.reorderGlyphs import reorderGlyphs
from fontTools.varLib.instancer import instantiateVariableFont

from tintline.drawing import redraw

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source" / "GeistMono.ttf"
DIGEST = "87c2aff9723544a9adaea19d92e42a33705c9723624801b6e0224c2206a6af0d"
FAMILY = "Tintline Mono"
VARIABLE_FAMILY = f"{FAMILY} VF"
STYLES = {400: "Regular", 700: "Bold"}
WEB_CUTS = {
    "ASCII": range(32, 127),
    "Latin": (
        *range(32, 256),
        *range(0x300, 0x370),
        *range(0x2010, 0x203B),
        0x20AC,
    ),
}
VERSION = "0.200"
COPYRIGHT = (
    "Copyright 2024 The Geist Project Authors (https://github.com/vercel/geist-font.git)\n"
    "Copyright 2026 The Geist Project Authors (https://github.com/vercel/geist-font)\n"
    "Copyright 2026 The Tintline Mono Project Authors"
)


def _rename(font: TTFont, weight: int, family: str = FAMILY) -> None:
    style = STYLES[weight]
    ps_name = f"{family.replace(' ', '')}-{style}"
    names = font["name"]
    names.names.clear()
    for key, value in {
        0: COPYRIGHT,
        1: family,
        2: style,
        3: f"{VERSION};NONE;{ps_name}",
        4: f"{family} {style}",
        5: f"Version {VERSION}",
        6: ps_name,
        8: "The Tintline Mono Project Authors",
        9: "The Tintline Mono Project Authors, based on Geist Mono by Basement Studio, Andrés Briganti and Mateo Zaragoza",
        13: "This Font Software is licensed under the SIL Open Font License, Version 1.1.",
        14: "https://openfontlicense.org",
    }.items():
        names.setName(value, key, 3, 1, 0x409)
    font["head"].fontRevision = float(VERSION)
    font["head"].macStyle = int(weight == 700)
    os2 = font["OS/2"]
    os2.achVendID = "NONE"
    os2.fsSelection = (1 << 7) | (1 << (5 if weight == 700 else 6))
    os2.usWeightClass = weight
    font["post"].isFixedPitch = 1


def make_base(weight: int | None, coverage: str | None = None) -> TTFont:
    if sha256(SOURCE.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected source font. Check source/README.md.")
    font = TTFont(SOURCE, recalcTimestamp=False)
    if weight is not None:
        instantiateVariableFont(font, {"wght": weight}, inplace=True)
        # Subset the finished drawings. The new i and j no longer use the
        # source's dot and dotless components in the printable ASCII cut.
        redraw(font, weight)
    for table in ("GSUB", "STAT", "meta"):
        if table in font:
            del font[table]
    options = subset.Options(
        glyph_names=True,
        notdef_outline=True,
        layout_features=["mark", "mkmk"],
        recalc_timestamp=False,
    )
    cut = subset.Subsetter(options)
    cut.populate(unicodes=WEB_CUTS[coverage] if coverage else font.getBestCmap())
    cut.subset(font)
    # Windows 10 color fonts require a blank GID 1. Group the zero-width
    # marks before the fixed-width run to compress the horizontal metrics.
    order = font.getGlyphOrder()
    space = font.getBestCmap()[32]
    rest = [name for name in order if name not in {".notdef", space}]
    # Resolve lazy component indices while they still refer to the old order.
    font["glyf"].ensureDecompiled()
    chars = {name: chr(cp) for cp, name in font.getBestCmap().items()}
    words = {
        name
        for cp, name in font.getBestCmap().items()
        if chr(cp).isalnum() or chr(cp) in "_$"
    }

    def group(name):
        if coverage == "ASCII":
            # Keep both the letter and identifier classes contiguous.
            return name not in words, chars[name].isalpha(), chars[name]
        # Contiguous word classes shrink the lookup tables. Grouping accents
        # by base also lets compression reuse their outlines and deltas.
        parts = font["glyf"][name].getComponentNames(font["glyf"])
        return font["hmtx"][name][0], name in words, parts[0] if parts else ""

    reorderGlyphs(font, [".notdef", space, *sorted(rest, key=group)])
    missing = font["glyf"][".notdef"]
    missing.coordinates.translate((50, 0))
    missing.recalcBounds(font["glyf"])
    font["hmtx"][".notdef"] = (600, missing.xMin)
    if weight is None:
        _rename(font, 400, VARIABLE_FAMILY)
    else:
        _rename(font, weight)
    return font
