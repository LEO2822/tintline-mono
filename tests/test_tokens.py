from tests.shaping import ShapingTest
from tintline.color import Role
from tintline.words import LEXICON

K, S, C, N, F, T, V = Role
P = None


class TokenTest(ShapingTest):
    def test_javascript(self):
        self.expect(
            (K, "return"), (P, " "), (S, '"return"'), (P, "; "), (C, "// return 42")
        )
        self.expect(
            (K, "const"),
            (P, " id42 = user."),
            (F, "getName"),
            (P, "("),
            (V, "true"),
            (P, ");"),
        )

    def test_rust(self):
        self.expect(
            (K, "let mut"), (P, " total: "), (T, "u32"), (P, " = "), (N, "0"), (P, ";")
        )
        self.expect(
            (K, "for"),
            (P, " n "),
            (K, "in"),
            (P, " "),
            (N, "1"),
            (P, ".."),
            (N, "10"),
            (P, " { total += n; }"),
        )
        self.expect((F, "println"), (P, "!("), (S, '"{}"'), (P, ", total);"))

    def test_python(self):
        self.expect(
            (K, "def"),
            (P, " "),
            (F, "get_user"),
            (P, "(id: "),
            (T, "int"),
            (P, ") -> "),
            (T, "dict"),
            (P, ":"),
        )
        self.expect(
            (K, "if"),
            (P, " id "),
            (K, "in"),
            (P, " cache: "),
            (K, "return"),
            (P, " cache[id]"),
        )
        self.expect((K, "for"), (P, " item "), (K, "in"), (P, " items:"))

    def test_sql(self):
        self.expect(
            (K, "SELECT"),
            (P, " name, "),
            (F, "COUNT"),
            (P, "(*) "),
            (K, "AS"),
            (P, " orders"),
        )
        self.expect(
            (K, "WHERE"),
            (P, " created_at > "),
            (S, "'2026-01-01'"),
            (P, " "),
            (C, "-- today"),
        )

    def test_numeric_forms(self):
        for n in [
            "0",
            "0.5",
            ".75",
            "2E+6",
            "2e-10",
            "0xfF_A0",
            "0o644",
            "0b1001",
            "42n",
            "9_999.95",
        ]:
            self.expect((P, "x = "), (N, n), (P, ";"))
        self.expect((P, "v1 v1.2.3 api2 abc12 f32x x_42 $x2"))

    def test_all_words_and_identifier_boundaries(self):
        for tag, group in LEXICON.items():
            for token in group.split():
                with self.subTest(token=token):
                    role = {"Value": V, "PossibleType": T}.get(tag, K)
                    self.expect((P, "("), (role, token), (P, ")"))
                    self.expect(
                        (
                            P,
                            f"(_{token} {token}X {token}_id obj.{token} $x{token} {token}é)",
                        )
                    )

    def test_properties_and_overlapping_words(self):
        self.expect(
            (P, "{ return: "), (N, "4"), (P, ", type: "), (S, '"new"'), (P, " }")
        )
        self.expect((K, "const"), (P, " x = o."), (F, "catch"), (P, "(e);"))
        self.expect(
            (K, "if"), (P, " (x "), (K, "instanceof"), (P, " Y) "), (K, "return")
        )

    def test_prose(self):
        for sentence in [
            "In today's rapidly evolving digital landscape, observability has become more important than ever.",
            "At the end of the day, a myriad of tools can help us.",
            "We are in a new class of our own and this is the right way out.",
            "The bus will stop here if you ask for it.",
        ]:
            self.expect((P, sentence))
