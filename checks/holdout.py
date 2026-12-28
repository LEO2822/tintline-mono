"""Score unseen source files selected by content hash from locked source archives."""

import re
import tarfile
import tomllib
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
from pathlib import Path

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


def select(files, limit=48):
    """Keep byte order and language counts independent of either font's scores."""
    by_language = defaultdict(dict)
    for name, language, data in files:
        if re.search(rb"[^\t\n\r -~]", data):
            continue
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        key = sha256(data).digest()
        by_language[language].setdefault(key, (name, language, data.decode("ascii")))
    for language in sorted(by_language):
        for key, sample in sorted(by_language[language].items())[:limit]:
            yield sample


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--reference", type=Path)
    options = parser.parse_args()
    files = list(select(sources(options.directory)))
    counts = Counter(lang for _, lang, _ in files)
    if set(counts) != set(LANGUAGES.values()):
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
        report(DemoFont(options.reference), files, hints=False, auto=True)
    print("\nTintline Mono Regular", identity(FONT)["sha256"])
    with TTFont(FONT) as font:
        shape = Shape(font)
    report(shape, files, hints=False, auto=True)
    report(shape, files, hints=False)
    report(shape, files, hints=True)


if __name__ == "__main__":
    main()
