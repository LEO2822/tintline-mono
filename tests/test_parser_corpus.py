import unittest
from itertools import product

from fontTools.ttLib import TTFont

from checks.benchmark import FONT
from checks.field import multilingual
from checks.parser_corpus import measure, parser_results, python_labels
from checks.precision_report import report
from tests.shaping import Shape


class ParserCorpus(unittest.TestCase):
    def test_combined_scores_identify_duplicates_and_preserve_unscored_rows(self):
        sample = ("alpha.js", "javascript", "const m = 42;")
        other = ("broken.py", "python", "def (")
        with TTFont(FONT) as font:
            shape = Shape(font)
            text = report([("A", [sample]), ("B", iter([sample, other]))], shape)
            again = report([("A", [sample]), ("B", [other, sample])], shape)
            self.assertEqual(text, again)
            self.assertIn("2 distinct texts", text)
            self.assertIn("Total 3 2 1 0 20 4 ", text)
            self.assertNotIn("const m", text)
            with self.assertRaises(ValueError):
                report([("missing", [])], shape)

    def test_field_sample_is_deterministic_and_keeps_non_ascii_text(self):
        rows = [
            ("alpha.js", "javascript", "const 雨 = 42;\r\n".encode()),
            ("beta.js", "javascript", "const 雨 = 42;\n".encode()),
            ("file.json", "json", b"{}"),
            ("sample.py", "python", b"n = 1"),
            ("second.py", "python", b"n = 2"),
        ]
        sample = [(lang, text) for _, lang, text in multilingual(rows, limit=1)]
        self.assertEqual(len(sample), 2)
        self.assertEqual(sample[0], ("javascript", "const 雨 = 42;\n"))
        self.assertEqual(
            sample,
            [(lang, text) for _, lang, text in multilingual(reversed(rows), limit=1)],
        )
        self.assertEqual(len(list(multilingual(rows))), 3)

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

    def test_python_literals_in_generated_contexts(self):
        expressions = [
            "0b_101",
            "0O17",
            "0XAB_CD",
            "-2.3j",
            "1.e-2",
            "7_500.01",
            "1.E-2J",
            "float('inf')",
            "'# yes\\' and //'",
            'r"a\\b"',
            "b'a\\'b'",
            "'''hello\n# line'''",
            "f'hi {1 + 2}'",
            "f'{{{4}}}'",
            "rf'a\\{n}b'",
            "fr'abc\\' {4}'",
            "items[0:2:1]",
            "dict(a=1, b='2')",
            "0x1e+2",
            'repr("😀😊")',
            "f'{obj[\"key\"]}'",
            "f'{1 # info\n + 2}'",
            'f"{x:{2 + 2}.{p}f}"',
            "f'\\N{LATIN CAPITAL LETTER A}{42}'",
            'f"a{{}} {n!s}"',
            'f"{x=}"',
            "f\"{data['ok']:>{w}}\"",
            "(lambda x:x)(1)",
            "0.3_1e4",
        ]
        wrappers = [
            "row = EXPR # p",
            "if ok: use(EXPR)\n",
            "a = (EXPR, 'tail')",
            'a = f"before {EXPR} after"\n',
            'a = f"""a\n{EXPR} // ok"""\n',
            'a = f"{EXPR:>3}"\n',
            "def f():\n  return EXPR\n",
            "a = [i + EXPR for i in range(4)]\n",
            'a = f"{EXPR # 🌏\n}"',
        ]
        rows = [
            ("case.py", "python", wrap.replace("EXPR", expr).replace("\n", end))
            for expr, wrap, end in product(expressions, wrappers, ["\n", "\r\n"])
        ]
        self.assertEqual(len(rows), 522)
        for (_, _, code), result in parser_results(rows):
            with self.subTest(code=code):
                expected = python_labels(code)
                self.assertIsNotNone(expected)
                # The parser colors the conversion as part of the string.
                # Keep this difference visible in the unadjusted corpus report.
                if "!s}" in code:
                    start = code.index("!s}")
                    self.assertEqual(expected[start : start + 2], "--")
                    expected = expected[:start] + "SS" + expected[start + 2 :]
                self.assertEqual(result["actual"], expected)
