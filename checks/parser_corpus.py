"""Compare real, pinned source files without executing their code."""

import ast
import io
import json
import subprocess
import tarfile
import tokenize
import warnings
from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from hashlib import file_digest
from itertools import accumulate
from pathlib import Path

from fontTools.ttLib import TTFont

from checks.accuracy import predictions, reference
from checks.benchmark import FONT
from checks.holdout import additional, reserve_sample, select, sources
from tests.shaping import Shape
from tintline.base import ROOT
from tintline.color import Role

ARCHIVES = {
    "preact-10.26.4": "6af65a288c3a44dd7a70df07c751019ca517d7e9093fc0f305e44da8315ec2a4",
    "react-redux-9.2.0": "6661548f5b64acd2a8737da0a51f71bf3e0943260a54b7fffa844ebbdadda1ac",
    "solid-1.9.5": "29ef60cb7eec8630efc6970984843beafa61108e3cfb4bb7e1310eb08242b320",
    "immer-10.1.1": "fbe55ac3fb3b3cde40a9526a642602358d82773c12900275abeb2e9f280c0cbb",
}
WEB = {".jsx": "jsx", ".tsx": "tsx", ".js": "javascript", ".ts": "typescript"}
CODES = {Role.COMMENT: "C", Role.STRING: "S", Role.NUMBER: "N"}


def corpus(directory, fresh):
    if not fresh:
        with redirect_stdout(io.StringIO()):
            files = [*sources(directory), *additional(directory)]
            first = list(select(files))
            second = list(reserve_sample(files, additional(directory, reserve=True)))
        for row in first + second:
            if row[1] in ("javascript", "typescript", "python", "rust"):
                yield row
    for package in list(ARCHIVES)[2:] if fresh else list(ARCHIVES)[:2]:
        with (directory / f"{package}.tar.gz").open("rb") as data:
            if file_digest(data, "sha256").hexdigest() != ARCHIVES[package]:
                raise ValueError(f"Bad checksum for {package}")
            data.seek(0)
            with tarfile.open(fileobj=data, mode="r:gz") as archive:
                for entry in archive:
                    language = WEB.get(Path(entry.name).suffix)
                    if language and entry.isfile() and 64 <= entry.size <= 65_536:
                        text = archive.extractfile(entry).read().decode("utf-8")
                        yield entry.name, language, text


def python_labels(text):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        try:
            ast.parse(text)
        except SyntaxError:
            return None
    offsets = list(accumulate((len(s) + 1 for s in text.split("\n")), initial=0))
    labels = ["-"] * len(text)
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        name = tokenize.tok_name[token.type]
        mark = {"COMMENT": "C", "NUMBER": "N", "STRING": "S"}.get(name)
        if name.startswith(("FSTRING_", "TSTRING_")):
            mark = "S"
        if mark:
            start, end = (offsets[i - 1] + j for i, j in (token.start, token.end))
            # CPython counts "{{" and "}}" as a single brace at the end
            # of an interpolated string segment. Map it back to both glyphs.
            if (
                name.endswith("_MIDDLE")
                and token.string.endswith(("{", "}"))
                and text[end - 1 : end + 1] in ("{{", "}}")
            ):
                end += 1
            labels[start:end] = mark * (end - start)
    return "".join(labels)


def marks(colors):
    return "".join(CODES.get(color, "-") for color in colors)


def parser_results(rows):
    rows = list(rows)
    if not rows:
        return
    batch = "".join(json.dumps(row) + "\n" for row in rows).encode()
    lines = subprocess.check_output(
        ["bun", "checks/lexical.js"], input=batch, cwd=ROOT
    ).splitlines()
    yield from zip(rows, map(json.loads, lines), strict=True)


def measure(rows, shape, verbose):
    counts = defaultdict(Counter)
    for (name, _, text), result in parser_results(rows):
        language = result["language"]
        count = counts[language]
        count["files"] += 1
        expected, actual = result["expected"], result["actual"]
        if language == "python":
            expected = python_labels(text)
        elif language == "rust":
            expected = marks(reference(text, language))
        if expected is None:
            count["unscored"] += 1
            continue
        if actual is None:
            count["rejected"] += 1
            if verbose:
                print("Rejected", name, result["reason"])
            continue
        count["parsed"] += 1
        profile = {"tsx": "typescript", "jsx": "javascript"}.get(language, language)
        native = marks(predictions(shape, profile, text, False, False))
        helper = marks(predictions(shape, profile, text, False, True))
        shown = 0
        for i, (ch, want, seen, base, font) in enumerate(
            zip(text, expected, actual, helper, native, strict=True)
        ):
            if ch.isspace():
                continue
            count["visible"] += 1
            if want != "-":
                count["marked"] += 1
            for key, got in [("parser", seen), ("helper", base), ("font", font)]:
                if want != got:
                    count[key + ("_missed" if got == "-" else "_wrong")] += 1
            if verbose and want != seen and shown < 2:
                print(name, i, want, seen, repr(text[max(i - 14, 0) : i + 18]))
                shown += 1
    return counts


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    rows = list(corpus(args.directory, args.fresh))
    with TTFont(FONT) as font:
        counts = measure(rows, Shape(font), args.verbose)
    print_counts(counts)


def print_counts(counts):
    print(
        "Language Files Parsed Unscored Rejected Visible Marked FontWrong FontMissed HelperWrong HelperMissed ParserWrong ParserMissed"
    )
    counts = {**counts, "Total": sum(counts.values(), Counter())}
    for language, results in sorted(counts.items(), key=lambda x: x[0].lower()):
        columns = "files parsed unscored rejected visible marked font_wrong font_missed helper_wrong helper_missed parser_wrong parser_missed"
        print(language, *(results[key] for key in columns.split()))


if __name__ == "__main__":
    main()
