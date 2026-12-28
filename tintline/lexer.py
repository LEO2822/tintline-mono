"""Carry lexical context in the preceding glyph. Scan each shaping run left to right."""

from tintline.color import Role, Rules
from tintline.words import evidence, keywords


def comment_options(rules: Rules):
    # These neutral aliases only change which delimiters can start a comment.
    # They remain normal input to the string states, including escaped quotes.
    rules.alphabet.extend(rules.variants("Plain", None, " */#-'\\"))
    rules.alphabet.extend(rules.variants("Start", None, "/#-"))
    rules.group("raw", rules.alphabet)
    rules.option(
        "ss01",
        "Python syntax",
        """
        sub space asterisk' space by asterisk.Plain;
        sub slash by slash.Plain;
        sub numbersign by numbersign.Start;
        sub hyphen' hyphen by hyphen.Plain;
    """,
    )
    rules.option(
        "ss02",
        "C family syntax",
        """
        sub numbersign by numbersign.Plain;
        ignore sub colon slash' slash;
        ignore sub colon slash slash' slash;
        sub slash' slash by slash.Start;
        sub hyphen' hyphen by hyphen.Plain;
    """,
    )
    rules.option(
        "ss03",
        "SQL comments and keywords",
        """
        sub numbersign by numbersign.Plain;
        sub space asterisk' space by asterisk.Plain;
        sub backslash by backslash.Plain;
        sub slash' slash by slash.Plain;
        sub hyphen' hyphen by hyphen.Start;
    """,
    )
    rules.option(
        "ss05",
        "Rust syntax",
        """
        ignore sub quotesingle' @word quotesingle;
        sub quotesingle' @word by quotesingle.Plain;
    """,
    )


def documentation_lines(rules: Rules):
    # Protect wildcards, casts and expression continuations from the star
    # rule. Propagate the mask backwards through SQL alignment padding.
    rules.stage(
        """
        rsub [asterisk space] space' [f F] [r R] [o O] [m M] by space.Plain;
        rsub [asterisk space] space' [i I] [n N] [t T] [o O] by space.Plain;
        rsub @word space' [a A] [s S] space by space.Plain;
        rsub @word space' f o r space by space.Plain;
        rsub @word space' i f space by space.Plain;
        rsub @word space' i n space by space.Plain;
        rsub space space' [@digits dollar hyphen plus parenleft] by space.Plain;
        rsub [asterisk space] space' space.Plain by space.Plain;
        """
    )
    rules.group(
        "nonspace", [g for g in rules.alphabet if g not in ("space", "space.Plain")]
    )
    rules.variants("Indent", None, " ")
    rules.variants("Even", None, " ")
    # In a block indented by two or four spaces the star normally sits one
    # column to the right of the opening slash. Require another cue as well.
    start = "sub space.Indent asterisk' lookup toBlock space"
    return [
        "sub space.Indent space' lookup toEven;",
        f"{start} @digits period space;",
        "sub space' lookup toIndent;",
        "ignore sub asterisk' slash @nonspace;",
        "sub asterisk' lookup toBlock slash;",
        f"{start} [at less] @word;",
        f"{start} space [@word space less at];",
        # Match two words with bounded lookahead. A single operand after
        # a multiplication sign is too ambiguous without explicit ss08.
        *(f"{start} {'@word ' * n}space @word;" for n in range(1, 19)),
    ]


