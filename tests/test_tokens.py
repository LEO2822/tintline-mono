from pathlib import Path
from string import ascii_letters

from tests.shaping import ShapingTest
from tintline.color import Role
from tintline.vocabulary import DICTIONARIES
from tintline.words import LEXICON, LOCAL_WORDS, PYTHON, SQL, SQL_ONLY

K, S, C, N, F, T, V = Role
P = None


class TokenTest(ShapingTest):
    def test_python_statements(self):
        self.expect(
            (K, "if"),
            (P, " x "),
            (K, "is"),
            (P, " "),
            (V, "None"),
            (P, ":  "),
            (C, "# skip"),
        )
        self.expect((K, "else"), (P, ": "), (C, "# fallback"))
        self.expect((K, "while"), (P, " "), (V, "True"), (P, ": "), (K, "pass"))
        self.expect((P, "   "), (K, "continue"))
        self.expect((P, "   "), (K, "pass"), (P, "  "), (C, "# skip"))
        self.expect((P, "We should take a break"))
        self.expect((P, "pass the salt"))
        self.expect((P, "{ type: password, return:"), (S, '"skip"'), (P, " }"))

    def test_hyphenated_names_and_css_colors(self):
        self.expect((P, "color: #1e1e2e; background: #9f0;"))
        self.expect((P, "inline-block; ease-in-out; data-type="), (S, "'x'"))
        self.expect((K, "return"), (P, "-"), (N, "42"))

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

    def test_ranges_and_spread_do_not_hide_keywords(self):
        js = {"ss02": True, "ss09": True}
        self.expect((P, "[..."), (K, "new"), (P, " "), (T, "Set"), (P, "(a)]"), **js)
        self.expect((P, "..."), (K, "await"), (P, " "), (F, "load"), (P, "()"), **js)
        self.expect((P, "obj.new obj.await obj.Set obj?.return"), **js)
        self.expect((P, "...struct"), **js)
        self.expect((N, "0"), (P, ".."), (K, "match"), ss02=True, ss05=True)
        self.expect((N, "1"), (P, ".."), (N, "10"), (P, " ..."), (N, "42"))
        self.expect((P, "-> "), (V, "None"), (P, ": ..."), ss01=True)
        self.expect((P, "-> "), (T, "bool"), (P, ": ..."), ss01=True)

    def test_masked_initials_cannot_split_a_name(self):
        for settings in (
            {"ss01": True},
            *({"ss02": True, tag: True} for tag in DICTIONARIES),
        ):
            for prefix in ascii_letters:
                for suffix in ("pass", "break", "continue"):
                    name = prefix + suffix
                    self.expect((P, name), **settings)
                    self.expect((P, "obj."), (F, name), (P, "()"), **settings)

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

    def test_sql_mode_preserves_case_and_token_boundaries(self):
        for word in (SQL + SQL_ONLY).split():
            for form in (word.lower(), word.title()):
                with self.subTest(token=form):
                    self.expect((K, form), ss03=True)
                    self.expect(
                        (P, f"_{form} col.{form} {form}_id pre{form}"), ss03=True
                    )
        self.expect(
            (K, "Select"),
            (P, " "),
            (S, "'where'"),
            (P, ", "),
            (V, "fALSe"),
            (P, " "),
            (C, "-- from"),
            ss03=True,
        )
        self.expect((P, "Select a name from the list"))
        self.expect((P, "SeLECT sELECT SELECt SELEct"))
        self.expect(
            (P, "Okra, class, xyzID"), (P, " "), (K, "FROM"), (P, " jobs"), ss03=True
        )

    def test_sql_commands_and_qualified_names(self):
        self.expect(
            (K, "Create Materialized View"),
            (P, " public.copy "),
            (K, "as select"),
            (P, " t.id, "),
            (N, ".5"),
            (P, " "),
            (K, "from"),
            (P, " t "),
            (K, "for update"),
            ss03=True,
        )
        self.expect((K, "COPY"), (P, " t "), (K, "FROM"), (P, " stdin;"), ss03=True)
        self.expect((K, "create schema"), (P, " public"), ss03=True)

    def test_uppercase_constants_in_language_profiles(self):
        for profile in ({"ss01": True}, {"ss02": True}, {"ss02": True, "ss05": True}):
            self.expect(
                (K, "return"), (P, " LIMIT + "), (F, "SELECT"), (P, "(KEY)"), **profile
            )
            for token in SQL.split():
                with self.subTest(profile=profile, token=token):
                    self.expect((P, f"({token})"), **profile)
            value = P if "ss01" in profile else V
            self.expect((S, '"LIMIT"'), (P, " == "), (value, "TRUE"), **profile)

    def test_python_vocabulary(self):
        allowed = set(PYTHON.split())
        words = {word: tag for tag, group in LEXICON.items() for word in group.split()}
        for additions in LOCAL_WORDS.values():
            words.update(additions)
        self.assertFalse(allowed - words.keys())
        for word, tag in words.items():
            with self.subTest(word=word):
                role = {"Value": V, "PossibleType": T}.get(tag, K)
                self.expect(
                    (P, "("),
                    (role if word in allowed else P, word),
                    (P, ")"),
                    ss01=True,
                )
                self.expect(
                    (P, f"(_{word} {word}_next .{word} x{word} {word}8)"), ss01=True
                )
        self.expect((K, "yield"), (P, " start, end, kind"), ss01=True)
        self.expect((K, "assert not"), (P, " active"), ss01=True)
        self.expect(
            (F, "function"), (P, "(self, string, "), (V, "True"), (P, ")"), ss01=True
        )
        self.expect(
            (P, "int32 = "), (T, "int"), (P, "("), (N, "42"), (P, ")"), ss01=True
        )

    def test_selected_dictionaries(self):
        words = {word: tag for tag, group in LEXICON.items() for word in group.split()}
        for additions in LOCAL_WORDS.values():
            words.update(additions)
        for feature, (language, vocabulary) in DICTIONARIES.items():
            options = {"ss02": True, feature: True}
            allowed = set(vocabulary.split())
            self.assertFalse(allowed - words.keys())
            for token, kind in words.items():
                with self.subTest(language=language, token=token):
                    role = {"Value": V, "PossibleType": T}.get(kind, K)
                    self.expect(
                        (P, "("),
                        (role if token in allowed else P, token),
                        (P, ")"),
                        **options,
                    )
                    self.expect(
                        (P, f"(_{token} {token}_x obj.{token} a{token}z)"), **options
                    )
            self.expect((P, "pass"), **options)

    def test_parameterless_lambda(self):
        self.expect((P, "f = "), (K, "lambda"), (P, ": x"), ss01=True)
        self.expect((K, "lambda"), (P, ":"), (N, "2"), ss01=True)
        self.expect((P, "mylambda: x"), ss01=True)
        self.expect((P, "{ lambda: x }"), ss02=True, ss09=True)

    def test_go_declarations_and_radix_separators(self):
        self.expect((K, "const"), (P, " z = "), (K, "iota"), ss02=True, ss13=True)
        self.expect((P, "[T "), (T, "comparable"), (P, "]"), ss02=True, ss13=True)
        for literal in ("0X_f0_0D", "0b_0101", "0O_644"):
            self.expect((P, "x := "), (N, literal), ss02=True, ss13=True)
        self.expect((P, "iota comparable"), ss02=True, ss09=True)

    def test_language_changes_word_meaning(self):
        self.expect((K, "range"), (P, " nums"), ss02=True, ss13=True)
        self.expect((F, "range"), (P, "("), (N, "8"), (P, ")"), ss01=True)
        self.expect((T, "int"), (P, " val = str;"), ss02=True, ss11=True)
        self.expect((K, "const"), (P, " move = str;"), ss02=True, ss10=True)
        self.expect((K, "const"), (P, " string = str;"), ss02=True, ss09=True)
        self.expect(
            (K, "const"),
            (P, " s: "),
            (T, "string"),
            (P, " = str;"),
            ss02=True,
            ss10=True,
        )
        self.expect(
            (K, "let"), (P, " var = "), (N, "2"), (P, ";"), ss02=True, ss05=True
        )

    def test_contextual_words_and_local_types(self):
        self.expect((P, "match = "), (N, "1"), (P, "; case="), (N, "2"), ss01=True)
        self.expect((K, "match"), (P, " name:"), ss01=True)
        self.expect((K, "case"), (P, " _:"), ss01=True)
        self.expect((T, "bytes"), (P, "(x), "), (T, "set"), (P, "(y)"), ss01=True)
        self.expect((P, "set, bytes, complex, requires, concept"))
        self.expect((P, "x."), (F, "set"), (P, "(name)"), ss01=True)
        self.expect((P, "x "), (K, "is"), (P, " T"), ss02=True, ss10=True)
        self.expect((K, "requires"), (P, " C<T>"), ss02=True, ss12=True)
        self.expect((P, "obj.requires + bytes + set"), ss02=True, ss12=True)
        self.expect((K, "ReName To"), (P, " test"), ss03=True)

    def test_c_integer_types_need_a_complete_identifier(self):
        for profile in ("ss11", "ss12"):
            for prefix in ("int", "uint"):
                for width in (8, 16, 32, 64):
                    token = f"{prefix}{width}_t"
                    self.expect(
                        (T, token),
                        (P, " x = "),
                        (N, "0"),
                        (P, ";"),
                        ss02=True,
                        **{profile: True},
                    )
                    self.expect(
                        (P, f"my_{token} obj.{token} {token}_ptr;"),
                        ss02=True,
                        **{profile: True},
                    )
            self.expect(
                (T, "uintptr_t intptr_t ptrdiff_t"),
                (P, " x;"),
                ss02=True,
                **{profile: True},
            )
        self.expect((P, "uint32_t = "), (N, "0"), ss01=True)

    def test_sql_vocabulary(self):
        self.expect(
            (K, "Alter Table"),
            (P, " jobs "),
            (K, "Add Column"),
            (P, " n "),
            (K, "INT"),
            ss03=True,
        )
        self.expect(
            (K, "create type"),
            (P, " job "),
            (K, "as enum"),
            (P, " ("),
            (S, "'start'"),
            (P, ");"),
            ss03=True,
        )
        self.expect(
            (K, "comment on column"),
            (P, " jobs.n "),
            (K, "is"),
            (P, " "),
            (S, "'count'"),
            ss03=True,
        )
        self.expect(
            (K, "Select"),
            (P, " id, class, let, self, return, "),
            (F, "count"),
            (P, "(*) "),
            (K, "from"),
            (P, " users "),
            (K, "limit"),
            (P, " "),
            (N, "10"),
            ss03=True,
        )

    def test_c_static_assert_and_thread_local(self):
        for feature in ("ss11", "ss12"):
            options = {"ss02": True, feature: True}
            self.expect(
                (K, "static_assert"),
                (P, "(ok); "),
                (K, "thread_local"),
                (P, " "),
                (T, "int"),
                (P, " n;"),
                **options,
            )
            self.expect((P, "obj.static_assert thread_local_var"), **options)
        self.expect((P, "static_assert thread_local"), ss01=True)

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

    def test_decimal_points_follow_the_language(self):
        for mode in ("ss01", "ss03", "ss09", "ss10", "ss11", "ss12", "ss13"):
            with self.subTest(mode=mode):
                settings = {mode: True, "ss02": mode not in ("ss01", "ss03")}
                self.expect(
                    (N, "1.e-3 2.E+9 3.e0 4."),
                    (P, ", "),
                    (N, ".625"),
                    (P, " x1.e4 v2.3"),
                    **settings,
                )
        self.expect(
            (N, "1"),
            (P, ".."),
            (N, "4"),
            (P, " "),
            (N, "3."),
            (P, " "),
            (N, "1"),
            (P, ".e2 "),
            (N, "2"),
            (P, "."),
            (F, "abs"),
            (P, "()"),
            ss02=True,
            ss05=True,
        )
        for mode in ("ss11", "ss12", "ss13"):
            self.expect((N, "0x1.e3p-1"), ss02=True, **{mode: True})
        self.expect((N, "3"), (P, ". End"))

    def test_c_suffixes_finish_at_a_token_boundary(self):
        for feature in ("ss11", "ss12"):
            options = {"ss02": True, feature: True}
            for number in (
                "1u",
                "42U",
                "9l",
                "6LL",
                "1UL",
                "1lu",
                "2ULL",
                "3llu",
                "0xBEEFu",
                "0b101UL",
                "0.f",
                "2.",
                "3.0F",
                "0.1e+2f",
                ".25L",
                "4.L",
                "1'000'000",
                "0xF'F'0ULL",
                "0b10'01u",
                "0x1.8p-3f",
                "0xA.BCp12L",
                "0x.fp+1",
                "0x.8P7",
            ):
                with self.subTest(feature=feature, literal=number):
                    self.expect((P, "x = "), (N, number), (P, ";"), **options)
            self.expect((P, "a1ULL b0LU c2f"), **options)
            self.expect((N, "1"), (P, ".field"), **options)
            self.expect((N, "1"), (P, "unit"), **options)
            self.expect((P, "u8"), (S, "'a'"), (P, " + U"), (S, "'Z'"), **options)
            self.expect((S, '"32ULL"'), (P, " "), (C, "// 42u"), **options)
        self.expect((N, "1"), (P, "ul"), ss02=True, ss09=True)
        self.expect((N, "1"), (P, ".."), (N, "5"), ss02=True, ss05=True)

    def test_width_radix_and_imaginary_suffixes(self):
        for tag, values in {
            "ss01": "2j 7J .5j 4.1e-3J",
            "ss05": "1u8 2i16 3u32 0xFF_i64 0o71u128 32usize 1_isize 2.0f32 1e-5f64",
            "ss09": "0xFFn 0o770n 0b100n 10_000n",
            "ss10": "0b01n 0o1n 0xFF_FFn",
            "ss13": "3i 1.5i .25i 1e-4i 0x1.fp+1i 0xDEADi",
        }.items():
            options = {"ss02": tag != "ss01", tag: True}
            for literal in values.split():
                with self.subTest(tag=tag, number=literal):
                    self.expect((P, "x = "), (N, literal), (P, ";"), **options)
            self.expect((P, "item1u32 a1i v3n foo2j"), **options)
            self.expect((N, "1"), (P, "note"), **options)
            self.expect((S, '"0xFFn 1_000i 1u32"'), **options)
        self.expect((N, "1"), (P, "index"), ss02=True, ss13=True)
        self.expect((N, "1"), (P, "job"), ss01=True)
        self.expect((N, "2"), (P, "usize2"), ss02=True, ss05=True)
        self.expect((N, "0xff"), (P, "."), (F, "abs"), (P, "()"), ss02=True, ss05=True)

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

    def test_word_colors_stop_at_each_boundary(self):
        for name in ("foo", "id1", "π", "café", "$arg", "π0"):
            self.expect(
                (P, f"{name} = "),
                (K, "return"),
                (P, " ("),
                (T, "uint32_t"),
                (P, ") "),
                (V, "NULL"),
                (P, f" + {name}"),
                ss02=True,
                ss11=True,
            )
        self.expect((K, "sElEcT"), (P, " id "), (K, "FrOm"), (P, " jobs"), ss03=True)
        self.expect((P, "a = myreturn + xfalse + myuint32_t"))

    def test_properties_and_overlapping_words(self):
        self.expect(
            (P, "{ return: "), (N, "4"), (P, ", type: "), (S, '"new"'), (P, " }")
        )
        self.expect((K, "const"), (P, " x = o."), (F, "catch"), (P, "(e);"))
        self.expect(
            (K, "if"), (P, " (x "), (K, "instanceof"), (P, " Y) "), (K, "return")
        )

    def test_unmatched_endings_restore_before_numbers_and_calls(self):
        for profile in ({}, {"ss01": True}, {"ss02": True}, {"ss03": True}):
            with self.subTest(profile=profile):
                self.expect(
                    (P, "id1 a.b v1_2 "),
                    (F, "get2"),
                    (P, "("),
                    (N, "12.5"),
                    (P, ", "),
                    (N, "0xF0"),
                    (P, ")"),
                    **profile,
                )
                self.expect((P, "returnValue xreturn user.return valid-key"), **profile)

    def test_prose(self):
        for sentence in [
            "In today's rapidly evolving digital landscape, observability has become more important than ever.",
            "At the end of the day, a myriad of tools can help us.",
            "We are in a new class of our own and this is the right way out.",
            "The bus will stop here if you ask for it.",
        ]:
            self.expect((P, sentence))

    def test_ambiguous_statements_keep_code_evidence(self):
        self.expect((K, "return"), (P, " users"))
        self.expect((K, "package"), (P, " main"))
        self.expect((K, "from"), (P, " x.y "), (K, "import"), (P, " name"))
        self.expect((K, "export default function"), (P, " "), (F, "main"), (P, "() {}"))
        self.expect((P, "Please return the package by Friday."))
        self.expect((P, "Both import and export are affected."))

    def test_prose_false_positive_budget(self):
        path = Path(__file__).resolve().parents[1] / "checks" / "prose.txt"
        matches = [
            line
            for line in path.read_text().splitlines()
            if any(role in (K, T, V) for role in self.shape.colors(line))
        ]
        self.assertLessEqual(len(matches), 2, matches)

    def test_prose_numbers_do_not_promote_words(self):
        self.expect((P, "There are "), (N, "3"), (P, " ways to do this in order."))

    def test_python_division_and_type_hints(self):
        self.expect(
            (P, "total // "), (N, "2"), (P, " + "), (N, "3"), (P, "//"), (N, "2")
        )
        self.expect((P, "name: "), (T, "String"), (P, ", timeout:"), (T, "number"))
        self.expect(
            (K, "for"), (P, " x "), (K, "in"), (P, " "), (S, '"hello"'), (P, ":")
        )
        self.expect((K, "if"), (P, " condition != "), (N, "4"), (P, ":"))
        self.expect(
            (P, "cut = "),
            (N, "38"),
            (P, " "),
            (K, "if"),
            (P, " heavy "),
            (K, "else"),
            (P, " "),
            (N, "30"),
        )

    def test_calls_and_identifiers(self):
        self.expect((F, "range"), (P, "("), (N, "8"), (P, ")"))
        self.expect((K, "function"), (P, " "), (F, "add"), (P, "(left, right) {"))
        self.expect((T, "Vec"), (P, "::"), (K, "new"), (P, "()"))
