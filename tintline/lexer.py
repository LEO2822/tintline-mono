"""Carry lexical context in the preceding glyph. Scan each shaping run left to right."""

from string import ascii_letters, digits

from tintline.color import IDENT, Role, Rules
from tintline.words import evidence, keywords


def comment_options(rules: Rules):
    # These neutral aliases only change which delimiters can start a comment.
    # They remain normal input to the string states, including escaped quotes.
    rules.alphabet.extend(rules.variants("Plain", None, " */#-'\\"))
    rules.alphabet.extend(rules.variants("Start", None, "/#-"))
    rules.alphabet.extend(rules.variants("Literal", None, "/"))
    rules.alphabet.extend(rules.variants("Quoted", None, "'"))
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
        sub quotesingle' @word quotesingle by quotesingle.Quoted;
        sub quotesingle' @word by quotesingle.Plain;
    """,
    )
    rules.stage("sub backslash' grave by backslash.Plain;", "ss13")
    # Protect digit separators before a hex digit such as F can be mistaken
    # for the string prefix in F'...'. Keep character literals distinct.
    rules.group("hexDigits", rules.names("0123456789abcdefABCDEF"))
    rules.scan(
        "Separators",
        """
        sub u eight quotesingle' by quotesingle.Quoted;
        sub U quotesingle' by quotesingle.Quoted;
        sub @hexDigits quotesingle' @hexDigits by quotesingle.Plain;
        """,
        "ss11",
    )
    rules.stage("lookup Separators;", "ss12")


def patterns(rules: Rules):
    # Flag common expression starts. Lex decides whether the candidate
    # slash is inside a comment, a string, or another pattern.
    rules.group("operand", rules.names("(,=:!&|?{;["))
    rules.scan(
        "PatternStart",
        """
        sub quotesingle' by quotesingle.Quoted;
        ignore sub @raw numbersign.Plain';
        sub numbersign.Plain' exclam [slash space] by numbersign.Start;
        ignore sub [@word period] r e t u r n space';
        sub r e t u r n space' by space.Plain;
        sub equal greater space' by space.Plain;
        sub [@operand space.Plain] space' by space.Plain;
        ignore sub @raw space';
        sub space' by space.Plain;
        ignore sub slash' [asterisk slash slash.Start space];
        ignore sub [numbersign numbersign.Plain] exclam slash';
        ignore sub [@word period] r e t u r n slash';
        sub r e t u r n slash' by slash.Literal;
        sub [@operand space.Plain] slash' by slash.Literal;
        sub equal greater slash' by slash.Literal;
        ignore sub @raw slash';
        sub slash' by slash.Literal;
        """,
        "ss09",
    )
    rules.stage(
        "lookup RestoreSpace { sub space.Plain by space; } RestoreSpace;", "ss09"
    )
    rules.stage("lookup PatternStart; lookup RestoreSpace;", "ss10")
    printable = "".join(map(chr, range(32, 127)))
    # Calls and keyword hints come later. Reuse their glyphs for the two
    # pattern states, then give those letters their final string color.
    ink = []
    for tag, role, chars in (
        ("Call", Role.CALL, IDENT),
        ("Hint", None, ascii_letters + digits + "_$ .,:!+-*/%&|~?"),
    ):
        copies = rules.variants(tag, role, chars)
        targets = " ".join(rules.bases[g] + ".Dq" for g in copies)
        ink.append(f"sub @v{tag} by [{targets}];")
    for tag, borrow in (("Pattern", "Hint"), ("Class", "Call")):
        rules.variants(tag, Role.STRING, printable, aliases=True, borrow=borrow)
        rules.variants(tag + "Esc", Role.STRING, "\\")
    rules.variants("Flags", Role.STRING, "/dgimsuvy")
    return (
        "\n".join(ink),
        """
        sub @vPattern [slash slash.Start slash.Literal]' by slash.Flags;
        sub @vPattern bracketleft' lookup toClass;
        sub @vPattern backslash' lookup toPatternEsc;
        sub [@vPattern @vPatternEsc] @srcPattern' lookup toPattern;
        sub @vClass bracketright' lookup toPattern;
        sub @vClass backslash' lookup toClassEsc;
        sub [@vClass @vClassEsc] @srcClass' lookup toClass;
        sub @vFlags [d g i m s u v y]' lookup toFlags;
        sub slash.Literal' lookup toPattern;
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
        "slash.Literal",
        "numbersign.Start",
        "hyphen.Start",
        "quotesingle.Plain",
        "quotesingle.Quoted",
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
    ink, regex = patterns(rules)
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
            body.append(
                "sub @vSq [quotesingle.Plain quotesingle.Quoted]' by quotesingle.Close;"
            )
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
            regex,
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
            "sub quotesingle.Quoted' lookup toSq;",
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
    rules.scan("PatternInk", ink, "ss09")
    rules.stage("lookup PatternInk;", "ss10")
    rules.option("ss06", "String span", "lookup toDq;")
    rules.option("ss07", "Comment span", "lookup toLine;")