def strings_and_comments(rules: Rules):
    quotes = {"Dq": "quotedbl", "Sq": "quotesingle", "Bt": "grave"}
    rules.variants("Line", Role.COMMENT)
    rules.variants("Block", Role.COMMENT)
    rules.variants("Open", Role.COMMENT, "/*")
    rules.variants("Stop", Role.COMMENT, "/")
    rules.variants("Close", Role.STRING, "\"'`")
    rules.group("prefix", rules.names("fFrRbBuUL"))
    rules.group("doublePrefix", rules.names("fFbB"))
    rules.group("digits", rules.names("0123456789"))
    # Most adjacent glyphs in source code cannot open a string or comment.
    openers = set(rules.names("/#-\"'`")) | {
        "slash.Start",
        "numbersign.Start",
        "hyphen.Start",
        "quotesingle.Plain",
    }
    rules.group("ordinary", [g for g in rules.alphabet if g not in openers])
    # Temporarily mark leading spaces so only the first non-space character
    # can start a documentation line. Restore spaces before the main scan.
    rules.option(
        "ss08",
        "Documentation comments",
        """
        ignore sub @raw [space asterisk]';
        sub space' lookup toLine;
        sub asterisk' lookup toBlock [space slash slash.Plain slash.Start];
        sub asterisk' lookup toBlock asterisk [slash slash.Start slash.Plain];
        ignore sub asterisk' @raw;
        sub asterisk' lookup toBlock;
        sub space.Line by space;
    """,
    )
    rules.option(
        "ss04",
        "Continue block comment",
        """
        ignore sub [@raw @vBlock] @raw';
        sub @raw' lookup toBlock;
    """,
    )
    documentation = documentation_lines(rules)
    body = [
        "ignore sub [@raw @vClose @vStop] @ordinary';",
        "sub @vLine @raw' lookup toLine;",
        "sub asterisk.Block slash' lookup toStop;",
        "sub asterisk.Block [slash.Start slash.Plain]' by slash.Stop;",
        "sub [@vOpen @vBlock] @raw' lookup toBlock;",
    ]
    for state, quote in quotes.items():
        rules.variants(state, Role.STRING)
        rules.variants(f"{state}Esc", Role.STRING, "\\")
        if state == "Sq":
            body.append("sub @vSq quotesingle.Plain' by quotesingle.Close;")
        body.extend(
            [
                f"sub @v{state} {quote}' lookup toClose;",
                f"sub @v{state} backslash' lookup to{state}Esc;",
                # Escaped characters skip the two delimiter checks above.
                f"sub [@v{state} @v{state}Esc] @raw' lookup to{state};",
            ]
        )
    body.extend(
        [
            # The fast path and the quote and comment states above have
            # consumed all spaces and stars except at the start of a run.
            *documentation,
            "ignore sub @ordinary';",
            "sub @vStart' lookup toLine;",
            "ignore sub colon slash' slash;",
            "ignore sub colon slash slash' slash;",
            "ignore sub [@word parenright bracketright] space slash' slash space @digits;",
            "ignore sub @digits slash' slash @digits;",
            "sub slash' lookup toLine slash;",
            "sub slash' lookup toOpen asterisk' lookup toOpen;",
            "ignore sub @word numbersign';",
            "sub numbersign' lookup toLine space;",
            "sub numbersign' lookup toLine exclam [slash space];",
            "ignore sub less exclam hyphen' hyphen;",
            "ignore sub [@word parenright bracketright] hyphen' hyphen;",
            "sub hyphen' lookup toLine hyphen space;",
            "ignore sub ampersand quotesingle' @word, less quotesingle' @word;",
            "ignore sub b r e a k space quotesingle' @word;",
            "ignore sub c o n t i n u e space quotesingle' @word;",
            "ignore sub [plus colon] space quotesingle' @word [greater comma semicolon parenright];",
            "ignore sub [comma less] space quotesingle' @word [comma greater colon];",
            "ignore sub quotesingle' s t a t i c [space greater comma plus];",
            "ignore sub @word [r R] @doublePrefix quotesingle';",
            "ignore sub @word @doublePrefix [r R] quotesingle';",
            "sub [r R] @doublePrefix quotesingle' lookup toSq;",
            "sub @doublePrefix [r R] quotesingle' lookup toSq;",
            "ignore sub @word @prefix quotesingle';",
            "sub @prefix quotesingle' lookup toSq;",
            "ignore sub @word quotesingle';",
            "sub quotesingle' lookup toSq;",
            "sub quotedbl' lookup toDq;",
            "sub grave' lookup toBt;",
        ]
    )
    rules.scan("Lex", "\n".join(body))
    rules.option("ss06", "String span", "lookup toDq;")
    rules.option("ss07", "Comment span", "lookup toLine;")


