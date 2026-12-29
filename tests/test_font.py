import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unicodedata import normalize

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

from build import build
from tests.shaping import Shape
from tintline.base import (
    FAMILY,
    ROOT,
    SOURCE,
    STYLES,
    VARIABLE_FAMILY,
    WEB_CUTS,
    make_base,
)
from tintline.color import FOREGROUND
from tintline.variable import NAMES

EXTENDED = "ĔĕĬĭĲĳĸĿŀŉŎŏſƷǓǔǮǯǾǿȞȟʒʻ"


class FamilyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name)
        build(cls.root)

    def test_shipped_fonts_match_a_clean_build(self):
        for fresh in self.root.iterdir():
            with self.subTest(font=fresh.name):
                self.assertTrue(
                    fresh.read_bytes() == (ROOT / "fonts" / fresh.name).read_bytes(),
                    f"Rebuild {fresh.name} before packaging",
                )

    def test_sanitizer_accepts_all_desktop_and_web_files(self):
        for path in self.root.iterdir():
            with self.subTest(file=path.name):
                result = subprocess.run(
                    [sys.executable, "-m", "ots", str(path)],
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_coverage_and_naming(self):
        with TTFont(SOURCE) as original:
            cmap = original.getBestCmap()
        for weight, style in STYLES.items():
            for suffix in ("ttf", "woff2"):
                with (
                    self.subTest(style=style, format=suffix),
                    TTFont(self.root / f"TintlineMono-{style}.{suffix}") as font,
                ):
                    extras = set(map(ord, EXTENDED))
                    self.assertEqual(font.getBestCmap().keys(), cmap.keys() | extras)
                    self.assertTrue(
                        set(range(0x100, 0x180)) <= font.getBestCmap().keys()
                    )
                    self.assertEqual(font["name"].getDebugName(1), FAMILY)
                    self.assertEqual(font["name"].getDebugName(2), style)
                    self.assertEqual(font["OS/2"].usWeightClass, weight)
                    self.assertEqual(font["post"].isFixedPitch, 1)
                    self.assertIn("Open Font License", font["name"].getDebugName(13))
                    self.assertIn("GPOS", font)
                    for glyph in font.getGlyphOrder():
                        self.assertIn(font["hmtx"][glyph][0], (0, 600))

    def test_extended_letters_compose_and_keep_their_cells(self):
        for style in ["Regular", "Bold", "Variable"]:
            with TTFont(self.root / f"TintlineMono-{style}.ttf") as font:
                shape = Shape(font)
                for char in EXTENDED:
                    target = font.getGlyphID(font.getBestCmap()[ord(char)])
                    for text in [char, normalize("NFD", char)]:
                        run = shape.run(text)
                        self.assertEqual(
                            [g.codepoint for g in run.glyph_infos], [target], text
                        )
                        self.assertEqual(run.glyph_positions[0].x_advance, 600)
                        self.assertTrue(
                            font["glyf"][font.getGlyphName(target)].numberOfContours
                        )

    def test_printable_ascii_needs_no_unused_components_or_positioning(self):
        base = make_base(400, "ASCII")
        self.assertEqual(
            set(base.getGlyphOrder()), {".notdef", *base.getBestCmap().values()}
        )
        self.assertFalse(base["GPOS"].table.LookupList.Lookup)
        with TTFont(self.root / "TintlineMono-ASCII.woff2") as font:
            self.assertNotIn("GPOS", font)
            self.assertNotIn("GDEF", font)
            self.assertTrue(
                all(width == 600 for width, _ in font["hmtx"].metrics.values())
            )

    def test_stress_marks_stay_over_their_letters(self):
        cyrillic = "ЫыЭэЄєЮюІіАаОоУуЯяӘәҐґЁёЇїЙйӢӣЎўӮӯ"
        for style in ["Regular", "Bold", "Variable", "Latin"]:
            letters = "ËëÎîÑñ" + ("" if style == "Latin" else cyrillic + "ČčĤĥŤť")
            for suffix in ["woff2"] if style == "Latin" else ["ttf", "woff2"]:
                font = self.enterContext(
                    TTFont(self.root / f"TintlineMono-{style}.{suffix}")
                )
                shape = Shape(font)
                for weight in [100, 545, 900] if style == "Variable" else [None]:
                    instance = font
                    if weight:
                        shape.font.set_variations({"wght": weight})
                        instance = instantiateVariableFont(font, {"wght": weight})
                    glyphs = instance["glyf"]
                    cmap = instance.getBestCmap()
                    acute = glyphs[cmap[0x301]]
                    for char in letters:
                        text = char + "\u0301"
                        reference = None
                        for prefix in ["", '"', "// "]:
                            run = shape.run(prefix + text)
                            base, mark = run.glyph_positions[-2:]
                            info = style, suffix, weight, prefix, text
                            self.assertEqual(
                                (base.x_advance, mark.x_advance), (600, 0), info
                            )
                            self.assertTrue(-660 < mark.x_offset < -440, info)
                            self.assertGreater(
                                mark.y_offset + acute.yMin,
                                glyphs[cmap[ord(char)]].yMax,
                                info,
                            )
                            self.assertLessEqual(
                                mark.y_offset + acute.yMax,
                                instance["OS/2"].usWinAscent,
                                info,
                            )
                            offset = mark.x_offset, mark.y_offset
                            if reference is None:
                                reference = offset
                            self.assertEqual(reference, offset, info)

    def test_small_fonts_match_regular_even_for_unmapped_components(self):
        def drawing(font, cp):
            name = font.getBestCmap()[cp]
            glyf = font["glyf"]
            return glyf[name].getCoordinates(glyf), font["hmtx"][name]

        with TTFont(self.root / "TintlineMono-Regular.woff2") as reference:
            for cut in WEB_CUTS:
                with TTFont(self.root / f"TintlineMono-{cut}.woff2") as font:
                    for cp in font.getBestCmap():
                        self.assertEqual(
                            drawing(font, cp), drawing(reference, cp), (cut, chr(cp))
                        )

    def test_variable_names_and_instances(self):
        with TTFont(self.root / "TintlineMono-Variable.ttf") as font:
            self.assertEqual(font["name"].getDebugName(1), VARIABLE_FAMILY)
            self.assertTrue("STAT" in font and "gvar" in font)
            (axis,) = font["fvar"].axes
            self.assertEqual(
                (axis.axisTag, axis.minValue, axis.defaultValue, axis.maxValue),
                ("wght", 100, 400, 900),
            )
            labels = {
                i.coordinates["wght"]: font["name"].getDebugName(i.subfamilyNameID)
                for i in font["fvar"].instances
            }
            self.assertEqual(labels, NAMES)
            for label in labels.values():
                self.assertLessEqual(len(f"{VARIABLE_FAMILY} {label}"), 31)
            shape = Shape(font)
            sample = "const bold = weight(900); // display"
            colors = shape.colors(sample)
            for w in [*NAMES, 545, 792]:
                shape.font.set_variations({"wght": w})
                self.assertEqual(shape.colors(sample), colors)
                run = shape.run(sample)
                self.assertTrue(all(p.x_advance == 600 for p in run.glyph_positions))

    def test_static_and_variable_outlines_agree(self):
        def outline(f, ch):
            table = f["glyf"]
            coordinates, ends, flags = table[f.getBestCmap()[ord(ch)]].getCoordinates(
                table
            )
            # Static instancing may add the OVERLAP_SIMPLE flag. Only the
            # on-curve bit changes how a point contributes to the path.
            return coordinates, ends, [flag & 1 for flag in flags]

        with TTFont(self.root / "TintlineMono-Variable.woff2") as font:
            for weight, style in STYLES.items():
                instance = instantiateVariableFont(font, {"wght": weight})
                grid = io.BytesIO()
                instance.flavor = None
                instance.save(grid)
                with (
                    TTFont(self.root / f"TintlineMono-{style}.ttf") as static,
                    TTFont(grid) as compiled,
                ):
                    for ch in map(chr, static.getBestCmap()):
                        self.assertEqual(
                            outline(compiled, ch), outline(static, ch), (weight, ch)
                        )
                    self.assertEqual(instance["hmtx"][".notdef"][0], 600)
            widths = []
            for weight in (100, 400, 700, 900):
                inst = instantiateVariableFont(font, {"wght": weight})
                cap_i = inst["glyf"][inst.getBestCmap()[ord("I")]]
                widths.append(cap_i.coordinates[8][0] - cap_i.coordinates[2][0])
                for char in EXTENDED:
                    letter = inst["glyf"][inst.getBestCmap()[ord(char)]]
                    self.assertTrue(
                        0 <= letter.xMin < letter.xMax <= 600, (weight, char)
                    )
                    self.assertTrue(
                        -295 <= letter.yMin < letter.yMax <= 1005, (weight, char)
                    )
            self.assertEqual(widths, [32, 86, 140, 180])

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

    def test_web_builds_preserve_ascii_shaping(self):
        examples = [
            'const x = "return"; // hello',
            "fn main() { let mut i: u32 = 123; }",
            "def foo(x): return bar(x)",
            "SELECT id, COUNT(*) FROM users;",
            "".join(map(chr, range(32, 127))),
        ]
        with TTFont(self.root / "TintlineMono-Regular.ttf") as font:
            reference = Shape(font)
            full = set(font.getBestCmap())
        for style in [*STYLES.values(), *WEB_CUTS, "Variable"]:
            with (
                self.subTest(style=style),
                TTFont(self.root / f"TintlineMono-{style}.woff2") as font,
            ):
                self.assertEqual(
                    set(font.getBestCmap()),
                    full.intersection(WEB_CUTS.get(style, full)),
                )
                shape = Shape(font)
                for sample, settings in (
                    ("   * more details */ return 1;", {}),
                    (" *   FROM things", {}),
                    ("    * scale as f64;", {"ss02": True, "ss05": True}),
                    ("def f() -> None: ...", {"ss01": True}),
                    ("[...new Set(a)]", {"ss02": True, "ss09": True}),
                    ("yield start, end, kind", {"ss01": True}),
                    ("int32 = int(self.value) + 42", {"ss01": True}),
                    ("let var = Vec::new();", {"ss02": True, "ss05": True}),
                    ("const string = str;", {"ss02": True, "ss09": True}),
                    ("const move: string = s;", {"ss02": True, "ss10": True}),
                    ("register int val;", {"ss02": True, "ss11": True}),
                    ("return static_cast<int>(x);", {"ss02": True, "ss12": True}),
                    ("for _, n := range data {", {"ss02": True, "ss13": True}),
                    (
                        "select class, let, count(*) from users limit 10;",
                        {"ss03": True},
                    ),
                ):
                    self.assertEqual(
                        shape.colors(sample, **settings),
                        reference.colors(sample, **settings),
                    )
                for text in examples:
                    self.assertEqual(shape.colors(text), reference.colors(text))
                    buf = shape.run(text)
                    self.assertEqual(
                        [i.cluster for i in buf.glyph_infos], list(range(len(text)))
                    )
                    self.assertTrue(
                        all(p.x_advance == 600 for p in buf.glyph_positions)
                    )

    def test_color_font_compatibility(self):
        for path in self.root.iterdir():
            with self.subTest(font=path.name), TTFont(path) as font:
                order = font.getGlyphOrder()
                self.assertEqual(order[1], font.getBestCmap()[32])
                self.assertEqual(font["glyf"][order[1]].numberOfContours, 0)
                self.assertFalse(any(n.platformID == 1 for n in font["name"].names))
                zero = sum(advance == 0 for advance, _ in font["hmtx"].metrics.values())
                self.assertLessEqual(font["hhea"].numberOfHMetrics, 3 + zero)

    def test_all_substitution_lookups_are_reachable(self):
        for path in self.root.iterdir():
            with self.subTest(font=path.name), TTFont(path) as font:
                table = font["GSUB"].table
                active = table.ScriptList.collect_features()
                direct = table.FeatureList.collect_lookups(active)
                used = table.LookupList.closure_lookups(direct)
                self.assertEqual(
                    sorted(used), list(range(table.LookupList.LookupCount))
                )

    def test_every_substitution_preserves_the_underlying_character(self):
        for path in self.root.iterdir():
            with self.subTest(path=path.name), TTFont(path) as font:
                layers = font["COLR"].ColorLayers
                outlines = font["glyf"]
                metrics = font["hmtx"].metrics

                base = {name: data[0].name for name, data in layers.items()}
                for name in font.getGlyphOrder():
                    if not outlines[name].numberOfContours:
                        base[name] = None

                for lookup in font["GSUB"].table.LookupList.Lookup:
                    self.assertIn(lookup.LookupType, (1, 5, 6, 8))
                    if lookup.LookupType in (5, 6):
                        # Contextual rules dispatch to the same single substitutions.
                        continue
                    for table in lookup.SubTable:
                        pairs = (
                            table.mapping.items()
                            if lookup.LookupType == 1
                            else zip(
                                table.Coverage.glyphs, table.Substitute, strict=True
                            )
                        )
                        for old, new in pairs:
                            self.assertEqual(
                                base.get(old, old), base.get(new, new), (old, new)
                            )
                            self.assertEqual(metrics[old], metrics[new], (old, new))

    def test_shared_word_painters_visit_each_cell_once(self):
        for path in self.root.iterdir():
            with self.subTest(path=path.name), TTFont(path) as font:
                lookups = font["GSUB"].table.LookupList.Lookup
                painters = [lookup for lookup in lookups if lookup.LookupType == 5]
                self.assertTrue(painters)
                for lookup in painters:
                    for table in lookup.SubTable:
                        self.assertIn(table.Format, (2, 3))
                        rules = (
                            [table]
                            if table.Format == 3
                            else [
                                rule
                                for group in table.SubClassSet
                                if group
                                for rule in group.SubClassRule
                            ]
                        )
                        for rule in rules:
                            actions = rule.SubstLookupRecord
                            self.assertEqual(
                                [item.SequenceIndex for item in actions],
                                list(range(rule.GlyphCount)),
                            )
                            (target,) = {item.LookupListIndex for item in actions}
                            self.assertEqual(lookups[target].LookupType, 1)

    def test_color_glyphs_share_outlines_and_have_a_fallback(self):
        for path in self.root.iterdir():
            with self.subTest(font=path.stem), TTFont(path) as f:
                self.assertNotIn("Wasm", f)
                self.assertEqual(f["COLR"].version, 0)
                outlines = f["glyf"]
                for name, layers in f["COLR"].ColorLayers.items():
                    self.assertEqual(len(layers), 1)
                    layer = layers[0]
                    self.assertNotIn(layer.name, f["COLR"].ColorLayers)
                    glyph = outlines[name]
                    self.assertTrue(glyph.isComposite())
                    for component in glyph.getComponentNames(outlines):
                        self.assertFalse(outlines[component].isComposite())
                    base = outlines[layer.name]
                    if base.isComposite():
                        self.assertEqual(
                            [c.getComponentInfo() for c in glyph.components],
                            [c.getComponentInfo() for c in base.components],
                        )
                        if "gvar" in f:
                            deltas = f["gvar"].variations
                            self.assertEqual(deltas[name], deltas[layer.name])
                    else:
                        self.assertEqual(
                            [c.getComponentInfo() for c in glyph.components],
                            [(layer.name, (1, 0, 0, 1, 0, 0))],
                        )
                    self.assertEqual(f["hmtx"][name], f["hmtx"][layer.name])
                    if layer.colorID != FOREGROUND:
                        self.assertLess(layer.colorID, f["CPAL"].numPaletteEntries)

    def test_size_budgets(self):
        for path in self.root.iterdir():
            budget = 275_000 if path.suffix == ".ttf" else 50_000
            if "ASCII" in path.name:
                # Keep the full set of language features, including patterns.
                budget = 20_000
            elif "Latin" in path.name:
                budget = 28_000
            elif "Variable" in path.name:
                budget = 380_000 if path.suffix == ".ttf" else 82_000
            self.assertLess(path.stat().st_size, budget, path.name)
            if path.suffix == ".ttf":
                with TTFont(path) as font:
                    tables = font.reader.tables
                    size = tables["GDEF"].length + tables["GPOS"].length
                    self.assertLess(
                        size, 24_000 if "fvar" in font else 21_000, path.name
                    )

    def test_shared_layers_match_the_web_palette_and_outlines(self):
        def layers(font):
            return {
                name: [(layer.name, layer.colorID) for layer in records]
                for name, records in font["COLR"].ColorLayers.items()
            }

        for path in self.root.glob("*.ttf"):
            with TTFont(path) as desktop, TTFont(path.with_suffix(".woff2")) as web:
                self.assertEqual(desktop.reader["COLR"], web.reader["COLR"])
                self.assertEqual(layers(desktop), layers(web))
        for path in self.root.iterdir():
            with self.subTest(path=path.name), TTFont(path) as font:
                entries = layers(font)
                unique = {layer for record in entries.values() for layer in record}
                self.assertLess(len(unique), len(entries))
                # COLRv0 has a 14-byte header, six bytes per base, four per layer.
                self.assertEqual(
                    len(font.reader["COLR"]), 14 + 6 * len(entries) + 4 * len(unique)
                )

    def test_palette_contrast(self):
        def luminance(rgb):
            def linear(c):
                v = c / 255
                return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

            r, g, b = map(linear, rgb)
            return 0.2126 * r + 0.7152 * g + 0.0722 * b

        surfaces = {
            0: ["ffffff", "000000"],
            1: ["ffffff", "f8f7f2"],
            2: ["17191d", "252833"],
        }
        with TTFont(self.root / "TintlineMono-Regular.woff2") as f:
            cpal = f["CPAL"]
            for kind, palette in zip(cpal.paletteTypes, cpal.palettes, strict=True):
                for surface in surfaces[kind]:
                    for fill in palette:
                        self.assertEqual(fill.alpha, 255)
                        a = luminance((fill.red, fill.green, fill.blue))
                        b = luminance(bytes.fromhex(surface))
                        ratio = (max(a, b) + 0.05) / (min(a, b) + 0.05)
                        self.assertGreaterEqual(ratio, 4.5, (surface, fill))
