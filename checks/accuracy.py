"""Compare the shipped font with independent Pygments lexers on local code."""

import re
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path

import fontTools
from fontTools.ttLib import TTFont
from pygments.lexers import get_lexer_by_name
from pygments.token import Comment, Keyword, Name, Number, Operator, String

from checks.benchmark import FONT, MIXED
from codeblock import regions
from tests.shaping import Shape
from tintline.base import ROOT
from tintline.color import Role

PROFILES = {
    "python": {"ss01": True},
    "rust": {"ss02": True, "ss05": True},
    "sql": {"ss03": True},
    "mysql": {"ss03": True},
    "javascript": {"ss02": True, "ss09": True},
    "typescript": {"ss02": True, "ss10": True},
    "c": {"ss02": True, "ss11": True},
    "cpp": {"ss02": True, "ss12": True},
    "go": {"ss02": True, "ss13": True},
    "json": {"ss02": True},
}
SECTIONS = (
    ("javascript", 7),
    ("typescript", 11),
    ("python", 19),
    ("rust", 27),
    ("sql", 33),
    ("c", 37),
    ("go", 41),
    ("json", 42),
)
CATEGORIES = (Role.STRING, Role.COMMENT, Role.NUMBER, Role.KEYWORD)


def code_samples(extended):
    start = 0
    for language, end in SECTIONS:
        yield language, language, "\n".join(MIXED[start:end]) + "\n"
        start = end
    if start != len(MIXED):
        raise ValueError("Update language boundaries for checks/corpus.txt")
    if extended:
        for file in sorted((ROOT / "tintline").glob("*.py")):
            yield file.name, "python", file.read_text()
        for file, lang in [
            ("build.py", "python"),
            ("codeblock.py", "python"),
            ("release.py", "python"),
            ("playground.js", "javascript"),
            ("package.json", "json"),
        ]:
            yield file, lang, (ROOT / file).read_text()


def library_samples():
    """Use the installed, version-pinned library without copying its source."""
    root = Path(fontTools.__file__).parent
    paths = sorted(root.rglob("*.py"))
    if not paths:
        raise ValueError("The installed fontTools package has no Python sources")
    digest = sha256()
    for path in paths:
        data = path.read_bytes()
        digest.update(data)
        yield path.relative_to(root).as_posix(), "python", data.decode("utf-8")
    print(f"fontTools {fontTools.__version__}, {len(paths)} Python files")
    print(f"Source SHA-256 {digest.hexdigest()}")


def category(token, language):
    if token in Comment.Preproc or token in Comment.PreprocFile:
        return None
    # Rust's /// and //! are comments. The lexer labels them as docstrings.
    if token in Comment or (language == "rust" and token in String.Doc):
        return Role.COMMENT
    if token in Number:
        return Role.NUMBER
    if token in String or (language == "json" and token in Name.Tag):
        return Role.STRING
    if token in Keyword or token in Operator.Word:
        return Role.KEYWORD
    return None


def predictions(shape, language, source, auto, blocks):
    normal = {} if auto else PROFILES[language]
    hints = list(regions(source, language)) if blocks else []
    pos = 0
    predicted = []

    def append(text, features):
        for part in re.split(r"([\n\r\t])", text):
            if not part:
                continue
            if part in {"\n", "\r", "\t"}:
                predicted.append(None)
                continue
            colors = shape.colors(part, **features)
            if len(colors) != len(part):
                raise ValueError(f"Expected one character per glyph in {part!r}")
            predicted.extend(colors)

    for start, end, kind in hints:
        append(source[pos:start], normal)
        features = {"calt": False}
        if kind != "plain":
            features["ss06" if kind == "string" else "ss07"] = True
        append(source[start:end], features)
        pos = end
    append(source[pos:], normal)
    return predicted


def tokens(source, language, lexer_name=None):
    # Embedded PostgreSQL lexers restart their offsets inside a dollar quote.
    # Use token order and reject any stream that changes the original text.
    lexer = get_lexer_by_name(lexer_name or language)
    offset = 0
    for _, kind, part in lexer.get_tokens_unprocessed(source):
        if not source.startswith(part, offset):
            raise ValueError(f"{lexer.name} changed text at {offset}")
        yield offset, kind, part
        offset += len(part)
    if offset != len(source):
        raise ValueError(f"{lexer.name} skipped input")


def reference(source, language, lexer_name=None):
    expected = []
    for _, kind, part in tokens(source, language, lexer_name):
        expected.extend([category(kind, language)] * len(part))
    return expected


def group(role):
    if role in (Role.TYPE, Role.VALUE):
        return Role.KEYWORD
    return None if role == Role.CALL else role


def score(shape, language, source, auto, verbose, blocks, lexer_name=None):
    expected = reference(source, language, lexer_name)
    predicted = predictions(shape, language, source, auto, blocks)
    counts = Counter()
    pos = 0
    for line_number, line in enumerate(source.splitlines(keepends=True), 1):
        text = line.rstrip("\r\n")
        actual = predicted[pos : pos + len(text)]
        mismatches = []
        for i, (ch, got) in enumerate(zip(text, actual, strict=True)):
            if ch.isspace():
                continue
            want = expected[pos + i]
            got = group(got)
            counts[(want, got)] += 1
            if want != got:
                mismatches.append(ch)
        if verbose and mismatches:
            print(
                f"{language} {line_number}: {text.strip()[:90]} | {''.join(mismatches)[:36]}"
            )
        pos += len(line)
    return counts


def summarize(counts):
    report = {}
    for role in CATEGORIES:
        reference = sum(v for (r, _), v in counts.items() if r == role)
        predicted = sum(v for (_, p), v in counts.items() if p == role)
        correct = counts[(role, role)]
        report[role.name.lower()] = (correct, predicted, reference)
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--font", type=Path, default=FONT)
    parser.add_argument(
        "--blocks",
        action="store_true",
        help="Measure the optional script-free HTML hints.",
    )
    parser.add_argument(
        "--auto",
        action="store_true",
        help="Use the default font without comment profiles.",
    )
    samples = parser.add_mutually_exclusive_group()
    samples.add_argument(
        "--project",
        action="store_true",
        help="Include local files with multiline strings and embedded code.",
    )
    samples.add_argument(
        "--library",
        action="store_true",
        help="Score the Python files from the installed fontTools package alone.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show disagreements with the independent lexer.",
    )
    args = parser.parse_args()
    with TTFont(args.font) as font:
        shape = Shape(font)
    total = Counter()
    corpus = library_samples() if args.library else code_samples(args.project)
    for _, language, text in corpus:
        total.update(score(shape, language, text, args.auto, args.verbose, args.blocks))
    print(f"{sum(total.values()):,} non-space characters")
    for category, (correct, predicted, reference) in summarize(total).items():
        print(
            f"{category:>9}  {correct:>6,} match  {predicted:>6,} predicted  {reference:>6,} reference   precision {correct / max(predicted, 1):.2%}  recall {correct / max(reference, 1):.2%}"
        )


if __name__ == "__main__":
    main()
