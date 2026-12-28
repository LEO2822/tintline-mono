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