def numbers(rules: Rules):
    rules.variants("Num", Role.NUMBER, "0123456789_.eE+-n")
    rules.variants("Hex", Role.NUMBER, "xX0123456789abcdefABCDEF_")
    rules.variants("Bin", Role.NUMBER, "bB01_")
    rules.variants("Oct", Role.NUMBER, "oO01234567_")
    rules.variants("NumHint", Role.NUMBER, "0123456789_.eE+-n")
    rules.scan(
        "Numbers",
        """
        ignore sub [numbersign numbersign.Plain numbersign.Start] @digits';
        sub zero.Num [x X]' lookup toHex [@digits a b c d e f A B C D E F underscore];
        sub zero.Num [b B]' lookup toBin [zero one underscore];
        sub zero.Num [o O]' lookup toOct [zero one two three four five six seven underscore];
        sub @vHex @srcHex' lookup toHex;
        sub @vBin @srcBin' lookup toBin;
        sub @vOct @srcOct' lookup toOct;
        sub @vNum @digits' lookup toNum;
        sub @vNum underscore' lookup toNum @digits;
        sub @vNum [e E]' lookup toNum @digits;
        sub @vNum [e E]' lookup toNum [plus hyphen] @digits;
        sub [e.Num E.Num] [plus hyphen]' lookup toNum @digits;
        ignore sub [@word period] period' @digits;
        sub period' lookup toNum @digits;
        ignore sub @vNum n' @word;
        sub @vNum n' lookup toNum;
        ignore sub @word period @digits', @word @digits';
        sub @digits' lookup toNum;
    """,
    )

    rules.variants("Suffix", Role.NUMBER, "uUlLfF")
    rules.group("integer", ["@vNum", "@vHex", "@vBin", "@vOct"])
    rules.group("unsigned", ["u", "U"])
    rules.group("long", ["l", "L"])
    body = []
    # Try the longest endings first, and leave the next identifier untouched.
    for suffix in ("ull", "llu", "ll", "lu", "ul", "u", "l"):
        letters = ["@unsigned" if ch == "u" else "@long" for ch in suffix]
        guard = " ".join(g + "'" for g in letters)
        paint = " ".join(g + "' lookup toSuffix" for g in letters)
        body.append(f"ignore sub @integer {guard} @word;")
        body.append(f"sub @integer {paint};")
    body.extend(
        [
            "ignore sub @vNum period' [f F l L]' @word;",
            "sub @vNum period' lookup toNum [f F l L]' lookup toSuffix;",
            "ignore sub @vNum period' [@word period];",
            "sub @vNum period' lookup toNum;",
            "ignore sub @vNum [f F]' @word;",
            "sub @vNum [f F]' lookup toSuffix;",
        ]
    )
    rules.scan("CNumbers", "\n".join(body), "ss11")
    rules.stage("lookup CNumbers;", "ss12")


def calls(rules: Rules):
    rules.scan(
        "Calls",
        """
        rsub @srcCall' exclam [parenleft bracketleft braceleft] by @vCall;
        rsub @srcCall' [parenleft @vCall] by @vCall;
    """,
    )


def highlight(font, *, labels=True):
    rules = Rules(font, labels=labels)
    comment_options(rules)
    strings_and_comments(rules)
    keywords(rules)
    numbers(rules)
    calls(rules)
    evidence(rules)
    # Reuse neutral variants that the code-context pass already needs.
    rules.variants("Symbol", None, "[](){};=<>@#^")
    common = rules.names("&|/:.?!+*-%~,")
    rules.group("punctuation", common)
    rules.group("neutral", [name + ".Hint" for name in common])
    rules.stage("sub @srcSymbol by @vSymbol; sub @punctuation by @neutral;")
    rules.compile()
