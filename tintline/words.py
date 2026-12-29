"""Whole tokens shared across languages. Ordinary words need nearby code evidence."""

from collections import Counter
from string import ascii_letters, ascii_lowercase, ascii_uppercase

from tintline.color import Role, Rules
from tintline.vocabulary import C_INTEGERS, DICTIONARIES, exceptions

STRONG = """
async await catch const debugger enum export extends function implements import instanceof
interface let return static switch throw typeof var void declare keyof namespace readonly
struct typedef extern goto sizeof unsigned constexpr noexcept static_assert thread_local typename alignas alignof
consteval co_await co_return co_yield static_cast dynamic_cast reinterpret_cast const_cast
synchronized transient strictfp def elif lambda nonlocal del fn mut impl pub mod dyn
macro_rules defer func chan fallthrough select typealias val lateinit elsif attr_reader from package
attr_accessor esac foreach
"""
LEADING = frozenset(
    [
        "async",
        "await",
        "catch",
        "enum",
        "export",
        "extends",
        "from",
        "function",
        "implements",
        "import",
        "let",
        "namespace",
        "package",
        "return",
        "select",
        "static",
        "struct",
        "switch",
        "throw",
        "unsigned",
        "void",
        "defer",
    ]
)
CONDITIONAL = """
as and or not is in of out into by on with when if for while type class
distinct join having insert union
break case continue default delete do else finally new private protected public
super this try yield abstract infer satisfies inline volatile signed explicit virtual
friend override template using operator throws final native except exec pass raise assert
global crate match trait unsafe ref self use loop move where go protocol extension
guard fun sealed suspend companion internal end unless until require module rescue ensure
then fi done local echo exit unset record partial init
auto register mutable asm
"""
TYPES = (
    C_INTEGERS
    + """
bool boolean byte char double float int long short string str number bigint symbol dict tuple list
unknown never any object usize isize u8 u16 u32 u64 u128 i8 i16 i32 i64 i128 f32 f64
uint uint8 uint16 uint32 uint64 int8 int16 int32 int64 float32 float64 rune error
String Boolean Number Array Object Date Promise RegExp Set Map Record ReadonlyArray
Buffer BigInt Symbol Result Option Some Ok Err Vec Box HashMap HashSet Self
size_t wchar_t char16_t char32_t uintptr comparable
"""
)
VALUES = (
    "true false null undefined NaN Infinity nullptr nil None True False NULL TRUE FALSE"
)
PYTHON_TYPES = "set bytes bytearray frozenset complex"
PYTHON = (
    """
and as assert async await break case class continue def del elif else except finally
for from global if import in is lambda match nonlocal not or pass raise return try
while with yield False None True bool dict float int list object str tuple
"""
    + PYTHON_TYPES
)
SQL = """
SELECT FROM WHERE AS WITH RECURSIVE DISTINCT CASE WHEN THEN ELSE END AND OR NOT IN IS
BETWEEN LIKE ILIKE EXISTS UNION ALL EXCEPT INTERSECT JOIN LEFT RIGHT FULL INNER OUTER
CROSS ON USING ORDER BY GROUP HAVING ASC DESC LIMIT OFFSET INSERT INTO VALUES UPDATE
SET DELETE CREATE REPLACE ALTER ADD DROP TRUNCATE TABLE VIEW INDEX DATABASE PRIMARY
KEY FOREIGN REFERENCES UNIQUE DEFAULT CHECK CONSTRAINT RETURNING OVER PARTITION WINDOW
BEGIN COMMIT ROLLBACK EXPLAIN ANALYZE WITHIN FETCH FIRST ONLY DO CONFLICT CASCADE
INTEGER VARCHAR TEXT NUMERIC TIMESTAMP BOOLEAN CAST
"""
SQL_ONLY = """
INT BIGINT DATE RETURNS FUNCTION LANGUAGE INTERVAL NULLS SMALLINT DECIMAL FLOAT CHAR TIME LAST
COLUMN ENUM COMMENT TYPE
IF SERIAL UUID JSON JSONB TRIGGER GRANT DECLARE EXECUTE RENAME TO
COPY FOR MATERIALIZED SCHEMA
"""
LEXICON = {
    "Key": STRONG + SQL,
    "Maybe": CONDITIONAL,
    "PossibleType": TYPES,
    "Value": VALUES,
}


