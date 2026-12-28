"""Check the compiled font against an independent delimiter scanner."""

from itertools import product
from random import Random
from string import ascii_letters, digits, punctuation

from tests.shaping import ShapingTest
from tintline.color import Role


def delimiters(text):
    i = 0
    roles = [None] * len(text)
    while i < len(text):
        if text.startswith("//", i):
            roles[i:] = [Role.COMMENT] * (len(text) - i)
            break
        if text.startswith("/*", i):
            close = text.find("*/", i + 2)
            end = len(text) if close < 0 else close + 2
            role = Role.COMMENT
        elif text[i] in "\"'`":
            end = i + 1
            while end < len(text):
                if text[end] == "\\":
                    end += 2
                elif text[end] == text[i]:
                    end += 1
                    break
                else:
                    end += 1
            end = min(len(text), end)
            role = Role.STRING
        else:
            i += 1
            continue
        roles[i:end] = [role] * (end - i)
        i = end
    return roles


class RobustnessTest(ShapingTest):
    def test_overlapping_delimiters(self):
        alphabet = "/*\\'`\"#-!"
        for chars in product(alphabet, repeat=4):
            line = "".join(chars)
            self.assertEqual(self.shape.colors(line, ss02=True), delimiters(line), line)
        random = Random(4353)
        for _ in range(3500):
            line = "".join(random.choices(alphabet, k=random.randrange(12, 300)))
            self.assertEqual(self.shape.colors(line, ss02=True), delimiters(line), line)

    def test_code_keeps_its_original_character_shapes_and_positions(self):
        alphabet = ascii_letters + digits + punctuation + " "
        random = Random(920)
        for tag in [None, "ss01", "ss02", "ss03", "ss04"]:
            for _ in range(100):
                line = "".join(random.choices(alphabet, k=200))
                plain = self.shape.run(line, calt=False)
                color = self.shape.run(line, **({tag: True} if tag else {}))

                def outlines(shaped):
                    return [
                        (c.cluster, self.shape.outlines.get(c.codepoint, c.codepoint))
                        for c in shaped.glyph_infos
                    ]

                self.assertEqual(outlines(color), outlines(plain), line)
                self.assertTrue(
                    all(
                        p.x_advance == 600 and p.x_offset == p.y_offset == 0
                        for p in color.glyph_positions
                    )
                )

    def test_long_and_incomplete_input(self):
        for first, last, role in [
            ('"', '"', Role.STRING),
            ("/*", "*/", Role.COMMENT),
            ("//", "", Role.COMMENT),
        ]:
            line = first + "a" * 32000 + last
            self.assertEqual(self.shape.colors(line), [role] * len(line))
        self.assertEqual(
            self.shape.colors("name" * 4096 + "()"), [Role.CALL] * 16384 + [None, None]
        )
