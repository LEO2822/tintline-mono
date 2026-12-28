"""Coding glyphs on a 600-unit grid. Four coordinates describe a quadratic arc."""

from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont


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


def redraw(font: TTFont, weight: int) -> None:
    cmap, glyf = font.getBestCmap(), font["glyf"]
    bold = weight == 700
    stem, bar = (140, 118) if bold else (86, 78)
    cut = 38 if bold else 30

    def replace(char, *paths, reflect=False):
        if ord(char) not in cmap:
            return
        pen = TTGlyphPen(None)
        for path in paths:
            _contour(ReverseContourPen(pen) if reflect else pen, path, reflect)
        name = cmap[ord(char)]
        glyph = glyf[name] = pen.glyph()
        glyph.recalcBounds(glyf)
        font["hmtx"][name] = (600, glyph.xMin)

    def dot(x, y, half):
        a, b, h = x - half, x + half, y + 2 * half
        return [(a + cut, y), (a, y + cut), (a, h), (b - cut, h), (b, h - cut), (b, y)]

    d = 77 if bold else 62
    replace(".", dot(300, 0, d))
    replace(
        ",",
        [
            (216, -152),
            (288, 0),
            (300 - d, 0),
            (300 - d, 2 * d),
            (300 + d - cut, 2 * d),
            (300 + d, 2 * d - cut),
            (300 + d, 10),
            (288, -152),
        ],
    )
    replace(
        "!",
        [
            (300 - stem // 2, 710),
            (300 + stem // 2, 710),
            (322 + bar // 6, 224),
            (278 - bar // 6, 224),
        ],
        dot(300, 0, d),
    )
    replace("_", [(20, -90), (20, bar - 90), (580, bar - 90), (580, -90)])

    # A vertical capsule and a short inset slash leave the counter open at small sizes.
    x = 44 if bold else 52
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
    h = 54 if bold else 41
    replace(
        "0",
        outer,
        inner,
        [
            (300 - h - 32, 285),
            (300 - h + 32, 425),
            (300 + h + 32, 425),
            (300 + h - 32, 285),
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
    height = 536 if bold else 530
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

    x = 112 if bold else 132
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
    x = 212 if bold else 238
    y = x + stem
    half = bar // 2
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
        (y + 46, 750 - bar),
        (y, 704 - bar),
        (y, 477),
        (y, 351, y - 103, 319),
        (y, 287, y, 161),
        (y, bar - 66),
        (y + 46, bar - 112),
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