# These names are common identifiers or ordinary words in other languages.
LOCAL_WORDS = {
    "ss01": dict.fromkeys(PYTHON_TYPES.split(), "PossibleType"),
    "ss10": {"asserts": "Key"},
    "ss11": {"restrict": "Key", "_Bool": "PossibleType"},
    "ss12": {
        **dict.fromkeys(
            ["decltype", "concept", "requires", "constinit", "typeid"], "Key"
        ),
        "char8_t": "PossibleType",
    },
    "ss13": {
        **dict.fromkeys(("range", "map", "iota"), "Key"),
        **dict.fromkeys(("complex64", "complex128"), "PossibleType"),
    },
}


def boundaries(rules: Rules):
    rules.variants("EndColon", None, ":")
    rules.variants("Join", None, "-")
    rules.group("letters", rules.names(ascii_letters))
    rules.group(
        "content", ["@raw", "@vHint", "quotedbl.Dq", "quotesingle.Sq", "grave.Bt"]
    )
    body = [
        """
        sub asterisk.Plain' by asterisk;
        sub [space.Indent space.Even space.Plain]' by space;
        sub [period period.Range] period' lookup toRange;
        sub [@word @vHint] hyphen' lookup toJoin [@letters @vHint];
        sub colon' lookup toEndColon colon' lookup toEndColon;
        sub colon' lookup toEndColon space period period period;
        """
    ]
    for token in ("pass", "return", "raise", "break", "continue", "yield"):
        seq = " ".join(token)
        body.append(f"ignore sub colon' space {seq} @word;")
        body.append(f"sub colon' lookup toEndColon space {seq};")
    body.append(
        """
        ignore sub colon' space space @content;
        sub colon' lookup toEndColon space space;
        ignore sub colon' space @content;
        sub colon' lookup toEndColon space;
        ignore sub colon' @content;
        sub colon' lookup toEndColon;
        ignore sub [@word @vHint period @vJoin] [b c p]';
        ignore sub [@word @vHint] space [b c p]';
        """
    )
    for token in ("break", "continue", "pass"):
        guard = " ".join(f"{c}'" for c in token)
        paint = " ".join(f"{c}' lookup toKey" for c in token)
        if token != "pass":
            body.append(f"sub {paint} space [quotesingle quotesingle.Plain] @word;")
        body.append(f"ignore sub {guard} [@word colon hyphen];")
        body.append(f"ignore sub {guard} space space @content;")
        body.append(f"sub {paint} space space;")
        body.append(f"ignore sub {guard} space @content;")
        body.append(f"sub {paint};")
    rules.scan("Boundaries", "\n".join(body))


