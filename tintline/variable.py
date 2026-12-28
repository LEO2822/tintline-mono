"""Extend the existing weight axis with compatible drawings for the new glyphs."""

from fontTools.fontBuilder import FontBuilder
from fontTools.otlLib.builder import buildStatTable
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.TupleVariation import TupleVariation

from tintline.base import VARIABLE_FAMILY, make_base
from tintline.drawing import extra_drawings, redraw

NAMES = {
    100: "Thin",
    200: "ExtraLight",
    300: "Light",
    400: "Regular",
    500: "Medium",
    600: "SemiBold",
    700: "Bold",
    800: "ExtraBold",
    900: "Black",
}
SUPPORTS = {100: (-1, -1, 0), 700: (0, 0.6, 1), 900: (0.6, 1, 1)}


def labels(font):
    prefix = VARIABLE_FAMILY.replace(" ", "")
    font["name"].setName(prefix, 25, 3, 1, 0x409)
    instances = [
        {
            "location": {"wght": weight},
            "stylename": name,
            "postscriptfontname": f"{prefix}-{name}",
        }
        for weight, name in NAMES.items()
    ]
    builder = FontBuilder(font=font)
    builder.setupFvar([("wght", 100, 400, 900, "Weight")], instances)
    values = [{"value": w, "name": name} for w, name in NAMES.items()]
    values[3].update(flags=2, linkedValue=700)
    buildStatTable(font, [{"tag": "wght", "name": "Weight", "values": values}])


def make_variable() -> TTFont:
    font = make_base(None)
    labels(font)
    # The upstream HVAR holds only empty deltas. The appended color forms
    # share the same fixed advance, encoded by the TrueType phantom points.
    if any(item for data in font["HVAR"].table.VarStore.VarData for item in data.Item):
        raise ValueError("Unexpected variable advances in the source")
    del font["HVAR"]

    masters = {}
    cmap = font.getBestCmap()
    for weight in [*SUPPORTS, 400]:
        names = redraw(font, weight)
        masters[weight] = {name: font["glyf"][name] for name in names}
        masters[weight].update(
            (cmap[ord(char)], glyph) for char, glyph in extra_drawings(weight)
        )
    for name, regular in masters[400].items():
        changes = []
        for weight, support in SUPPORTS.items():
            alternate = masters[weight][name]
            if (
                alternate.flags != regular.flags
                or alternate.endPtsOfContours != regular.endPtsOfContours
            ):
                raise ValueError(f"Incompatible outlines for {name} at {weight}")
            delta = list(alternate.coordinates - regular.coordinates)
            changes.append(
                TupleVariation({"wght": support}, [*delta, None, None, None, None])
            )
        font["gvar"].variations[name] = changes
    return font
