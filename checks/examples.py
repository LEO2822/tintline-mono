"""Score independent examples in the locked Pygments source archive without extracting it."""

import tarfile
import tomllib
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from fontTools.ttLib import TTFont

from checks.accuracy import FONT, score, summarize
from tests.shaping import Shape
from tests.test_parity import compare
from tintline.base import ROOT

LANGUAGES = {
    "c": "c",
    "cpp": "cpp",
    "js": "javascript",
    "ts": "typescript",
    "go": "go",
    "rust": "rust",
    "postgresql": "sql",
    "json": "json",
}


def samples(path):
    with (ROOT / "uv.lock").open("rb") as lock:
        entry = next(
            p for p in tomllib.load(lock)["package"] if p["name"] == "pygments"
        )
    expected = entry["sdist"]
    if (
        path.stat().st_size != expected["size"]
        or "sha256:" + sha256(path.read_bytes()).hexdigest() != expected["hash"]
    ):
        raise ValueError("Expected the locked source archive at " + expected["url"])
    print("Pygments", entry["version"], expected["hash"])
    prefix = f"pygments-{entry['version']}/tests/examplefiles/"
    with tarfile.open(path, "r:gz") as archive:
        for member in archive:
            if (
                not member.isfile()
                or not member.name.startswith(prefix)
                or member.name.endswith(".output")
            ):
                continue
            name = member.name.removeprefix(prefix)
            folder = name.partition("/")[0]
            if folder in LANGUAGES:
                source = archive.extractfile(member).read().decode("utf-8-sig")
                yield (
                    name,
                    LANGUAGES[folder],
                    source.replace("\r\n", "\n").replace("\r", "\n"),
                )


def ratio(correct, count):
    return f"{correct / count * 100:.1f}" if count else "-"


def report(shape, files, hints, *, auto=False, sql_lexer="postgresql"):
    counts = defaultdict(Counter)
    total = Counter()
    mode = "multiline hints" if hints else "font with language profile"
    print("\nMode", "default font settings" if auto else mode)
    for name, language, text in files:
        lexer = sql_lexer if language == "sql" else language
        result = score(shape, language, text, auto, False, hints, lexer)
        counts[language].update(result)
        total.update(result)
    counts["total"] = total
    print(
        "language      characters    strings      comments      numbers      keywords"
    )
    print(
        "Each pair is precision and recall (%). A dash means no predicted or reference characters."
    )
    for lang, result in counts.items():
        print(f"{lang:12} {sum(result.values()):>9,}", end="")
        for correct, predicted, reference in summarize(result).values():
            print(
                f"  {ratio(correct, predicted):>5}/{ratio(correct, reference):>5}",
                end="",
            )
        print()
    print("Group      match  predicted  reference")
    for key, (match, predicted, reference) in summarize(total).items():
        print(f"{key:9} {match:>6,} {predicted:>10,} {reference:>10,}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--font", type=Path, default=FONT)
    options = parser.parse_args()
    files = list(samples(options.archive))
    if {lang for _, lang, _ in files} != set(LANGUAGES.values()):
        raise ValueError("Missing language examples")
    if next(compare([(lang, code) for _, lang, code in files]), None):
        raise ValueError("The browser and exporter disagree")
    print(f"{len(files)} files, both scanners agree on all ranges")
    print(
        ", ".join(
            f"{lang} {n}" for lang, n in Counter(lang for _, lang, _ in files).items()
        )
    )
    with TTFont(options.font) as font:
        shape = Shape(font)
    for hints in [False, True]:
        report(shape, files, hints)


if __name__ == "__main__":
    main()