def keywords(rules: Rules):
    # Mark repeated dots in the forward boundary pass. A colon can still see
    # the original ellipsis in a Python stub before the dots are marked.
    rules.variants("Range", None, ".")
    words = {word: tag for tag, group in LEXICON.items() for word in group.split()}
    # SQL reuses the uncolored letters of conditional and leading words.
    maybe = rules.variants("Maybe", None, ascii_lowercase, word_ends=True)
    rules.group("confirmed", [rules.bases[name] + ".Key" for name in maybe])
    local = {word: t for d in LOCAL_WORDS.values() for word, t in d.items()}
    for tag, role, text in (
        ("Key", Role.KEYWORD, STRONG + SQL + CONDITIONAL),
        ("PossibleType", None, TYPES),
        ("Type", Role.TYPE, TYPES),
        ("Value", Role.VALUE, VALUES),
    ):
        target = "PossibleType" if tag == "Type" else tag
        text += "".join(w for w, kind in local.items() if kind == target)
        rules.variants(
            tag, role, sorted(set("".join(text.split()))), word_ends=tag != "Type"
        )
    sql = dict.fromkeys(SQL_ONLY.split(), "Key")
    sql.update(dict.fromkeys(("NULL", "TRUE", "FALSE"), "Value"))
    rules.group("initials", sorted({rules.cmap[word[0]] for word in words | local}))
    python = allow_words(rules, words, PYTHON.split(), soft=("match", "case"))
    rules.scan("PythonWords", python, "ss01")
    for tag, (label, vocabulary) in DICTIONARIES.items():
        if tag != "ss05":
            rules.option(tag, label + " keywords", "")
        rules.scan("Words" + tag, allow_words(rules, words, vocabulary.split()), tag)
    boundaries(rules)
    rules.scan("LambdaColon", "sub l a m b d a colon' lookup toEndColon;", "ss01")
    # Mark word endings once, instead of storing the same right boundary
    # check for every word. Reuse the call glyphs before call detection.
    rules.scan(
        "Ends",
        """
        ignore sub @srcCall' [@word colon @vJoin];
        sub @srcCall' lookup toCall;
    """,
    )
    paint = word_painter(rules, words, sql, *LOCAL_WORDS.values())
    rules.scan("SqlWords", word_rules(rules, sql, paint, fold=True), "ss03")
    # SQL mode can share the uppercase matcher with the default mode. Put
    # lowercase letters in a separate alphabet while preserving word ends.
    rules.group("sqlEnds", [rules.bases[name] + ".Hint" for name in maybe])
    rules.stage("sub @endMaybe by @sqlEnds; sub @srcMaybe by @vMaybe;", "ss03")
    shared = dict.fromkeys(SQL.split(), "Key")
    regular = {k: v for k, v in words.items() if k not in shared}
    rules.scan("Words", word_rules(rules, regular, paint, shared=shared))
    rules.stage("sub @vMaybe by @srcMaybe;", "ss03")
    # Undo the filters before reading language-only words. This leaves the
    # end markers intact and keeps local words out of every other filter.
    rules.stage(
        "lookup RestoreInitial { sub @vHint by @srcHint; } RestoreInitial;", "ss01"
    )
    for tag in (*DICTIONARIES, "ss03"):
        rules.stage("lookup RestoreInitial;", tag)
    for tag, extra in LOCAL_WORDS.items():
        rules.scan("Local" + tag, word_rules(rules, extra, paint), tag)
    rules.stage("sub @vCall by @srcCall; sub period.Range by period;")
    # A known language can recognize short statements without a punctuation hint.
    rules.stage(
        """
        lookup Confirm {
            sub @vMaybe by @confirmed;
            sub @vPossibleType by @vType;
        } Confirm;
        """,
        "ss01",
    )
    for tag in DICTIONARIES:
        rules.stage("lookup Confirm;", tag)
    # The C family commonly uses SQL names like LIMIT and KEY as constants.
    caps = rules.names(sorted(set(SQL) & set(ascii_uppercase)))
    rules.group("sqlCaps", [f"{name}.Key" for name in caps])
    rules.group("caps", caps)
    rules.stage("sub @sqlCaps by @caps;", "ss02")


def allow_words(rules, words, allowed, soft=()):
    # Reuse the neutral hint glyphs as temporary masks. A single masked
    # initial prevents a match, without storing a second set of colored words.
    excluded = []
    # The shared word lookup checks dots and hyphens after boundary marking.
    body = ["ignore sub [@word @vHint] @initials';", "subtable;"]
    # A soft keyword can be an assignment target, as in 'match = value'.
    targets = [(name + tail, False) for name in soft for tail in ("=", " =")]
    for word, accept in targets + exceptions(words, set(allowed)):
        if len(word) == 1:
            excluded.append(rules.cmap[word])
            continue
        initial, *rest = [rules.cmap[c] + "'" for c in word]
        tail = " ".join(rest)
        if accept:
            body.append(f"ignore sub {initial} {tail};")
        else:
            body.append(f"sub {initial} lookup toHint {tail};")
    if excluded:
        body.append(f"subtable; sub [{' '.join(excluded)}]' lookup toHint;")
    return "\n".join(body)


