"""Measure warm HarfBuzz shaping of the same text in one or more local fonts."""

import argparse
import hashlib
import json
import math
import platform
import statistics
import time
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

from tintline.base import ROOT

FONT = ROOT / "fonts/TintlineMono-Regular.ttf"
MIXED = Path(__file__).with_name("corpus.txt").read_text().splitlines()
SAMPLES = {
    "mixed": MIXED,
    "long_code": ["const id = read(7); " * 100],
    "long_string": ['"' + "a" * 1998 + '"'],
    "plain_identifier": ["a" * 2000],
}


def shape(font, lines, features):
    for line in lines:
        buffer = hb.Buffer()
        buffer.add_str(line)
        buffer.guess_segment_properties()
        hb.shape(font, buffer, features)


def measure(font, lines, features, samples):
    for _ in range(4):
        shape(font, lines, features)

    def elapsed(repeats):
        start = time.perf_counter_ns()
        for _ in range(repeats):
            shape(font, lines, features)
        return (time.perf_counter_ns() - start) / repeats

    # Keep fast samples well above clock resolution. A single comparison unit
    # is always one complete pass over the same lines.
    repeats = min(500, max(1, round(8_000_000 / elapsed(1))))
    times = sorted(elapsed(repeats) for _ in range(samples))
    median = statistics.median(times)
    chars = sum(map(len, lines))
    return {
        "characters": chars,
        "lines": len(lines),
        "repeats_per_sample": repeats,
        "median_us": round(median / 1000, 2),
        "p95_us": round(times[math.ceil(samples * 0.95) - 1] / 1000, 2),
        "median_ns_per_character": round(median / chars, 2),
    }


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def run(path, samples, **features):
    with TTFont(path) as source:
        info = {
            "family": source["name"].getDebugName(1),
            "glyphs": len(source.getGlyphOrder()),
            "codepoints": len(source.getBestCmap()),
            "lookups": source["GSUB"].table.LookupList.LookupCount
            if "GSUB" in source
            else 0,
        }
    info["ttf"] = identity(path)
    web = path.with_suffix(".woff2")
    if web.is_file():
        info["woff2"] = identity(web)
    font = hb.Font(hb.Face(path.read_bytes()))
    info["features"] = features
    info["timing"] = {
        name: measure(font, lines, features, samples) for name, lines in SAMPLES.items()
    }
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reference",
        type=Path,
        help="Optional comparison TTF. Keep its WOFF2 alongside it to report both sizes.",
    )
    parser.add_argument("--font", type=Path, default=FONT)
    parser.add_argument(
        "--variable",
        action="store_true",
        help="Include the shipped variable font at its default weight.",
    )
    parser.add_argument("--samples", type=int, default=25)
    args = parser.parse_args()
    if args.samples < 5:
        parser.error("Use at least five samples.")
    results = {
        "system": platform.system(),
        "architecture": platform.machine(),
        "harfbuzz": hb.version_string(),
        "python": platform.python_version(),
        "samples": args.samples,
        "corpus_sha256": identity(Path(__file__).with_name("corpus.txt"))["sha256"],
        "plain": run(args.font, args.samples, calt=False),
        "tintline": run(args.font, args.samples),
    }
    if args.variable:
        results["variable"] = run(
            FONT.with_name("TintlineMono-Variable.ttf"), args.samples
        )
    if args.reference:
        results["reference"] = run(args.reference, args.samples)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
