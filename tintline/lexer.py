"""Carry lexical context in the preceding glyph. Scan each shaping run left to right."""

from tintline.color import IDENT, Role, Rules
from tintline.words import evidence, keywords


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
    openers = set(rules.names("/#-\"'`"))
    rules.group("ordinary", [g for g in rules.alphabet if g not in openers])
    body = [
        "sub @vLine @raw' lookup toLine;",
        "ignore sub [@raw @vClose @vStop] @ordinary';",
        "sub @vOpen @raw' lookup toBlock;",
        "sub asterisk.Block slash' lookup toStop;",
        "sub @vBlock @raw' lookup toBlock;",
    ]
    for state, quote in quotes.items():
        rules.variants(state, Role.STRING)
        rules.variants(f"{state}Esc", Role.STRING, "\\")
        body.extend(
            [
                f"sub @v{state}Esc @raw' lookup to{state};",
                f"sub @v{state} {quote}' lookup toClose;",
                f"sub @v{state} backslash' lookup to{state}Esc;",
                f"sub @v{state} @raw' lookup to{state};",
            ]
        )
    body.extend(
        [
            "ignore sub colon slash' slash;",
            "ignore sub colon slash slash' slash;",
            "ignore sub [@word parenright bracketright] space slash' slash space @digits;",
            "ignore sub @digits slash' slash @digits;",
            "sub slash' lookup toLine slash;",
            "sub slash' lookup toOpen asterisk' lookup toOpen;",
            "ignore sub @word numbersign';",
            "sub numbersign' lookup toLine space;",
            "sub numbersign' lookup toLine exclam [slash space];",
            "ignore sub [@word parenright bracketright] hyphen' hyphen;",
            "sub hyphen' lookup toLine hyphen space;",
            "ignore sub ampersand quotesingle' @word, less quotesingle' @word;",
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


def numbers(rules: Rules):
    rules.variants("Num", Role.NUMBER, "0123456789_.eE+-n")
    rules.variants("Hex", Role.NUMBER, "xX0123456789abcdefABCDEF_")
    rules.variants("Bin", Role.NUMBER, "bB01_")
    rules.variants("Oct", Role.NUMBER, "oO01234567_")
    rules.variants("NumHint", Role.NUMBER, "0123456789_.eE+-n")
    rules.scan(
        "Numbers",
        """
        sub zero.Num [x X]' lookup toHex [@digits a b c d e f A B C D E F];
        sub zero.Num [b B]' lookup toBin [zero one];
        sub zero.Num [o O]' lookup toOct [zero one two three four five six seven];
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


def calls(rules: Rules):
    rules.variants("Call", Role.CALL, IDENT)
    rules.scan(
        "Calls",
        """
        rsub @srcCall' exclam [parenleft bracketleft braceleft] by @vCall;
        rsub @srcCall' [parenleft @vCall] by @vCall;
    """,
    )


def highlight(font):
    rules = Rules(font)
    strings_and_comments(rules)
    keywords(rules)
    numbers(rules)
    calls(rules)
    evidence(rules)
    rules.compile()
