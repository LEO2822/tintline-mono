import unittest
from hashlib import sha256

from checks.holdout import reserve_sample, select


class HoldoutTest(unittest.TestCase):
    def test_reserve_skips_normalized_duplicates_across_languages(self):
        files = [
            ("one.c", "c", b"one\n"),
            ("two.c", "c", b"two\n"),
            ("three.c", "c", b"three\n"),
        ]
        primary = list(select(files, limit=1))
        data = primary[0][2].encode()
        extra = [
            ("copy.js", "javascript", data.replace(b"\n", b"\r\n")),
            ("unseen.js", "javascript", b"const x = 42"),
        ]
        reserve = list(reserve_sample(files, extra, limit=1))
        self.assertEqual(
            reserve, list(reserve_sample(reversed(files), reversed(extra), limit=1))
        )
        self.assertNotIn(primary[0][2], [text for _, _, text in reserve])
        self.assertEqual([lang for _, lang, _ in reserve], ["c", "javascript"])
        self.assertEqual(reserve[-1][0], "unseen.js")
        expected = sorted(files, key=lambda f: sha256(f[2]).digest())
        self.assertEqual(reserve[0][0], expected[1][0])

    def test_reserve_skips_generated_twins_in_both_groups(self):
        sources = [
            ("package/src/" + key + ".ts", "typescript", key.encode())
            for key in ("a", "b")
        ]
        compiled = [
            ("package/" + key + ".js", "javascript", key.upper().encode())
            for key in ("a", "b")
        ]
        selected = list(reserve_sample(sources, compiled, limit=1))
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0][1], "typescript")
