from tests.shaping import ShapingTest
from tintline.color import Role

S, C = Role.STRING, Role.COMMENT


class ContextTest(ShapingTest):
    def test_script_patterns_end_before_the_next_token(self):
        for tag in ("ss09", "ss10"):
            options = {"ss02": True, tag: True}
            for prefix in ["", "    ", "x =   ", "x=>", "x => ", "(", "x? ", "x:"]:
                for pattern in [
                    r"/^https?:\/\/[^/]+/gi",
                    r"/[/*'`]+\/[^\]]*/u",
                    r"/[a-z]+(?:\s|[0-9])/dy",
                    r"/\\+/gm",
                ]:
                    with self.subTest(tag=tag, prefix=prefix, pattern=pattern):
                        self.expect(
                            (None, prefix),
                            (S, pattern),
                            (None, "; "),
                            (Role.KEYWORD, "let"),
                            (None, " x"),
                            **options,
                        )
            self.expect(
                (Role.KEYWORD, "return"),
                (S, " /[//]/s"),
                (None, "; "),
                (C, "// end"),
                **options,
            )
            self.expect(
                (Role.KEYWORD, "return"), (S, "'x\\'y'"), (None, " + q"), **options
            )
            self.expect((C, "#!/usr/bin/env node"), **options)

    def test_script_patterns_respect_context(self):
        for tag in ("ss09", "ss10"):
            options = {"ss02": True, tag: True}
            for expr in [
                "a / b / c",
                "a   /   b   / c",
                "x    /y",
                "x=a/b/c",
                "x++/y",
                "obj.return / x",
                "prereturn/y",
                "</li>",
                "<X />",
                "(a+b)/x",
            ]:
                self.expect((None, expr), **options)
            self.expect((S, '"a=/x/"'), (None, " + q"), **options)
            self.expect((S, "'a=/'"), (None, " + q"), **options)
            self.expect((C, "/* x=/[*/"), (None, " + q"), **options)
            self.expect((None, "a = "), (C, "// x"), **options)
            self.expect((None, "a = "), (C, "/* x */"), (None, " y"), **options)

    def test_rust_character_reference_and_go_raw_string(self):
        self.expect((None, "&"), (S, "'z'"), (None, ", &'a x"), ss02=True, ss05=True)
        self.expect((S, "`foo\\`"), (None, " + x"), ss02=True, ss13=True)
        self.expect((S, '"foo\\"bar"'), (None, " + x"), ss02=True, ss13=True)

    def test_precedence_and_escapes(self):
        for quote in "\"'`":
            with self.subTest(quote=quote):
                self.expect(
                    (S, f"{quote}a // /* # -- \\{quote}z\\\\{quote}"),
                    (None, " + x "),
                    (C, f"// {quote}a{quote}"),
                )

    def test_delimiters_do_not_overlap(self):
        for body in ["/*/comment*/", "/**/", "/* *** / */", '/* " */', "/* a *//**/"]:
            self.expect((C, body), (None, " x"))
        self.expect((C, "/*/ still open"))

    def test_apostrophes_and_common_false_positives(self):
        for text in [
            "don't panic",
            "users' files",
            "https://a.b",
            "file:///etc",
            "C# is fun",
            "F# too",
            "i-- - x",
            "#fff",
            "#[derive]",
            "#![allow]",
            "<'a, 'b>",
            "&'a x",
        ]:
            self.expect((None, text))

    def test_line_comment_introducers(self):
        for opener in ["//", "# ", "#!/", "-- "]:
            self.expect((C, opener + "café 'hi' /* a */"))

    def test_prefixed_strings(self):
        for prefix in ("f", "r", "b", "u", "L", "rf", "Fr", "br", "RB"):
            self.expect((None, prefix), (S, "'{name} '"), (None, " + y"))
        self.expect((None, "staff's café, user's choice"))

    def test_full_alphabet_preserves_string_state(self):
        self.expect((S, '"L’été, déjà vu! λ • Путь → ₹ ồ"'), (None, " + x"))
        letters = "ĔĕĬĭĲĳĸĿŀŉŎŏſƷǓǔǮǯǾǿȞȟʒʻ"
        self.expect((S, f'"{letters}"'), (None, " "), (C, f"// {letters}"))

    def test_decomposed_accents_do_not_shift_when_colored(self):
        def positions(text, enabled):
            buf = self.shape.run(text, calt=enabled)
            return [(p.x_advance, p.x_offset, p.y_offset) for p in buf.glyph_positions]

        for prefix in ['"', "'", "`", "/*", "//", "x = ", "if ", "fn "]:
            line = prefix + "x\u0301z\u0323"
            reference = positions(line, False)
            self.assertLess(reference[len(prefix) + 1][1], 0)
            self.assertEqual(reference, positions(line, True), line)

    def test_contextual_alternates_can_be_disabled(self):
        text = 'x = "a"; // b'
        self.assertEqual(self.shape.colors(text, calt=False), [None] * len(text))

    def test_explicit_multiline_roles(self):
        body = 'return "\\x"; // text /* */ café'
        self.expect((S, body), calt=False, ss06=True)
        self.expect((C, body), calt=False, ss07=True)

    def test_optional_comment_conventions(self):
        self.expect((None, "q = x // n "), (C, "#comment"), ss01=True)
        self.expect((None, "x = "), (S, '"#y//z--w"'), (C, "#python"), ss01=True)
        self.expect((None, "x "), (C, "// 2"), ss02=True)
        self.expect((None, "q--"), (None, " # label"), ss02=True)
        self.expect((None, "x"), (C, "--comment"), ss03=True)
        self.expect((S, "'--#//'"), (None, " // id"), ss03=True)
        for tag in ("ss02", "ss03"):
            self.expect((C, "/* # -- */"), (None, " x"), **{tag: True})

    def test_explicit_continuation(self):
        for body in ["inside */", "*/", '   * "return" */', "/* */"]:
            self.expect((C, body), (None, " x = "), (S, '"q"'), ss04=True)
        self.expect((C, "right through the end"), ss04=True)

    def test_documentation_lines_are_explicit_and_end_at_the_slash(self):
        doc = {"ss02": True, "ss08": True}
        for spaces in ("", " ", " " * 128):
            self.expect((C, spaces + "*"), **doc)
            self.expect((None, spaces + "*"), ss02=True)
            self.expect((C, spaces + "**/"), (None, " x"), **doc)
            self.expect((None, spaces + "**ptr"), **doc)
            self.expect((C, spaces + '* return "ok"; // café'), **doc)
            self.expect((C, spaces + "*/"), (Role.KEYWORD, " return"), **doc)
            self.expect((C, spaces + "* a */"), (None, " x"), **doc)
        for code in ["x * y", "    *ptr", "v = a  * b", "id */ z"]:
            self.expect((None, code), **doc)
        self.expect((None, "  * rate"), ss02=True)
        self.expect((S, '"  * note"'), **doc)
        self.expect((None, "x "), (C, "/* note */"), (None, " y"), **doc)

    def test_automatic_documentation_needs_indent_and_a_cue(self):
        for run in [
            " * a note",
            "   * @param size",
            " * 1. First item",
            " *  Example",
            "     * <code>text</code>",
        ]:
            self.expect((C, run))
            self.expect((C, run + " */"), (None, " x"), ss02=True)
            for profile in ("ss01", "ss03"):
                self.assertNotIn(C, self.shape.colors(run, **{profile: True}), run)
        for indent in (0, 1, 2, 65):
            self.expect((C, " " * indent + "*/"), (None, " x"))
        for indent in (2, 4, 128):
            self.assertNotIn(C, self.shape.colors(" " * indent + "* scale as f64;"))
        self.expect((S, '" * a note */"'), (None, " x"))
        self.expect((None, "a * a note"))
        self.expect((None, " * rate"))
        self.expect((None, " * (price + tax)"))
        self.expect((None, " * rate + tax"))
        self.expect((None, " *ptr = item"))
        self.assertNotIn(C, self.shape.colors("*/5 * * * *"))

    def test_wildcards_and_padding_do_not_start_documentation(self):
        for word in ("FROM", "into", "FrOm", "InTO"):
            for width in (1, 2, 3, 21, 512):
                text = "       *" + " " * width + word + " users"
                for features in ({}, {"ss03": True}):
                    self.assertNotIn(C, self.shape.colors(text, **features), text)
        for text in (
            "* quantity AS total,",
            "* weight for w in ws",
            "* scale as f64;",
            "* value if enabled",
            "* code in rows",
            "*  42",
            "*      (rate + tax)",
            "*  $total",
        ):
            for indent in (1, 2, 4, 7):
                self.assertNotIn(C, self.shape.colors(" " * indent + text), text)
        self.assertNotIn(C, self.shape.colors("  * @taxrate"))
        self.assertNotIn(C, self.shape.colors(" * @taxrate", ss03=True))
        self.expect((C, "#  from here"))
        self.expect((C, "--  into the next row"))
        self.expect((S, '"*  INTO x"'))
        self.expect((C, "/*  FROM users */"), (None, " x"))

    def test_rust_lifetimes_and_character_literals(self):
        for line in ["impl<'a, 'b: 'a> X", "Box<dyn Fn() + 'a>", "break 'outer;"]:
            self.assertNotIn(S, self.shape.colors(line))
        for line in ["'outer: for n in 1..4", "impl<'de, 'ctx> X", "T: 'static"]:
            self.assertNotIn(S, self.shape.colors(line, ss02=True, ss05=True))
        for value in ["'x'", "'5'", "'_'", r"'\n'", r"'\''", "' '"]:
            self.expect(
                (S, value), (None, "; "), (C, "// 'outer"), ss02=True, ss05=True
            )

    def test_sql_quotes_and_bare_urls(self):
        self.expect((S, "'a\\'"), (None, " + "), (S, "'don''t'"), ss03=True)
        for link in ["https://a.b", "file:///tmp"]:
            self.expect((None, link), ss02=True)
        self.expect((None, "<!-- item --> <p id="), (S, '"a"'), (None, ">"))
