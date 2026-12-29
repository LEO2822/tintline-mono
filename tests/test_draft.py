"""Check the offline editor's typing protocol against the worker bundle."""

import itertools
import json
import subprocess
import unittest

from tintline.base import ROOT
from tintline.precision import bundle_script, draft_words


class DraftTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = bundle_script("precision-worker")

    def send(self, *messages, slow=False):
        script = (
            """
globalThis.self = {postMessage:result=>console.log(JSON.stringify(result))};
"""
            + self.worker
        )
        if slow:
            script += "\nlet ms=0;performance.now=()=>ms+=100;\n"
        script += f"\nconst messages={json.dumps(messages)};\n"
        script += """
for (const [source,language,mode] of messages) {
  self.onmessage({data:{source,language,mode}})
}
"""
        output = subprocess.check_output(
            ["bun", "-"], input=script, cwd=ROOT, text=True
        )
        return [json.loads(line) for line in output.splitlines()]

    def test_draft_ranges_after_generated_edits(self):
        count = subprocess.check_output(
            ["bun", "checks/draft_edits.js"],
            input=json.dumps(draft_words()),
            text=True,
            cwd=ROOT,
        )
        self.assertGreaterEqual(int(count), 100_000)

    def test_partial_edit_never_grants_export(self):
        text = '/*\nreturn "blue";\n*/\nfunction f(){\nreturn "blue";\n}\nconst a=`hi\nreturn "blue";'
        hot, checked, save, ready, view, invalid_view = self.send(
            (text, "javascript", "draft"),
            (text, "javascript", "check"),
            (text, "javascript"),
            (text + "`;", "javascript"),
            (text + "`;", "javascript", "view"),
            (text, "javascript", "view"),
        )
        self.assertEqual(hot, checked)
        self.assertTrue(hot["draft"])
        self.assertNotIn("html", hot)
        self.assertEqual(save, {"reason": "syntax"})
        self.assertIn("html", ready)
        self.assertNotIn("tokens", ready)
        self.assertEqual(ready["html"], view["html"])
        self.assertTrue(view["tokens"])
        self.assertEqual(invalid_view, save)
        self.assertEqual(
            [(text[a:b], role) for a, b, role in hot["tokens"]],
            [
                ('/*\nreturn "blue";\n*/', "comment"),
                ("function", "keyword"),
                ("f", "call"),
                ("return", "keyword"),
                ('"blue"', "string"),
                ("const", "keyword"),
                ('`hi\nreturn "blue";', "string"),
            ],
        )

    def test_precise_prefix_and_fresh_multiline_boundaries(self):
        before = "const view = <A<T> n={42} />;\n/*\nlabel\n*/ let x = 1;"
        after = before.replace("*/", "more")
        replaced = after.replace("/*", "`")
        first, second, third, different = self.send(
            (before, "tsx", "check"),
            (after, "tsx", "draft"),
            (replaced, "tsx", "draft"),
            (replaced, "python", "draft"),
        )
        stop = before.index("\n")
        self.assertEqual(
            [t for t in first["tokens"] if t[0] < stop], second["tokens"][:-1]
        )
        self.assertEqual(second["tokens"][-1], [stop + 1, len(after), "comment"])
        self.assertEqual(third["tokens"][-1], [stop + 1, len(replaced), "string"])
        self.assertNotIn([0, 5, "keyword"], different["tokens"])

    def test_each_language_and_limits(self):
        cases = [
            ("rust", 'let label = r##"one\nfn main(){}'),
            ("python", 'def x():\n    return """first\nreturn 42'),
            ("typescript", "const v = `abc${1+1} def\nreturn true"),
            ("javascript", "const n = 3; /* open\nreturn n;"),
            ("jsx", "return <pre>{/* open\nreturn true;"),
            ("tsx", "const view = <X<T>>{/* open\nreturn true;"),
        ]
        results = self.send(*[(s, lang, "draft") for lang, s in cases])
        for (lang, text), result in zip(cases, results, strict=True):
            tokens = result["tokens"]
            self.assertEqual(tokens[0][2], "keyword", lang)
            self.assertEqual(tokens[-1][1], len(text), lang)
            self.assertEqual(tokens[-1][2], "comment" if "/*" in text else "string")
            self.assertTrue(all(t[0] < t[1] for t in tokens))
            self.assertTrue(all(a[1] <= b[0] for a, b in itertools.pairwise(tokens)))
        many, large, bad, unicode = self.send(
            ("1 " * 1001, "python", "draft"),
            ("let " * 4097, "javascript", "draft"),
            ("\0", "javascript", "draft"),
            ('"🌳"; const x = `tree${2}`;', "javascript", "draft"),
        )
        self.assertIsNone(many["tokens"])
        self.assertEqual(large, {"reason": "size"})
        self.assertIsNone(bad["tokens"])
        self.assertEqual(unicode["tokens"][1], [6, 11, "keyword"])
        self.assertIn([23, 24, "number"], unicode["tokens"])

    def test_typing_near_the_top_keeps_unchanged_tsx_colors(self):
        source = "const count = 1;\n" + "".join(
            f'const t{i} = <Row<T> label="item" id={{{i}}} />;\n' for i in range(120)
        )
        changed = source.replace("= 1;", "= 123;", 1)
        open_comment = changed.replace("123;", "123; /*", 1)
        parsed, typed, exact, opened = self.send(
            (source, "tsx", "check"),
            (changed, "tsx", "draft"),
            (changed, "tsx", "check"),
            (open_comment, "tsx", "draft"),
        )
        self.assertGreater(len(parsed["tokens"]), 400)
        self.assertNotIn("draft", exact)
        self.assertEqual(typed["tokens"], exact["tokens"])
        self.assertEqual(
            opened["tokens"][-1],
            [open_comment.index("/*"), len(open_comment), "comment"],
        )
        self.assertEqual(len(opened["tokens"]), 3)

    def test_a_slow_or_dense_parse_cannot_erase_a_useful_draft(self):
        for source in (
            "".join(f"let v{i}: Foo<Bar> = z;\n" for i in range(340)),
            "const v = " + "[" * 200 + "1" + "]" * 200,
        ):
            fast, settled = self.send(
                (source, "typescript", "draft"),
                (source, "typescript", "check"),
            )
            self.assertTrue(fast["tokens"])
            self.assertEqual(fast, settled)
            self.assertNotIn("html", settled)
        source = "const count = 3;\n"
        fast, timed_out = self.send(
            (source, "javascript", "draft"), (source, "javascript", "check"), slow=True
        )
        self.assertTrue(fast["tokens"])
        self.assertEqual(fast, timed_out)

    def test_edits_near_delimiters_keep_offsets_ordered(self):
        cases = [
            ("javascript", "const s = `abc${f(1)}\nend`;\nconst a = /abc/;\n"),
            ("python", 'a = f"""first\n{x + 2} end"""\nprint(a)\n'),
            ("rust", 'fn f(){\n/* start\n/* b */ end */\nlet s = r#"a"#;\n}\n'),
            ("tsx", 'const a = <A<T> x="abc">\n<b>{2}</b>\n</A>;\n'),
        ]
        for language, original in cases:
            edits = [
                original[:i] + change + original[i + 1 :]
                for i in range(len(original))
                for change in ["", "name", "\n", "\\", "/*", '"']
            ]
            parsed, *results = self.send(
                (original, language, "check"),
                *((text, language, "draft") for text in edits),
            )
            self.assertNotIn("draft", parsed)
            for text, result in zip(edits, results, strict=True):
                last = 0
                for start, end, _role in result["tokens"]:
                    self.assertTrue(
                        last <= start < end <= len(text), (language, text, result)
                    )
                    last = end

    def test_addresses_in_jsx_text_do_not_start_comments(self):
        for language in ("jsx", "tsx"):
            script = "const e=<p>a</p>; /* https://x.dev*/ const u = `https://${x+2}/`;"
            (result,) = self.send((script, language, "draft"))
            tokens = [(script[a:b], role) for a, b, role in result["tokens"]]
            self.assertIn(("/* https://x.dev*/", "comment"), tokens)
            self.assertIn(("2", "number"), tokens)
            text = (
                "const view = <p>See https://x.dev/return?ok=true and HTTP://b.test/4</p>; "
                'const n = 2; // real\nconst more = <Link href="https://site.test">https://'
            )
            fast, slow = self.send((text, language, "draft"), (text, language, "check"))
            self.assertEqual(fast, slow)
            self.assertEqual(
                [(text[a:b], k) for a, b, k in fast["tokens"]],
                [
                    ("const", "keyword"),
                    ("const", "keyword"),
                    ("2", "number"),
                    ("// real", "comment"),
                    ("const", "keyword"),
                    ('"https://site.test"', "string"),
                ],
            )
            text = "const node = <X config={{ http:// note\n 1 }} />;"
            (draft,) = self.send((text, language, "draft"))
            self.assertIn(
                ("// note", "comment"), [(text[a:b], k) for a, b, k in draft["tokens"]]
            )
