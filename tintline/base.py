"""Create a static cut while keeping the source's character map and mark anchors."""

from hashlib import sha256
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source" / "GeistMono.ttf"
DIGEST = "87c2aff9723544a9adaea19d92e42a33705c9723624801b6e0224c2206a6af0d"
FAMILY = "Tintline Mono"
VARIABLE_FAMILY = f"{FAMILY} Variable"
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
VERSION = "0.100"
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
        names.setName(value, key, 1, 0, 0)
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
    missing = font["glyf"][".notdef"]
    missing.coordinates.translate((50, 0))
    missing.recalcBounds(font["glyf"])
    font["hmtx"][".notdef"] = (600, missing.xMin)
    if weight is None:
        _rename(font, 400, VARIABLE_FAMILY)
    else:
        _rename(font, weight)
    return font
