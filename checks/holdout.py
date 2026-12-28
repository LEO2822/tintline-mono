"""Score reproducible code samples selected by content hash from locked archives."""

import re
import tarfile
import tomllib
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
from itertools import chain
from pathlib import Path
from zipfile import ZipFile

from fontTools.ttLib import TTFont

from checks.benchmark import FONT, identity
from checks.comparison import DemoFont
from checks.examples import report
from tests.shaping import Shape
from tests.test_parity import compare
from tintline.base import ROOT

PACKAGES = ("brotli", "cffi", "playwright", "ruff", "uharfbuzz")
LANGUAGES = {
    ".c": "c",
    ".cc": "cpp",
    ".js": "javascript",
    ".json": "json",
    ".py": "python",
    ".rs": "rust",
}

EXTRA = {
    "sqlc-1.29.0.zip": (
        "https://proxy.golang.org/github.com/sqlc-dev/sqlc/@v/v1.29.0.zip",
        "c7e715fb5d4053d0c685b8955d642a89f10bdd9990cbe9476361f7e7385158a6",
    ),
    "zod-4.1.12.tgz": (
        "https://registry.npmjs.org/zod/-/zod-4.1.12.tgz",
        "2ef9d7a7d822b059c9bd21f87caa4fdc48220d437353678984df942fb67b43fa",
    ),
}


def additional(directory, *, reserve=False):
    """Read raw source bytes only, without installing or running the packages."""
    for name, (url, digest) in EXTRA.items():
        path = directory / name
        if not path.is_file():
            raise ValueError(f"Supply {url} as {name}")
        with path.open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != digest:
                raise ValueError(f"Wrong archive checksum for {name}")
        if not reserve:
            print(name, "sha256:" + digest)

    with ZipFile(directory / "sqlc-1.29.0.zip") as archive:
        for info in archive.infolist():
            name = info.filename
            if not 128 <= info.file_size <= 65_536:
                continue
            if reserve:
                if name.endswith(".sql") and "/mysql/" in name:
                    yield name, "sql", archive.read(info)
                elif name.endswith(".json"):
                    yield name, "json", archive.read(info)
            elif name.endswith(".go"):
                yield name, "go", archive.read(info)
            elif name.endswith(".sql") and "/postgresql/" in name:
                yield name, "sql", archive.read(info)
    with tarfile.open(directory / "zod-4.1.12.tgz", "r:gz") as archive:
        for item in archive:
            if not item.isfile() or not 128 <= item.size <= 65_536:
                continue
            if reserve and item.name.endswith(".js"):
                yield item.name, "javascript", archive.extractfile(item).read()
            elif (
                not reserve
                and item.name.startswith("package/src/")
                and item.name.endswith(".ts")
            ):
                yield item.name, "typescript", archive.extractfile(item).read()


def sources(directory):
    with (ROOT / "uv.lock").open("rb") as lock:
        entries = {p["name"]: p for p in tomllib.load(lock)["package"]}
    for package in PACKAGES:
        entry = entries[package]["sdist"]
        path = directory / entry["url"].rsplit("/", 1)[1]
        if not path.is_file() or path.stat().st_size != entry["size"]:
            raise ValueError("Supply the source archive from " + entry["url"])
        with path.open("rb") as file:
            if "sha256:" + file_digest(file, "sha256").hexdigest() != entry["hash"]:
                raise ValueError(f"Wrong archive checksum for {package}")
            print(path.name, entry["hash"])
            file.seek(0)
            with tarfile.open(fileobj=file, mode="r:gz") as archive:
                for item in archive:
                    language = LANGUAGES.get(Path(item.name).suffix)
                    if language and item.isfile() and 128 <= item.size <= 65_536:
                        yield item.name, language, archive.extractfile(item).read()


def select(files, limit=48, *, exclude=frozenset()):
    """Keep byte order and language counts independent of either font's scores."""
    by_language = defaultdict(dict)
    for name, language, data in files:
        if re.search(rb"[^\t\n\r -~]", data):
            continue
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        key = sha256(data).digest()
        if key in exclude:
            continue
        by_language[language].setdefault(key, (name, language, data.decode("ascii")))
    for language in sorted(by_language):
        for key, sample in sorted(by_language[language].items())[:limit]:
            yield sample


def reserve_sample(files, extra, limit=48):
    pool = list(files)
    first = list(select(pool, limit))
    exclude = {sha256(text.encode()).digest() for _, _, text in first}
    second = list(select(pool, limit, exclude=exclude))
    # Skip compiled copies of TypeScript files in either sample.
    compiled = {
        name.replace("package/src/", "package/").removesuffix(".ts") + ".js"
        for name, language, _ in first + second
        if language == "typescript"
    }
    more = (item for item in extra if item[0] not in compiled)
    return select(chain(pool, more), limit, exclude=exclude)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--reference", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--all",
        action="store_true",
        help="Add Go, PostgreSQL and TypeScript to the original six-language sample",
    )
    mode.add_argument(
        "--reserve",
        action="store_true",
        help="Exclude the nine-language sample and include separate JS, JSON and MySQL examples",
    )
    parser.add_argument("--font", type=Path, default=FONT)
    options = parser.parse_args()
    corpus = sources(options.directory)
    languages = set(LANGUAGES.values())
    if options.all or options.reserve:
        corpus = chain(corpus, additional(options.directory))
        languages.update(("go", "sql", "typescript"))
    if options.reserve:
        files = list(
            reserve_sample(corpus, additional(options.directory, reserve=True))
        )
        print("Reserve sample, MySQL lexer, no shared source hashes with --all")
    else:
        files = list(select(corpus))
    sql = "mysql" if options.reserve else "postgresql"
    counts = Counter(lang for _, lang, _ in files)
    if set(counts) != languages:
        raise ValueError("Missing samples for a language")
    if next(compare([(lang, text) for _, lang, text in files]), None):
        raise ValueError("The browser and exporter disagree")
    print(f"{len(files)} files, both scanners agree on all ranges")
    print(", ".join(f"{lang} {n}" for lang, n in counts.items()))
    print(
        "Selected content SHA-256",
        sha256(
            b"".join(sha256(text.encode()).digest() for _, _, text in files)
        ).hexdigest(),
    )
    if options.reference:
        print("\nGeist Mono Highlight", identity(options.reference)["sha256"])
        report(
            DemoFont(options.reference), files, hints=False, auto=True, sql_lexer=sql
        )
    print("\nTintline Mono Regular", identity(options.font)["sha256"])
    with TTFont(options.font) as font:
        shape = Shape(font)
    report(shape, files, hints=False, auto=True, sql_lexer=sql)
    report(shape, files, hints=False, sql_lexer=sql)
    report(shape, files, hints=True, sql_lexer=sql)


if __name__ == "__main__":
    main()
