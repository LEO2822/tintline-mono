"""Compare local macOS Core Text with the HarfBuzz OpenType shaper."""

import json
import subprocess

from checks.benchmark import MIXED
from tintline.base import ROOT

CASES = {
    "": [
        *MIXED,
        'return "return"; // return',
        "let mut i: u32 = 1;",
        'x = "café";',
        'x\u0301 = "x\u0301"; // x\u0301',
        '"Путь" + "данные"',
        "Ы́ы́ Э́э́ Є́є́ Ю́ю́",
        "Ї́ї́ Ё́ё́ Й́й́ Ӣ́ӣ́",
        '"весны́" // моє́',
        '"ĔĕĬĭŎŏǓǔǾǿȞȟ" // ĸʻ',
        'Ĳĳ Ŀŀ ŉſ "ƷʒǮǯ" // Ĳ ĳ',
        "/* déjà vu */ return True",
        'print("hello")',
        " * Read the next row",
        "   * @param text",
        " */ return 42;",
        " *      FrOm users",
        " * price + adjustment",
    ],
    "ss01": [
        "coeff = (2.E-2, 1.e3, 4.)",
        "return n // size # Python",
        "if x is None:  # skip",
        "x = LIMIT",
        "yield start, end, kind",
        "assert not active",
        "int32 = int(self.value) + 42",
        "f = lambda: 3",
        "match = bytes(data); case = 2.3e-5j",
        "case frozenset(): pass",
    ],
    "ss02": ["foo // 5", "x-- // --", "int x = 0; /* return */", "SELECT(KEY);"],
    "ss02,ss05": [
        "let t = (1..4, 3., 1.e2, 4.abs());",
        "    * scale as f64;",
        "break 'outer; return 1;",
        "'outer: for n in 1..4 {",
        "let c = 'a';",
        "0..match x {",
        "let num = 0xFF_u128; let mark = &'z';",
        "let n: usize = 1_000usize;",
    ],
    "ss03": [
        "CREATE MATERIALIZED VIEW v AS SELECT t.id, 1.e-3 FROM t;",
        "COPY t FROM stdin; CREATE SCHEMA sales;",
        "   * quantity AS total,",
        "id--comment",
        "WHERE s LIKE '%\\' AND k = 'b'",
        "Select id FrOm users where active = True;",
        "select class, let, count(*) from users limit 10;",
        "CREATE FUNCTION f() RETURNS bigint LANGUAGE sql",
        "ALTER TABLE jobs ADD COLUMN n INT",
        "CREATE TYPE job AS ENUM ('start', 'stop')",
        "COMMENT ON COLUMN jobs.n IS 'count'",
        "sEleCT Okra, aNaLYze, EXISTS, JSONB, ID fRoM accounts",
        "CREATE TRIGGER save BEFORE UPDATE ON customers",
    ],
    "ss04": ["return */ let x = 1;"],
    "ss02,ss08": [
        " * return 42;",
        " */ return 'value';",
        "count * price",
        " *",
        "**/ x",
        "**ptr",
    ],
    "ss02,ss09": [
        "const n = [1.e3, 1.E-2, 3.];",
        "function fn() { const string = str; }",
        "async function get() {}",
        "[...new Set(a)]",
        "...await load()",
        r"return /^https?:\/\/[^/]+/gi.test(url);",
        "return'x'; const y = 0xFFn;",
        "  /[/'`]/g.test(s); // tail",
        "const result = a / b / c;",
    ],
    "ss02,ss10": [
        "type Foo = string | number",
        "const move = 3;",
        "function assert(x: unknown): asserts x is string {}",
        "const sep = /[\\]/*]/g;",
    ],
    "ss02,ss11": [
        "int val = 0;",
        "register int x;",
        "static_assert(ok);",
        "uintptr_t mask = 0xFFULL;",
        "thread_local uint32_t count;",
        "_Bool flag; int *restrict p = 0;",
    ],
    "ss02,ss12": [
        "constexpr int n = 42;",
        "template<class T> struct S {};",
        "static_assert(true); thread_local float x = 1.f;",
        "constinit auto m = 0xF'F'0ULL;",
        "template <typename T> requires C<T> auto f(T x) { return 0x1.8p-3; }",
    ],
    "ss02,ss13": [
        "v := 1.e+32i + 0x1.e3p-1",
        "for _, val := range nums {",
        "type Set map[string]bool",
        "const index = iota",
        "func Unique[T comparable](x T) { v := 0x_FF }",
        "var z complex128 = 2 + 3i",
        "path := `path\\` + file",
    ],
    "calt=0,ss06": ["return 3; // string"],
    "calt=0,ss07": ['return 3; "comment"'],
    "calt=0": ["return parseInt('42');"],
}


def shape(engine, font, variation, features, lines):
    args = [
        "hb-shape",
        f"--shapers={engine}",
        "--no-glyph-names",
        "--output-format=json",
    ]
    if features:
        args.append(f"--features={features}")
    if variation:
        args.append(f"--variations=wght={variation}")
    result = subprocess.run(
        [*args, font],
        input="\n".join(lines) + "\n",
        capture_output=True,
        text=True,
        check=True,
    )
    output = [json.loads(line) for line in result.stdout.splitlines()]
    if len(output) != len(lines):
        raise RuntimeError(f"Incomplete shaping output: {result.stderr[:160]}")
    return [positions(run) for run in output]


def positions(run):
    # Core Text can move the pen to a mark and back. HarfBuzz uses an offset
    # from the next cell. Compare the drawn origins and final pen position.
    x = y = 0
    result = []
    for glyph in run:
        result.append((glyph["g"], glyph["cl"], x + glyph["dx"], y + glyph["dy"]))
        x += glyph["ax"]
        y += glyph["ay"]
    result.append((x, y))
    return result


def main():
    count = 0
    failures = []
    for style, weight in [
        ("Regular", None),
        ("Bold", None),
        *(("Variable", weight) for weight in range(100, 901, 100)),
        ("Variable", 545),
    ]:
        path = ROOT / f"fonts/TintlineMono-{style}.ttf"
        for features, lines in CASES.items():
            first = shape("coretext", path, weight, features, lines)
            second = shape("ot", path, weight, features, lines)
            for line, a, b in zip(lines, first, second, strict=True):
                count += 1
                if a != b:
                    failures.append((style, weight, features, line))
                    if len(failures) <= 6:
                        print(
                            failures[-1],
                            next(
                                ((x, y) for x, y in zip(a, b) if x != y),
                                (len(a), len(b)),
                            ),
                        )
    if failures:
        raise SystemExit(f"{len(failures)} of {count} cases differ")
    print(f"Core Text and HarfBuzz agree on all {count} runs.")


if __name__ == "__main__":
    main()
