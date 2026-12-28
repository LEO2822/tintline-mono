"""Additional Latin forms built on the family's 600-unit grid."""

from copy import deepcopy

from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

from tintline.drawing import extra_drawings

ACCENTS = {
    "Ĕ": ("Ě", "\u0306"),
    "ĕ": ("ě", "\u0306"),
    "Ĭ": ("Ĩ", "\u0306"),
    "ĭ": ("ĩ", "\u0306"),
    "Ŏ": ("Ô", "\u0306"),
    "ŏ": ("ô", "\u0306"),
    "Ǔ": ("Û", "\u030c"),
    "ǔ": ("û", "\u030c"),
    "Ȟ": ("Ĥ", "\u030c"),
    "ȟ": ("ĥ", "\u030c"),
}
SLASHED = {"Ǿ": ("Ó", "Ø"), "ǿ": ("ó", "ø")}
SHARED = {"ĸ": "к", "ʻ": "‘"}


def extend(font: TTFont, weight: int):
    cmap = font.getBestCmap()
    outlines = font["glyf"]
    variations = font["gvar"].variations if "gvar" in font else None

    def add(letter, glyph, deltas):
        if ord(letter) in cmap:
            raise ValueError(f"Duplicate letter {letter}")
        name = f"uni{ord(letter):04X}"
        for table in font["cmap"].tables:
            if table.isUnicode():
                table.cmap[ord(letter)] = name
        outlines[name] = glyph
        font["GDEF"].table.GlyphClassDef.classDefs[name] = 1
        glyph.recalcBounds(outlines)
        font["hmtx"][name] = (600, glyph.xMin)
        if variations is not None:
            variations[name] = deltas

    def copy_of(source):
        name = cmap[ord(source)]
        deltas = deepcopy(variations[name]) if variations is not None else []
        return deepcopy(outlines[name]), deltas

    # Matching composites already include position deltas for every weight.
    for char, (source, accent) in ACCENTS.items():
        glyph, deltas = copy_of(source)
        glyph.components[1].glyphName = cmap[ord(accent)]
        if char == "ȟ":
            # The caron would cross the left cell boundary at heavy weights.
            glyph.components[1].x += 20
        add(char, glyph, deltas)
    for char, (source, slashed) in SLASHED.items():
        glyph, deltas = copy_of(source)
        slash = outlines[cmap[ord(slashed)]].components[1]
        glyph.components.append(deepcopy(slash))
        for delta in deltas:
            delta.coordinates.insert(2, (0, 0))
        add(char, glyph, deltas)
    for char, source in SHARED.items():
        add(char, *copy_of(source))

    for char, glyph in extra_drawings(weight):
        add(char, glyph, [])
    for char, base, donor in [("Ǯ", "Ʒ", "Ž"), ("ǯ", "ʒ", "ž")]:
        glyph, deltas = copy_of(donor)
        glyph.components[0].glyphName = cmap[ord(base)]
        add(char, glyph, deltas)

    def pair(letter, *pieces):
        pen = TTGlyphPen(outlines)
        for char, sx, sy, dx, dy in pieces:
            pen.addComponent(cmap[ord(char)], (sx, 0, 0, sy, dx, dy))
        add(letter, pen.glyph(), [])

    pair("Ĳ", ("I", 0.5, 1, 0, 0), ("J", 0.5625, 1, 280, 0))
    pair("ĳ", ("i", 0.5, 1, 0, 0), ("j", 0.5625, 1, 280, 0))
    for letter, base in [("Ŀ", "L"), ("ŀ", "l")]:
        pair(letter, (base, 1, 1, 0, 0), (".", 0.75, 0.75, 252, 267))
    pair("ŉ", ("n", 0.8125, 1, 115, 0), (",", 0.6875, 0.75, -107, 611))
