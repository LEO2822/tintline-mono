"""Report every reference label and a second view with disputed labels set aside."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

from fontTools.ttLib import TTFont
from pygments.token import Comment, Error, Keyword, Name, Number

from checks.accuracy import category, group, predictions, summarize, tokens
from checks.benchmark import FONT
from checks.examples import ratio
from checks.field import sources as field_sources
from checks.holdout import additional, reserve_sample, select, sources
from tests.shaping import Shape


def exclusion(kind, language, previous, part):
    # This decision never depends on what color the font predicted.
    if kind in Error:
        return "lexer_error"
    if kind in Comment.Preproc or kind in Comment.PreprocFile:
        return "preprocessor"
    if kind in Name.Builtin or kind in Name.Constant:
        return "builtin_or_constant"
    # The PostgreSQL lexer calls a solitary dot in a qualified name a float.
    if language == "sql" and kind in Number.Float and part == ".":
        return "sql_dot"
    if (
        language in {"javascript", "typescript"}
        and kind in Keyword
        and previous in {".", "?."}
    ):
        return "property_keyword"
    return None


def labels(source, language):
    dialect = "postgresql" if language == "sql" else language
    previous = ""
    for start, kind, part in tokens(source, language, dialect):
        ref = category(kind, language)
        omit = exclusion(kind, language, previous, part)
        if part.strip() and kind not in Comment:
            previous = part
        for index, char in enumerate(part, start):
            if not char.isspace():
                yield index, ref, omit


def score_sample(shape, files):
    exclusions = Counter()
    all_labels = Counter()
    comparable = Counter()
    for _, language, text in files:
        colors = predictions(shape, language, text, False, True)
        for index, expected, skipped in labels(text, language):
            pair = expected, group(colors[index])
            all_labels[pair] += 1
            if skipped:
                exclusions[skipped] += 1
            else:
                comparable[pair] += 1
    return all_labels, comparable, exclusions


def report(title, shape, files):
    full, subset, omitted = score_sample(shape, files)
    print(f"\n{title}, {len(files)} files, language and multiline helper")
    print("Exclusions", dict(sorted(omitted.items())))
    print("Sample     Group      Matches Predicted Reference Precision Recall")
    for key, counts in [("all", full), ("subset", subset)]:
        print(f"{key} {sum(counts.values()):,} non-space characters")
        for label, (match, predicted, expected) in summarize(counts).items():
            print(
                f"{key:<10} {label:<9} {match:>8,} {predicted:>9,} {expected:>9,}"
                f" {ratio(match, predicted):>8} {ratio(match, expected):>7}"
            )


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    folder = parser.parse_args().directory
    rows = [*sources(folder), *additional(folder)]
    first = list(select(rows))
    second = list(reserve_sample(rows, additional(folder, reserve=True)))
    third = list(
        select((r for r in field_sources(folder) if r[1] not in ("jsx", "tsx")), 64)
    )
    with TTFont(FONT) as font:
        shape = Shape(font)
    print(
        "Precision and recall are percentages. Neither view changes the reference colors."
    )
    report("First", shape, first)
    report(
        "Reserve using explicit MySQL",
        shape,
        [
            (name, "mysql" if lang == "sql" else lang, text)
            for name, lang, text in second
        ],
    )
    report("Eight additional projects", shape, third)


if __name__ == "__main__":
    main()