def suffixes(rules, forms):
    # Match a complete suffix. Reuse the decimal digits for widths like u128.
    result = []
    for form in forms:
        glyphs = [rules.cmap.get(g, g) + "'" for g in form]
        guard = " ".join(glyphs)
        paint = " ".join(
            g + (" lookup toNum" if ch.isdigit() else " lookup toSuffix")
            for ch, g in zip(form, glyphs, strict=True)
        )
        result.append(f"ignore sub @integer {guard} @word;")
        result.append(f"sub @integer {paint};")
    return result


def numbers(rules: Rules):
    decimal = "0123456789_.eEpP+-n'"
    rules.variants("Num", Role.NUMBER, decimal)
    rules.variants("Hex", Role.NUMBER, "xX0123456789abcdefABCDEF_.'")
    rules.variants("Bin", Role.NUMBER, "bB01_'")
    rules.variants("Oct", Role.NUMBER, "oO01234567_")
    rules.variants("NumHint", Role.NUMBER, decimal)
    rules.variants("Suffix", Role.NUMBER, "uUlLfFijJsze")
    rules.group("integer", ["@vNum", "@vHex", "@vBin", "@vOct"])
    # Mark a potential exponent in 1.e-3. The number scan below confirms
    # both the left context and exponent digits before coloring the point.
    rules.scan("ExponentPoint", "sub @digits period' [e E] by period.Range;", "ss01")
    for tag in ("ss03", "ss09", "ss10"):
        rules.stage("lookup ExponentPoint;", tag)
    # In C and Go a hexadecimal fractional part may start with a letter.
    # In Rust the same dot can introduce a field or a method.
    rules.scan(
        "HexPoint",
        "sub [@hexDigits x X] period' [a b c d e f A B C D E F p P] by period.Range;",
        "ss11",
    )
    for tag in ("ss12", "ss13"):
        rules.stage("lookup HexPoint;", tag)
    rules.scan(
        "Numbers",
        """
        ignore sub [numbersign numbersign.Plain numbersign.Start] @digits';
        sub zero.Num [x X]' lookup toHex [@hexDigits underscore];
        sub zero.Num [x X]' lookup toHex [period period.Range] @hexDigits;
        sub zero.Num [b B]' lookup toBin [zero one underscore];
        sub zero.Num [o O]' lookup toOct [zero one two three four five six seven underscore];
        sub @vHex [@hexDigits underscore]' lookup toHex;
        sub @vHex period.Range' by period.Hex;
        sub @vNum period.Range' [e E] @digits by period.Num;
        sub @vNum period.Range' [e E] [plus hyphen] @digits by period.Num;
        sub period.Range' by period;
        sub @vHex period' lookup toHex @digits;
        sub @vHex [p P]' lookup toNum @digits;
        sub @vHex [p P]' lookup toNum [plus hyphen] @digits;
        sub @vBin [zero one underscore]' lookup toBin;
        sub @vOct [zero one two three four five six seven underscore]' lookup toOct;
        sub @vHex quotesingle.Plain' @hexDigits by quotesingle.Hex;
        sub @vBin quotesingle.Plain' [zero one] by quotesingle.Bin;
        sub @vNum quotesingle.Plain' @digits by quotesingle.Num;
        sub @vNum @digits' lookup toNum;
        sub @vNum underscore' lookup toNum [@digits underscore];
        sub @vNum [e E]' lookup toNum @digits;
        sub @vNum [e E]' lookup toNum [plus hyphen] @digits;
        sub [e.Num E.Num p.Num P.Num] [plus hyphen]' lookup toNum @digits;
        ignore sub [@word period] period' @digits;
        sub period' lookup toNum @digits;
        ignore sub @integer n' @word;
        sub @integer n' lookup toNum;
        ignore sub @word period @digits', @word @digits';
        sub @digits' lookup toNum;
    """,
    )

    # A trailing dot can finish a decimal, start a range or access a field.
    rules.scan(
        "Point",
        """
        ignore sub @vNum period' [@word period];
        sub @vNum period' lookup toNum;
        """,
        "ss01",
    )
    for tag in ("ss02", "ss03"):
        rules.stage("lookup Point;", tag)
    rules.scan("Imaginary", "\n".join(suffixes(rules, [["[j J]"]])), "ss01")
    rules.scan("Complex", "\n".join(suffixes(rules, ["i"])), "ss13")
    widths = [["[i u f]", *w] for w in ("32", "64")]
    widths += [["[i u]", *w] for w in ("8", "16", "128", "size")]
    rust = ["sub @integer underscore' lookup toNum [i u f];", *suffixes(rules, widths)]
    rules.scan("RustSuffix", "\n".join(rust), "ss05")
    rules.group("unsigned", ["u", "U"])
    rules.group("long", ["l", "L"])
    body = suffixes(
        rules,
        [
            ["@unsigned" if ch == "u" else "@long" for ch in suffix]
            for suffix in ("ull", "llu", "ll", "lu", "ul", "u", "l")
        ],
    )
    body.extend(
        [
            "ignore sub @vNum period' [f F l L]' @word;",
            "sub @vNum period' lookup toNum [f F l L]' lookup toSuffix;",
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
