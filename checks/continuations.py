"""Score leading stars against their full file context in local source trees."""

import re
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path

from fontTools.ttLib import TTFont

from checks.accuracy import reference
from checks.benchmark import FONT, identity
from checks.comparison import DemoFont
from tests.shaping import Shape
from tintline.color import Role

LANGUAGES = {
    ".c": "c",
    ".h": "cpp",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".js": "javascript",
    ".mjs": "javascript",
    ".ts": "typescript",
    ".rs": "rust",
    ".go": "go",
    ".sql": "sql",
}
STARTS = re.compile(r"(?:^|[\n\t])( *(\*)[^\n\t]*)")


def basic_cases():
    for indent in (1, 2, 4, 7):
        for code in (
            "* rate",
            "* rate + tax",
            "* (count - 1)",
            "*ptr = value;",
            "* scale as f64;",
            "* weight for w in items",
            "* value if enabled",
            "* quantity AS total,",
            "*  12",
            "* FROM data",
            "*   INTO cache",
            "* " + " " * 24 + "FrOm data",
        ):
            yield " " * indent + code
    yield "*/5 * * * *"
    yield "  * @taxrate"
    # In isolation these expressions can also look like documentation.
    yield " * @taxrate"
    yield " *  unit_price"


def rows(roots):
    seen = set()
    files, counts = Counter(), Counter()
    for root in roots:
        if not root.is_dir():
            raise ValueError(f"Missing source directory: {root}")
        for path in sorted(root.rglob("*")):
            language = LANGUAGES.get(path.suffix)
            if not language or path.is_symlink() or not path.is_file():
                continue
            if path.stat().st_size > 2_000_000:
                continue
            data = path.read_bytes()
            digest = sha256(data).digest()
            if digest in seen:
                continue
            seen.add(digest)
            files[language] += 1
            text = (
                data.decode("utf-8", errors="ignore")
                .replace("\r\n", "\n")
                .replace("\r", "\n")
            )
            if not STARTS.search(text):
                continue
            expected = reference(text, language)
            for item in STARTS.finditer(text):
                line = item[1]
                comment = expected[item.start(2)] == Role.COMMENT
                counts[line, comment] += 1
    print(f"{len(seen):,} distinct files", dict(sorted(files.items())))
    print("SHA-256 of sorted file digests", sha256(b"".join(sorted(seen))).hexdigest())
    if not counts:
        raise ValueError("No leading stars in these paths")
    return counts


def evaluate(shape, samples, **features):
    def is_comment(line):
        return shape.colors(line, **features)[line.index("*")] == Role.COMMENT

    totals = Counter()
    for (line, expected), count in samples.items():
        totals[expected, is_comment(line)] += count
    found, missed = totals[True, True], totals[True, False]
    extra, correct = totals[False, True], totals[False, False]
    print(f"Detected {found:,} of {found + missed:,} comment stars.")
    print(f"Miscolored {extra:,} of {extra + correct:,} other stars.")
    controls = list(basic_cases())
    mistakes = sum(map(is_comment, controls))
    print(f"Miscolored {mistakes} of {len(controls)} non-comment controls.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--reference", type=Path)
    options = parser.parse_args()
    samples = rows(options.paths)
    print(
        f"{sum(samples.values()):,} leading stars, {len(samples):,} distinct row and label pairs"
    )
    with TTFont(FONT) as font:
        print("Tintline Mono Regular", identity(FONT)["sha256"])
        shape = Shape(font)
        evaluate(shape, samples)
        print("Tintline Mono Regular with documentation settings (ss02 and ss08)")
        evaluate(shape, samples, ss02=True, ss08=True)
    if options.reference:
        print("Geist Mono Highlight", identity(options.reference)["sha256"])
        evaluate(DemoFont(options.reference), samples)


if __name__ == "__main__":
    main()
