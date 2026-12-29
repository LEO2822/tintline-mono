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
    reference,
    score,
    summarize,
)
from checks.comparison import DemoFont
from checks.continuations import rows
from checks.examples import samples
from checks.holdout import EXTRA, additional, select, sources
from checks.labels import labels, score_sample
from tests.shaping import Shape
from tintline.color import Role


class AccuracyTest(unittest.TestCase):
    def test_ambiguous_labels_are_selected_before_shaping(self):
        samples = [
            ("cpp", '#include "foo.h"\nconst p = nullptr;', '#include"foo.h"nullptr'),
            ("typescript", "const v: string = z.string();", "string"),
            ("rust", "self.thing = Some(1);", "selfSome"),
            ("javascript", 'const text = "z.string()";', ""),
        ]
        for language, source, marked in samples:
            chars = labels(source, language)
            self.assertEqual(
                "".join(source[i] for i, _, reason in chars if reason), marked
            )

    def test_full_label_counts_are_unchanged_and_no_positions_are_lost(self):
        rows = [
            ("a.ts", "typescript", "const v: string = z.string();"),
            ("b.cpp", "cpp", '#include "path.h"\nvoid* p = nullptr;'),
            ("c.sql", "mysql", "SELECT `order`, 'Lina\\'s', n--1; # done"),
        ]
        with TTFont(FONT) as font:
            shape = Shape(font)
        full, subset, excluded = score_sample(shape, rows)
        expected = Counter()
        for _, language, text in rows:
            expected.update(score(shape, language, text, False, False, True))
        self.assertEqual(full, expected)
        self.assertTrue(excluded)
        self.assertEqual(full.total(), subset.total() + excluded.total())
        self.assertLessEqual(subset, full)

    def test_postgres_numeric_labels_keep_decimals_and_identify_lone_dots(self):
        text = "SELECT t.id, .5, 1.0, 3., '.' FROM public.items"
        sample = list(labels(text, "sql"))
        self.assertEqual(
            [i for i, _, reason in sample if reason == "sql_dot"],
            [text.index(".id"), text.index(".items")],
        )
        self.assertEqual(
            "".join(
                text[i]
                for i, role, reason in sample
                if role == Role.NUMBER and not reason
            ),
            ".51.03.",
        )
        self.assertEqual(
            [i for i, role, _ in sample if role == Role.NUMBER],
            [
                i
                for i, value in enumerate(reference(text, "sql", "postgresql"))
                if value == Role.NUMBER
            ],
        )

    def test_nested_lexer_offsets_do_not_replace_outer_tokens(self):
        source = (
            "-- keep\nCREATE FUNCTION f() RETURNS int AS $$SELECT 1;$$ LANGUAGE sql;"
        )
        expected = reference(source, "sql", "postgresql")
        self.assertEqual(len(expected), len(source))
        self.assertEqual(expected[:7], [Role.COMMENT] * 7)
        self.assertEqual(expected[source.index("1")], Role.NUMBER)

    def test_doc_comments_and_docstrings_are_distinct(self):
        self.assertEqual(reference("/// test\n", "rust")[0], Role.COMMENT)
        self.assertEqual(reference('"""test"""\n', "python")[0], Role.STRING)

    def test_only_score_the_locked_examples(self):
        with self.assertRaisesRegex(ValueError, "locked source"):
            list(samples(Path(__file__)))

    def test_validation_sample_does_not_depend_on_order_or_line_endings(self):
        files = [
            ("b.js", "javascript", b"one\r\n"),
            ("c.js", "javascript", b"two\r"),
            ("a.js", "javascript", b"one\n"),
            ("test.c", "c", b"one\n"),
            ("binary.c", "c", b"\x00"),
            ("unicode.c", "c", "café".encode()),
        ]

        def texts(inputs, limit=48):
            return [(lang, text) for _, lang, text in select(inputs, limit)]

        self.assertEqual(texts(files), texts(reversed(files)))
        self.assertCountEqual(
            texts(files),
            [("c", "one\n"), ("javascript", "one\n"), ("javascript", "two\n")],
        )
        self.assertEqual(len(texts(files, 1)), 2)
        with (
            TemporaryDirectory() as directory,
            self.assertRaisesRegex(ValueError, "Supply the source archive"),
        ):
            list(sources(Path(directory)))

    def test_reference_palette_is_specific_to_one_build(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            DemoFont(FONT)

    def test_extra_corpora_must_match_the_pinned_bytes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, "Supply"):
                list(additional(root))
            (root / next(iter(EXTRA))).write_bytes(b"wrong source")
            with self.assertRaisesRegex(ValueError, "checksum"):
                list(additional(root))

    def test_leading_stars_use_file_context_and_unique_sources(self):
        with TemporaryDirectory() as temp, patch("builtins.print"):
            root = Path(temp)
            source = "/* Read this\r\n * rate\r\n */\r\nconst x = cost\t * rate;"
            for filename in ("first.c", "duplicate.c"):
                (root / filename).write_text(source)
            self.assertEqual(
                rows([root]),
                Counter(
                    {(" * rate", True): 1, (" */", True): 1, (" * rate;", False): 1}
                ),
            )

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
