from tests.shaping import ShapingTest
from tintline.color import Role

S, C = Role.STRING, Role.COMMENT


class ContextTest(ShapingTest):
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
            self.expect((C, spaces + '* return "ok"; // café'), **doc)
            self.expect((C, spaces + "*/"), (Role.KEYWORD, " return"), **doc)
            self.expect((C, spaces + "* a */"), (None, " x"), **doc)
        for code in ["x * y", "    *ptr", "v = a  * b", "id */ z"]:
            self.expect((None, code), **doc)
        self.expect((None, "  * rate"), ss02=True)
        self.expect((S, '"  * note"'), **doc)
        self.expect((None, "x "), (C, "/* note */"), (None, " y"), **doc)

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
