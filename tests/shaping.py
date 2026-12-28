"""Read the actual shaped glyph IDs and COLR table, with no parallel lexer."""

import io
import unittest

import uharfbuzz as hb
from fontTools.ttLib import TTFont

from tintline.base import make_base
from tintline.color import FOREGROUND
from tintline.drawing import redraw
from tintline.lexer import highlight


class Shape:
    def __init__(self, font: TTFont):
        data = io.BytesIO()
        font.flavor = None
        font.save(data)
        self.font = hb.Font(hb.Face(data.getvalue()))
        self.outlines = {
            font.getGlyphID(name): font.getGlyphID(layers[0].name)
            for name, layers in font["COLR"].ColorLayers.items()
        }
        for name in font.getGlyphOrder():
            if not font["glyf"][name].numberOfContours:
                self.outlines[font.getGlyphID(name)] = None

        self.layers = {
            font.getGlyphID(name): (font.getGlyphID(layers[0].name), layers[0].colorID)
            for name, layers in font["COLR"].ColorLayers.items()
            if layers[0].colorID != FOREGROUND
        }

    def run(self, text, **features):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.font, buf, features)
        return buf

    def colors(self, text, **features):
        buf = self.run(text, **features)
        return [self.layers.get(i.codepoint, (None, None))[1] for i in buf.glyph_infos]


class ShapingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        font = make_base(400)
        redraw(font, 400)
        highlight(font)
        cls.shape = Shape(font)

    def expect(self, *segments, **features):
        line = "".join(string for _, string in segments)
        expected = [role for role, string in segments for _ in string]
        actual = self.shape.colors(line, **features)
        self.assertEqual(len(line), len(actual), line)
        for index, (want, got) in enumerate(zip(expected, actual)):
            if not line[index].isspace():
                self.assertEqual(want, got, f"{line!r} at {index} ({line[index]!r})")
