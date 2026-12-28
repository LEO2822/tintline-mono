"""Check both runtimes on the same unfinished, escaped and mixed-script input."""

import json
import random
import subprocess
import unittest

from codeblock import PROFILES, regions
from tintline.base import ROOT

FRAGMENTS = [
    " ",
    "\n",
    "\t",
    "/*",
    "*/",
    "//",
    "#",
    "--",
    "(",
    ")",
    "{",
    "}",
    "$",
    "`",
    "${",
    '"',
    "'",
    "\\",
    "'''",
    '"""',
    "a",
    "é",
    "中",
    "🚀",
    "٠",
    "\u0301",
    "'🦀'",
    "ᄆ",
    "𐐀",
    "0",
    "_",
    "=",
    "+",
    ",",
    "2.3",
    "E'",
    'r##"',
    '"##',
    'R"(',
    ')"',
    "$tag$",
    "$$",
    "[/*]",
    "/[a-z]/",
    "if ",
    "case ",
    "return ",
    "1'000",
    ";",
]

COMPARE = r"""
import {readFileSync} from 'node:fs';
import {profiles, regions} from './web/scan.js';
const input = JSON.parse(readFileSync(0, "utf8"));
const results = input.map(([lang, text]) => {
  let last = 0;
  return regions(text, lang).map(([start, end, role]) => {
    const value = [text.slice(last, start), role, text.slice(start, end)];
    last = end;
    return value;
  });
});
process.stdout.write(JSON.stringify([profiles, results]));
"""


def compare(samples):
    output = subprocess.run(
        ["bun", "--eval", COMPARE],
        cwd=ROOT,
        input=json.dumps(samples),
        text=True,
        capture_output=True,
        timeout=30,
        check=True,
    )
    profiles, results = json.loads(output.stdout)
    if profiles != PROFILES:
        raise AssertionError("Runtime and exporter profiles differ")
    for (language, source), actual in zip(samples, results, strict=True):
        expected = []
        last = 0
        for start, end, role in regions(source, language):
            expected.append([source[last:start], role, source[start:end]])
            last = end
        if expected != actual:
            yield language, source, expected, actual


class ParityTest(unittest.TestCase):
    def test_unfinished_input_in_both_runtimes(self):
        generator = random.Random(415)
        samples = [
            (
                language,
                "".join(generator.choices(FRAGMENTS, k=generator.randrange(1, 70))),
            )
            for language in PROFILES
            for _ in range(1000)
        ]
        self.assertIsNone(next(compare(samples), None))
