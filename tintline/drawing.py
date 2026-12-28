"""Coding glyphs on a 600-unit grid. Four coordinates describe a quadratic arc."""

from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

DIMENSIONS = {
    100: (32, 30, 18, 40, 524),
    400: (86, 78, 30, 62, 530),
    700: (140, 118, 38, 77, 536),
    900: (180, 158, 46, 90, 540),
}


def _contour(pen, path, reflect=False):
    def point(x, y):
        return (600 - x if reflect else x, y)

    pen.moveTo(point(*path[0]))
    for step in path[1:]:
        if len(step) == 4:
            pen.qCurveTo(point(*step[:2]), point(*step[2:]))
        else:
            pen.lineTo(point(*step))
    pen.closePath()


def extra_drawings(weight):
    stem, bar, _, _, height = DIMENSIONS[weight]
    left, right = 300 - stem // 2, 300 + stem // 2
    long_s = [
        (left, 0),
        (left, height - bar),
        (93, height - bar),
        (93, height),
        (left, height),
        (left, 545),
        (left, 710, 426, 710),
        (528, 710),
        (528, 710 - bar),
        (432, 710 - bar),
        (right, 710 - bar, right, 515 - bar // 2),
        (right, 0),
    ]

    def ezh(top):
        return [
            (68, top),
            (524, top),
            (524, top - bar),
            (272 + stem * 5 // 9, top - 260),
            (549, top - 265, 549, top - 483),
            (549, top - 724, 290, top - 724),
            (62, top - 724, 44, top - 517),
            (44 + stem, top - 517),
            (60 + stem, top - 724 + bar, 290, top - 724 + bar),
            (549 - stem, top - 724 + bar, 549 - stem, top - 482),
            (549 - stem, top - 260 - bar, 272, top - 260 - bar),
            (165, top - 260 - bar),
            (165, top - 260),
            (272 - stem * 5 // 9, top - 260),
            (524 - stem * 3 // 2, top - bar),
            (68, top - bar),
        ]

    for char, path in [("ſ", long_s), ("Ʒ", ezh(710)), ("ʒ", ezh(height))]:
        pen = TTGlyphPen(None)
        _contour(pen, path)
        yield char, pen.glyph()


def redraw(font: TTFont, weight: int) -> list[str]:
    cmap, glyf = font.getBestCmap(), font["glyf"]
    names = []
    stem, bar, cut, d, height = DIMENSIONS[weight]

    def replace(char, *paths, reflect=False):
        if ord(char) not in cmap:
            return
        pen = TTGlyphPen(None)
        for path in paths:
            _contour(ReverseContourPen(pen) if reflect else pen, path, reflect)
        name = cmap[ord(char)]
        names.append(name)
        glyph = glyf[name] = pen.glyph()
        glyph.recalcBounds(glyf)
        font["hmtx"][name] = (600, glyph.xMin)

    def dot(x, y, half):
        a, b, h = x - half, x + half, y + 2 * half
        return [(a + cut, y), (a, y + cut), (a, h), (b - cut, h), (b, h - cut), (b, y)]

    replace(".", dot(300, 0, d))
    tail = {100: 38, 400: 72, 700: 72, 900: 86}[weight]
    replace(
        ",",
        [
            (288 - tail, -152),
            (288, 0),
            (300 - d, 0),
            (300 - d, 2 * d),
            (300 + d - cut, 2 * d),
            (300 + d, 2 * d - cut),
            (300 + d, 10),
            (288, -152),
        ],
    )
    tip = {100: 12, 400: 35, 700: 41, 900: 58}[weight]
    replace(
        "!",
        [
            (300 - stem // 2, 710),
            (300 + stem // 2, 710),
            (300 + tip, 224),
            (300 - tip, 224),
        ],
        dot(300, 0, d),
    )
    replace("_", [(20, -90), (20, bar - 90), (580, bar - 90), (580, -90)])

    # A vertical capsule and a short inset slash leave the counter open at small sizes.
    x = {100: 66, 400: 52, 700: 44, 900: 34}[weight]
    z, top, low = x + stem, 724 - bar, bar - 14
    outer = [
        (300, -14),
        (x, -14, x, 282),
        (x, 428),
        (x, 724, 300, 724),
        (600 - x, 724, 600 - x, 428),
        (600 - x, 282),
        (600 - x, -14, 300, -14),
    ]
    inner = [
        (300, low),
        (600 - z, low, 600 - z, 282),
        (600 - z, 428),
        (600 - z, top, 300, top),
        (z, top, z, 428),
        (z, 282),
        (z, low, 300, low),
    ]
    h = {100: 18, 400: 41, 700: 54, 900: 48}[weight]
    lean = 20 if weight == 900 else 32
    replace(
        "0",
        outer,
        inner,
        [
            (300 - h - lean, 285),
            (300 - h + lean, 425),
            (300 + h + lean, 425),
            (300 + h - lean, 285),
        ],
    )

    left, right = 320 - stem // 2, 320 + stem // 2
    replace(
        "1",
        [
            (78, 0),
            (78, bar),
            (left, bar),
            (left, 710 - bar - 14),
            (98, 710 - bar - 144),
            (98, 568),
            (left + 16, 710),
            (right, 710),
            (right, bar),
            (530, bar),
            (530, 0),
        ],
    )
    a, b = 300 - stem // 2, 300 + stem // 2
    replace(
        "I",
        [
            (95, 0),
            (95, bar),
            (a, bar),
            (a, 710 - bar),
            (95, 710 - bar),
            (95, 710),
            (505, 710),
            (505, 710 - bar),
            (b, 710 - bar),
            (b, bar),
            (505, bar),
            (505, 0),
        ],
    )
    a, b = a - 20, b - 20
    replace(
        "l",
        [
            (430, 0),
            (a, 0, a, 194),
            (a, 710 - bar),
            (82, 710 - bar),
            (82, 710),
            (b - cut, 710),
            (b, 710 - cut),
            (b, 198),
            (b, bar, 435, bar),
            (537, bar),
            (537, 0),
        ],
    )
    a, b = 326 - stem // 2, 326 + stem // 2
    shoulder = [
        (94, 0),
        (94, bar),
        (a, bar),
        (a, height - bar),
        (111, height - bar),
        (111, height),
        (b - cut, height),
        (b, height - cut),
        (b, bar),
        (532, bar),
        (532, 0),
    ]
    replace("ı", shoulder)
    replace("i", shoulder, dot(326, 602, d - 5))
    a, b = 387 - stem // 2, 387 + stem // 2
    hook = [
        (112, -158),
        (112, bar - 158),
        (220, bar - 158),
        (a, bar - 158, a, 49),
        (a, height - bar),
        (141, height - bar),
        (141, height),
        (b - cut, height),
        (b, height - cut),
        (b, 51),
        (b, -158, 214, -158),
    ]
    replace("ȷ", hook)
    replace("j", hook, dot(387, 602, d - 5))

    x = {100: 158, 400: 132, 700: 112, 900: 96}[weight]
    y = x + stem
    bracket = [
        (466, -110),
        (x + cut, -110),
        (x, -110 + cut),
        (x, 750 - cut),
        (x + cut, 750),
        (466, 750),
        (466, 750 - bar),
        (y, 750 - bar),
        (y, bar - 110),
        (466, bar - 110),
    ]
    for char in "[]":
        replace(char, bracket, reflect=char == "]")
    # Symmetric waist with a short, flat tip for punctuation-heavy expressions.
    x = {100: 264, 400: 238, 700: 212, 900: 198}[weight]
    y = x + stem
    half = bar // 2
    bevel = {100: 76, 400: 46, 700: 46, 900: 32}[weight]
    brace = [
        (507, -112),
        (x + 94, -112),
        (x, -18),
        (x, 175),
        (x, 319 - half, 90, 319 - half),
        (90, 319 + half),
        (x, 319 + half, x, 463),
        (x, 656),
        (x + 94, 750),
        (507, 750),
        (507, 750 - bar),
        (y + bevel, 750 - bar),
        (y, 750 - bar - bevel),
        (y, 477),
        (y, 351, y - 103, 319),
        (y, 287, y, 161),
        (y, bar - 112 + bevel),
        (y + bevel, bar - 112),
        (507, bar - 112),
    ]
    for char in "{}":
        replace(char, brace, reflect=char == "}")
    # Composite punctuation and accented letters depend on the edited outlines.
    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if glyph.isComposite():
            glyph.recalcBounds(glyf)
            font["hmtx"][name] = (font["hmtx"][name][0], glyph.xMin)
    return names
