"""Score eight additional projects from pinned archives without unpacking any code."""

import tarfile
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
from pathlib import Path

from fontTools.ttLib import TTFont

from checks.benchmark import FONT, identity
from checks.comparison import DemoFont
from checks.examples import report
from checks.holdout import select
from checks.parser_corpus import WEB, measure, print_counts
from tests.shaping import Shape
from tests.test_parity import compare

PACKAGES = {
    (
        "expressjs/express",
        "v5.1.0",
    ): "196543c68f57e8a3fd2992db6dc18bebe70e492a2a883f6bbccf8df72417ef77",
    (
        "vitejs/vite",
        "v6.2.0",
    ): "8adea71cb4bb908cf764d10539af2c8ca9647c1cc87ccb4964a020b85986f5df",
    (
        "pallets/flask",
        "3.1.0",
    ): "2b362a35e92c72df6da86b4ca2fdc2bc86d667a79e8a1791dc5bda97f5cbb060",
    (
        "BurntSushi/ripgrep",
        "14.1.1",
    ): "4dad02a2f9c8c3c8d89434e47337aa654cb0e2aa50e806589132f186bf5c2b66",
    (
        "madler/zlib",
        "v1.3.1",
    ): "17e88863f3600672ab49182f217281b6fc4d3c762bde361935e436a95214d05c",
    (
        "fmtlib/fmt",
        "11.1.4",
    ): "ac366b7b4c2e9f0dde63a59b3feb5ee59b67974b14ee5dc9ea8ad78aa2c1ee1e",
    (
        "go-chi/chi",
        "v5.2.1",
    ): "c66789b45e00def4339a65bfe0f7d8ac6895bfa0bdc5f15e4f9d901ec64ac880",
    (
        "sqlfluff/sqlfluff",
        "3.4.0",
    ): "09c87fd7021cede30d221d1cafbe055588f392dbc3f7ea1f313b4ca4bb89edc7",
}
FORMATS = {
    **WEB,
    ".py": "python",
    ".rs": "rust",
    ".cc": "cpp",
    ".cpp": "cpp",
    ".go": "go",
    ".sql": "sql",
    ".c": "c",
    ".json": "json",
}
PRECISE = {*WEB.values(), "rust", "python"}


def sources(directory):
    for (repo, tag), digest in PACKAGES.items():
        name = f"{repo.split('/')[1]}-{tag.removeprefix('v')}.tar.gz"
        with (directory / name).open("rb") as src:
            if file_digest(src, "sha256").hexdigest() != digest:
                raise ValueError(f"Unexpected content for {name}")
            src.seek(0)
            with tarfile.open(fileobj=src, mode="r:gz") as archive:
                for entry in archive:
                    language = FORMATS.get(Path(entry.name).suffix)
                    if language == "sql" and "/dialects/postgres/" not in entry.name:
                        continue
                    if language and entry.isfile() and 64 <= entry.size <= 65_536:
                        yield entry.name, language, archive.extractfile(entry).read()


def multilingual(rows, limit=96):
    languages = defaultdict(dict)
    for name, mode, data in rows:
        if mode in PRECISE:
            text = data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
            key = sha256(text.encode()).digest()
            languages[mode].setdefault(key, (name, mode, text))
    for group in sorted(languages):
        for _, row in sorted(languages[group].items())[:limit]:
            yield row


def describe(rows):
    print(len(rows), "files", dict(Counter(lang for _, lang, _ in rows)))
    print(
        "Content SHA-256",
        sha256(
            b"".join(sha256(text.encode()).digest() for _, _, text in rows)
        ).hexdigest(),
    )


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--verbose", action="store_true")
    options = parser.parse_args()
    rows = list(sources(options.directory))
    files = list(select((r for r in rows if r[1] not in ("jsx", "tsx")), limit=64))
    if {lang for _, lang, _ in files} != set(FORMATS.values()) - {"jsx", "tsx"}:
        raise ValueError("The nine language sample is incomplete")
    if next(compare([(lang, text) for _, lang, text in files]), None):
        raise ValueError("The browser and exporter disagree")
    print("ASCII, both scanners agree")
    describe(files)
    if options.reference:
        print("\nGeist Mono Highlight", identity(options.reference)["sha256"])
        report(DemoFont(options.reference), files, hints=False, auto=True)
    print("\nTintline Mono Regular", identity(FONT)["sha256"])
    with TTFont(FONT) as font:
        shape = Shape(font)
    report(shape, files, hints=False, auto=True)
    report(shape, files, hints=False)
    report(shape, files, hints=True)
    print("\nUTF-8 parser sample, includes JSX and TSX")
    precise = list(multilingual(rows))
    describe(precise)
    print_counts(measure(precise, shape, options.verbose))


if __name__ == "__main__":
    main()
