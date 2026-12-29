"""Compile language selections down to exceptions in the shared dictionary."""

from collections import defaultdict
from functools import cache

SCRIPT = """
as async await break case catch class const continue debugger default delete do else enum
export extends finally for from function if implements import in instanceof interface let
new of package private protected public return static super switch this throw try typeof
var void while with yield true false null undefined NaN Infinity String Number Array
Boolean Object Date Promise RegExp Set Map Buffer BigInt Symbol
"""
TYPESCRIPT = (
    SCRIPT
    + """
abstract any bigint boolean declare infer keyof namespace never number object readonly
string symbol type unknown satisfies Record ReadonlyArray override is asserts
"""
)
C_INTEGERS = """
int8_t int16_t int32_t int64_t uint8_t uint16_t uint32_t uint64_t intptr_t uintptr_t ptrdiff_t
"""
C = (
    C_INTEGERS
    + """
auto bool break case char const continue default do double else enum extern float for
goto if inline int long register return short signed sizeof static struct switch typedef
union unsigned void volatile while true false NULL TRUE FALSE size_t static_assert thread_local
"""
)
CPP = (
    C
    + """
alignas alignof and asm catch class consteval constexpr const_cast static_cast
co_await co_return co_yield delete dynamic_cast explicit export final friend mutable
namespace new noexcept not nullptr operator or override private protected public
reinterpret_cast template this throw try typename using virtual wchar_t char16_t char32_t
decltype concept requires constinit typeid char8_t
"""
)
GO = """
break case chan const continue default defer else fallthrough for func go goto if import
interface map package range return select struct switch type var bool byte error float32
float64 int int8 int16 int32 int64 rune string uint uint8 uint16 uint32 uint64 uintptr
true false nil any comparable iota complex64 complex128
"""
RUST = """
as async await break const continue crate dyn else enum extern false fn for if impl in let
loop match mod move mut pub ref return self Self static struct super trait true type unsafe
use where while macro_rules try bool char str f32 f64 isize usize i8 i16 i32 i64 i128 u8 u16
u32 u64 u128 None Box Option Some Ok Err Vec String HashMap HashSet Result TRUE FALSE
"""

DICTIONARIES = {
    "ss05": ("Rust", RUST),
    "ss10": ("TypeScript", TYPESCRIPT),
    "ss09": ("JavaScript", SCRIPT),
    "ss12": ("C++", CPP),
    "ss11": ("C", C + " restrict _Bool"),
    "ss13": ("Go", GO),
}


def exceptions(words, allowed):
    """Choose a short set of longest-prefix rules over the finite dictionary."""
    children = defaultdict(set)
    for word in words:
        for offset, letter in enumerate(word):
            children[word[:offset]].add(letter)

    @cache
    def choose(prefix, inherited):
        # Every complete word fixes the choice at that prefix. Else we can
        # keep the parent choice or flip it and store fewer exceptions below.
        candidates = []
        for accept in (False, True):
            if prefix in words and accept != (prefix in allowed):
                continue
            rules = [] if accept == inherited else [(prefix, accept)]
            for letter in sorted(children[prefix]):
                rules.extend(choose(prefix + letter, accept))
            candidates.append(rules)
        return min(candidates, key=cost)

    def cost(rules):
        # One-letter exclusions share one class. Longer rules pay for each
        # glyph and an extra substitution record when they hide a word.
        return sum(
            1 if len(word) == 1 else 10 + 2 * len(word) + (0 if accept else 4)
            for word, accept in rules
        )

    result = []
    for letter in sorted(children[""]):
        result.extend(choose(letter, True))
    return sorted(result, key=lambda item: (-len(item[0]), item[0]))
