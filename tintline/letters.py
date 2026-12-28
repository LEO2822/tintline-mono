"""Additional Latin forms built on the family's 600-unit grid."""

from copy import deepcopy

from fontTools.ttLib import TTFont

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


def extend(font: TTFont):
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
