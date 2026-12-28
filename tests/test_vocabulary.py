from itertools import combinations
from unittest import TestCase

from tintline.vocabulary import exceptions


class VocabularyTest(TestCase):
    def test_overlapping_prefixes_and_empty_sets(self):
        words = ("in", "int", "int32", "into", "insert", "if", "i8", "for", "from")
        for n in range(len(words) + 1):
            for selection in combinations(words, n):
                allowed = set(selection)
                rules = exceptions(words, allowed)
                actual = {
                    word
                    for word in words
                    if next(
                        (flag for head, flag in rules if word.startswith(head)), True
                    )
                }
                self.assertEqual(allowed, actual, rules)
