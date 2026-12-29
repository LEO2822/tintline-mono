import base64
import json
import os
import re
import subprocess
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory

from codeblock import PALETTES, regions, render, standalone
from tintline.base import ROOT


class Inspect(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.text = ""
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)

    def handle_data(self, data):
        self.text += data


class BlockTest(unittest.TestCase):
    def test_unrepresentable_text_never_overwrites_a_valid_export(self):
        for bad in ["a\0b", "\ud800", "\udfff"]:
            for export in (render, standalone):
                with self.assertRaisesRegex(ValueError, "HTML cannot preserve"):
                    export(bad, "javascript")
        with TemporaryDirectory() as temp:
            target = Path(temp) / "previous.html"
            target.write_bytes(b"previous")
            for data in (b"n = 3\0", b"\xf0\x80\xa1"):
                result = subprocess.run(
                    [
                        sys.executable,
                        ROOT / "codeblock.py",
                        "-l",
                        "python",
                        "-o",
                        target,
                    ],
                    input=data,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 2)
                self.assertNotIn(b"Traceback", result.stderr)
                self.assertEqual(target.read_bytes(), b"previous")

    def test_export_stays_utf8_under_a_legacy_console_encoding(self):
        cmd = [sys.executable, ROOT / "codeblock.py", "--language", "python"]
        env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
        source = 'value = "café 日本"\n# Здравствуйте\n'
        expected = (render(source, "python") + "\n").encode("utf-8")
        pipe = subprocess.run(
            cmd, env=env, input=source.encode(), capture_output=True, check=True
        )
        self.assertEqual(pipe.stdout, expected)
        with TemporaryDirectory() as temp:
            code = Path(temp) / "example.py"
            target = code.with_suffix(".html")
            code.write_bytes(source.encode())
            export = subprocess.run(
                [*cmd, code, "-o", target], env=env, capture_output=True, check=True
            )
            self.assertEqual(export.stdout, b"")
            self.assertEqual(target.read_bytes(), expected)
            blocked = subprocess.run(
                [*cmd, code, "-o", code], env=env, capture_output=True, check=False
            )
            self.assertNotEqual(blocked.returncode, 0)
            self.assertEqual(code.read_bytes(), source.encode())

    def test_shared_regions(self):
        fixtures = Path(__file__).with_name("regions.jsonl")
        for row in fixtures.read_text(encoding="utf-8").splitlines():
            lang, *parts = json.loads(row)
            with self.subTest(row=row):
                text = ""
                expected = []
                for part in parts:
                    if isinstance(part, str):
                        text += part
                    else:
                        ((role, body),) = part.items()
                        expected.append((len(text), len(text) + len(body), role))
                        text += body
                self.assertEqual(list(regions(text, lang)), expected)
                normalized = text.replace("\r\n", "\n").replace("\r", "\n")
                self.assertEqual(Inspect(render(text, lang)).text, normalized)

    def test_portable_pages_embed_one_matching_font_and_its_license(self):
        root = Path(__file__).resolve().parents[1]
        for value, face in [("hello", "ASCII"), ("café", "Latin"), ("мир", "Regular")]:
            text = f'return "{value}</style><script>bad()</script>";'
            page = standalone(text, "javascript", "auto")
            (payload,) = re.findall(r'data:font/woff2;base64,([^"]+)', page)
            self.assertEqual(
                base64.b64decode(payload, validate=True),
                (root / "fonts" / f"TintlineMono-{face}.woff2").read_bytes(),
            )
            result = Inspect(page)
            self.assertIn((root / "OFL.txt").read_text(), result.text)
            self.assertIn(text, result.text)
            self.assertNotIn("script", result.tags)
            self.assertNotIn("link", result.tags)
            self.assertEqual(page.count("url("), 1)
            if face == "ASCII":
                self.assertLess(len(page.encode()), 34_000)

    def test_portable_styles_keep_the_selected_profile_and_accessibility(self):
        features = [
            "python",
            "json",
            "sql",
            None,
            "rust",
            None,
            None,
            None,
            "javascript",
            "typescript",
            "c",
            "cpp",
            "go",
        ]
        for tag, language in enumerate(features, start=1):
            if language:
                page = standalone("x", language, "auto")
                self.assertIn(f'"ss{tag:02}" 1', page)
                self.assertIn("prefers-color-scheme:dark", page)
                self.assertIn("forced-colors:active", page)
                self.assertIn("print{", page)
                self.assertNotIn("data-subset=", page)
        for palette in PALETTES:
            page = standalone("x", "python", palette)
            self.assertNotIn('"ss10"', page)
            if palette in ("clay", "lagoon", "signal"):
                self.assertIn(f"@font-palette-values --tintline-{palette}", page)
            else:
                self.assertNotIn("@font-palette-values", page)

    def test_custom_delimiters_and_mixed_scripts(self):
        for language, token in [
            ("rust", 'r##"say "hello"# // here\n</span>"##'),
            ("rust", 'br"abc\\"'),
            ("cpp", 'u8R"MSG(body )" /* x */\n)MSG"'),
            ("cpp", 'R"(some "quoted" text)"'),
            ("sql", "$tag$it's $$ -- not a comment\n$tag$"),
            ("sql", "$$begin /* x */ end$$"),
            ("javascript", '"Hello, мир"'),
            ("python", '"""a " here"""'),
        ]:
            with self.subTest(token=token):
                text = f"x = {token}; return 1;"
                self.assertEqual(
                    list(regions(text, language)), [(4, 4 + len(token), "string")]
                )
                doc = Inspect(render(text, language, "auto"))
                self.assertEqual(doc.text, text)
                self.assertEqual(doc.tags, ["pre", "code", "span"])

    def test_nested_comments_and_dollar_boundaries(self):
        for language in ("rust", "sql"):
            body = "/* outer /* inner */ return */"
            self.assertEqual(
                list(regions(body + " x", language)), [(0, len(body), "comment")]
            )
        self.assertEqual(list(regions("SELECT id$tag$, $1, $2", "sql")), [])
        self.assertEqual(list(regions('nameR"(x)"', "cpp")), [])
        self.assertEqual(list(regions("$$abc", "sql")), [(0, 5, "string")])

    def test_minimal_markup_and_html_escaping(self):
        source = '\nreturn "</code></pre><script>bad</script> & <";\n// <i>text</i>'
        doc = Inspect(render(source, "javascript"))
        self.assertEqual(doc.text, source)
        self.assertEqual(doc.tags, ["pre", "code"])
        with self.assertRaises(ValueError):
            render("a", "sql", '" onclick="do()')

    def test_multiline_spans(self):
        for language, source, spans in [
            (
                "javascript",
                "const s = `abc\n// a\nb`; return 0;",
                [("`abc\n// a\nb`", "string")],
            ),
            (
                "typescript",
                '"/*"; /* x\nlet y = 0; */ alarm()',
                [("/* x\nlet y = 0; */", "comment")],
            ),
            (
                "python",
                'x = """a\n# example\nb""" + y',
                [('"""a\n# example\nb"""', "string")],
            ),
            ("c", "/* */ // ignored /*\n  x = 2;", []),
            (
                "rust",
                "fn f<'a>() { /* a\n/* b */ c */ }",
                [("/* a\n/* b */ c */", "comment")],
            ),
            ("go", "x := `a\\\nb`", [("`a\\\nb`", "string")]),
            ("sql", "SELECT 'it''s\nopen' -- quote", [("'it''s\nopen'", "string")]),
            ("python", "# note\treturn", [("# note\treturn", "comment")]),
        ]:
            with self.subTest(language=language):
                actual = [
                    (source[start:end], kind)
                    for start, end, kind in regions(source, language)
                ]
                self.assertEqual(actual, spans)
                doc = Inspect(render(source, language))
                self.assertEqual(doc.text, source)
                self.assertEqual(doc.tags, ["pre", "code"] + ["span"] * len(spans))

    def test_incomplete_and_adjacent_regions(self):
        text = "/* ...\r\n*/`x\n</span>\n"
        doc = Inspect(render(text, "javascript"))
        self.assertEqual(doc.tags, ["pre", "code", "span", "span"])
        self.assertEqual(doc.text, text.replace("\r\n", "\n"))
