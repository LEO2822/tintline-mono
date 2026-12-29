import unittest

from fontTools.ttLib import TTFont

from checks.benchmark import FONT
from checks.parser_corpus import measure, python_labels
from tests.shaping import Shape


class ParserCorpus(unittest.TestCase):
    def test_python_source_offsets_and_escaped_braces(self):
        self.assertIsNone(python_labels("def ("))
        self.assertEqual(
            python_labels('f"{{😀}} {3}"\r\n# hi\n'),
            "SSSSSSSS-N-S--CCCC-",
        )

    def test_measure_separates_invalid_inputs_and_does_not_evaluate_code(self):
        rows = [
            ("a.js", "javascript", 'throw Error("☀")'),
            ("b.js", "javascript", 'let error = "'),
            ("c.js", "javascript", "const s = '" + "[" * 193 + "'"),
            ("d.py", "python", "raise Exception('no')"),
            ("e.rs", "rust", "fn f() { let x = 42; }"),
        ]
        with TTFont(FONT) as font:
            results = measure(rows, Shape(font), False)
        self.assertEqual(results["javascript"]["files"], 3)
        self.assertEqual(results["javascript"]["unscored"], 1)
        self.assertEqual(results["javascript"]["rejected"], 1)
        for count in results.values():
            self.assertEqual(count["parsed"], 1)
            self.assertGreater(count["marked"], 0)
            self.assertEqual(count["parser_missed"] + count["parser_wrong"], 0)
