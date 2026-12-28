import tempfile
import unittest
from pathlib import Path

from fontTools.ttLib import TTFont

from build import build
from tintline.base import FAMILY, SOURCE, STYLES


class FamilyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name)
        build(cls.root)

    def test_coverage_and_naming(self):
        with TTFont(SOURCE) as original:
            cmap = original.getBestCmap()
        for weight, style in STYLES.items():
            for suffix in ("ttf", "woff2"):
                with (
                    self.subTest(style=style, format=suffix),
                    TTFont(self.root / f"TintlineMono-{style}.{suffix}") as font,
                ):
                    self.assertEqual(font.getBestCmap().keys(), cmap.keys())
                    self.assertEqual(font["name"].getDebugName(1), FAMILY)
                    self.assertEqual(font["name"].getDebugName(2), style)
                    self.assertEqual(font["OS/2"].usWeightClass, weight)
                    self.assertEqual(font["post"].isFixedPitch, 1)
                    self.assertIn("Open Font License", font["name"].getDebugName(13))
                    self.assertIn("GPOS", font)
                    for glyph in font.getBestCmap().values():
                        self.assertIn(font["hmtx"][glyph][0], (0, 600))

    def test_distinct_ambiguous_forms(self):
        for style in STYLES.values():
            with TTFont(self.root / f"TintlineMono-{style}.ttf") as font:
                glyf, cmap = font["glyf"], font.getBestCmap()
                shapes = set()
                for ch in "0O1Il|i!.,:;{}[]":
                    glyph = glyf[cmap[ord(ch)]]
                    points, _, _ = glyph.getCoordinates(glyf)
                    self.assertGreater(len(points), 3)
                    self.assertNotIn(tuple(points), shapes)
                    self.assertTrue(0 <= glyph.xMin < glyph.xMax <= 600)
                    shapes.add(tuple(points))
