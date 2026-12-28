"""Compile language selections down to exceptions in the shared dictionary."""

from collections import defaultdict
from functools import cache


def exceptions(words, allowed):
    """Choose a short set of longest-prefix rules over the finite dictionary."""
    children = defaultdict(set)
    for word in words:
        for offset, letter in enumerate(word):
            children[word[:offset]].add(letter)

    @cache
    def choose(prefix, inherited):
        # Every complete word fixes the choice at that prefix. Else we can
        # keep the parent choice or flip it and store fewer exceptions below.
        candidates = []
        for accept in (False, True):
            if prefix in words and accept != (prefix in allowed):
                continue
            rules = [] if accept == inherited else [(prefix, accept)]
            for letter in sorted(children[prefix]):
                rules.extend(choose(prefix + letter, accept))
            candidates.append(rules)
        return min(candidates, key=cost)

    def cost(rules):
        # One-letter exclusions share one class. Longer rules pay for each
        # glyph and an extra substitution record when they hide a word.
        return sum(
            1 if len(word) == 1 else 10 + 2 * len(word) + (0 if accept else 4)
            for word, accept in rules
        )

    result = []
    for letter in sorted(children[""]):
        result.extend(choose(letter, True))
    return sorted(result, key=lambda item: (-len(item[0]), item[0]))
