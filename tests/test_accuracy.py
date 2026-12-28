import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fontTools.ttLib import TTFont

from checks.accuracy import (
    FONT,
    code_samples,
    library_samples,
    score,
    summarize,
)
from tests.shaping import Shape


class AccuracyTest(unittest.TestCase):
    def test_library_uses_all_python_files_in_sorted_order(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "folder").mkdir()
            (root / "folder" / "b.py").write_text("return 'café'")
            (root / "a.py").write_text("raise Exception()")
            (root / "skip.c").write_text("/* skip */")
            with (
                patch("fontTools.__file__", str(root / "__init__.py")),
                patch("builtins.print"),
            ):
                self.assertEqual(
                    list(library_samples()),
                    [
                        ("a.py", "python", "raise Exception()"),
                        ("folder/b.py", "python", "return 'café'"),
                    ],
                )

    def test_mixed_sample_keeps_word_and_delimiter_agreement(self):
        with TTFont(FONT) as font:
            shape = Shape(font)
        total = Counter()
        for _, language, text in code_samples(False):
            total.update(score(shape, language, text, False, False, False))
        report = summarize(total)
        self.assertEqual(report["string"], (97, 97, 97))
        self.assertEqual(report["comment"], (70, 70, 70))
        for group in ("keyword", "number"):
            matched, predicted, reference = report[group]
            self.assertGreaterEqual(matched / predicted, 0.88)
            self.assertGreaterEqual(matched / reference, 0.93)