def word_painter(rules, *dictionaries):
    """Share repeated substitution lists, without a second scan of the line."""
    counts = Counter(
        (role, len(word))
        for dictionary in dictionaries
        for word, role in dictionary.items()
    )
    counts.update(("Maybe", len(word)) for word in LEADING)
    rules.group("stem", ["@srcCall", "@vMaybe"])
    rules.group("last", ["@vCall", "@vHint"])
    shared = set()
    for tag in LEXICON:
        body = []
        for (role, size), count in sorted(counts.items()):
            # Inline costs four bytes per substitution. A shared rule adds
            # two bytes for each input class and an offset and counts.
            if tag != role or 4 * (size - 1) * count <= 6 * size + 8:
                continue
            shared.add((tag, size))
            cells = ["@stem"] * (size - 1) + ["@last"]
            body.append("sub " + " ".join(f"{c}' lookup to{tag}" for c in cells) + ";")
        if body:
            rules.definitions.append(
                f"lookup Paint{tag} {{ lookupflag IgnoreMarks; {' '.join(body)} }} Paint{tag};"
            )

    def paint(letters, tag):
        if (tag, len(letters)) in shared:
            first, *tail = letters
            return f"{first}' lookup Paint{tag} " + " ".join(f"{c}'" for c in tail)
        return " ".join(f"{c}' lookup to{tag}" for c in letters)

    return paint


def word_rules(rules, words, paint, *, fold=False, shared=None):
    # Keep the left guard separate. The remaining rules share one class-indexed
    # subtable, so the shaper can jump straight to the matching initial letter.
    initials = "letters" if fold else "initials"
    guard = "@word period @vJoin" if fold else "@word period @vJoin @vHint"
    if shared:
        initials += " @vMaybe"
        guard += " @vMaybe"
    body = [f"ignore sub [{guard}] [@{initials}]';", "subtable;"]
    # The end marker makes the rules disjoint. Group matching substitutions
    # together so the web font compressor can reuse them.
    for word in sorted(words, key=lambda w: ("" if fold else words[w], len(w), w)):
        seq = []
        for i, c in enumerate(word):
            end = ".Call" if i == len(word) - 1 else ""
            seq.append(f"[{c}{end} {c.lower()}{end}]" if fold else rules.cmap[c] + end)
        # After another plain word, defer common verbs to the evidence pass.
        # A statement can still start with "return name" or "from x import y".
        if word in LEADING:
            prefix = "[@word @vCall @vMaybe @vPossibleType] space"
            body.append(f"sub {prefix} {paint(seq, 'Maybe')};")
        body.append(f"sub {paint(seq, words[word])};")
    if shared:
        body.append("subtable;")
        for word in sorted(shared, key=lambda w: (len(w), w)):
            seq = [f"[{c} {c.lower()}.Maybe]" for c in word[:-1]]
            last = word[-1]
            seq.append(f"[{last}.Call {last.lower()}.Hint]")
            body.append(f"sub {paint(seq, 'Key')};")
    return "\n".join(body)


def evidence(rules: Rules):
    # Propagate evidence across identifiers and separators, never through a comment.
    rules.group(
        "signals",
        [
            "@vHint",
            "@vKey",
            "@vValue",
            "@vType",
            "@vCall",
            "@vEndColon",
            "@vNumHint",
            "@vHex",
            "@vBin",
            "@vOct",
            "@vClose",
            "quotedbl.Dq",
            "quotesingle.Sq",
            "grave.Bt",
            "bracketleft",
            "bracketright",
            "parenleft",
            "parenright",
            "braceleft",
            "braceright",
            "equal",
            "semicolon",
            "less",
            "greater",
        ],
    )
    for direction in ("Before", "After"):
        lines = []
        if direction == "After":
            lines.extend(
                [
                    "sub colon space @vPossibleType' by @vType;",
                    "sub colon @vPossibleType' by @vType;",
                ]
            )
        for src, dest in [
            ("vMaybe", "confirmed"),
            ("vPossibleType", "vType"),
            ("vNum", "vNumHint"),
            ("srcHint", "vHint"),
        ]:
            if direction == "Before":
                lines.append(f"rsub @{src}' @signals by @{dest};")
            else:
                lines.append(f"sub @signals @{src}' by @{dest};")
        rules.scan(direction, "\n".join(lines))
