"""Repeat all three comparisons with the shipped parser and check for regressions."""

import io
import sys
from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from difflib import unified_diff
from hashlib import sha256
from pathlib import Path

from fontTools.ttLib import TTFont

from checks.benchmark import FONT
from checks.field import multilingual, sources
from checks.parser_corpus import corpus, measure, print_counts
from tests.shaping import Shape
from tintline.base import ROOT


def batches(folder):
    yield "First two samples plus Preact and React Redux", corpus(folder, False)
    yield "Solid and Immer", corpus(folder, True)
    yield "Eight additional projects", multilingual(sources(folder))


def report(groups, shape):
    combined = defaultdict(Counter)
    unique = set()
    out = io.StringIO()
    with redirect_stdout(out):
        for title, rows in groups:
            sample = list(rows)
            if not sample:
                raise ValueError(f"Empty sample for {title}")
            print(title)
            identities = []
            for name, language, text in sample:
                content = sha256(text.encode()).hexdigest()
                unique.add(content)
                identities.append(f"{content} {language} {name}\n")
            print(
                "Sample SHA-256",
                sha256("".join(sorted(identities)).encode()).hexdigest(),
            )
            scores = measure(sample, shape, False)
            print_counts(scores)
            for language, counts in scores.items():
                combined[language].update(counts)
            print()
        print(
            f"Combined, counting each file once per occurrence ({len(unique)} distinct texts)"
        )
        print_counts(combined)
    return out.getvalue()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--check", action="store_true", help="compare with reports/precision.txt"
    )
    args = parser.parse_args()
    with TTFont(FONT) as font:
        scores = report(batches(args.directory), Shape(font))
    if not args.check:
        print(scores, end="")
        return
    saved = (ROOT / "reports/precision.txt").read_text(encoding="utf-8")
    if saved != scores:
        sys.stderr.writelines(
            unified_diff(
                saved.splitlines(True), scores.splitlines(True), "recorded", "current"
            )
        )
        raise SystemExit(1)
    print("All samples and scores match the recorded parser comparison.")


if __name__ == "__main__":
    main()
