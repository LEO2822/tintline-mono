"""Carry lexical context in the preceding glyph. Scan each shaping run left to right."""

from tintline.color import Role, Rules


def strings_and_comments(rules: Rules):
    quotes = {"Dq": "quotedbl", "Sq": "quotesingle", "Bt": "grave"}
    rules.variants("Line", Role.COMMENT)
    rules.variants("Block", Role.COMMENT)
    rules.variants("Open", Role.COMMENT, "/*")
    rules.variants("Stop", Role.COMMENT, "/")
    rules.variants("Close", Role.STRING, "\"'`")
    body = [
        "sub @vLine @raw' lookup toLine;",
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
            "sub slash' lookup toLine slash;",
            "sub slash' lookup toOpen asterisk' lookup toOpen;",
            "sub numbersign' lookup toLine [space exclam];",
            "ignore sub [@word parenright bracketright] hyphen' hyphen;",
            "sub hyphen' lookup toLine hyphen space;",
            "ignore sub ampersand quotesingle' @word, less quotesingle' @word;",
            "ignore sub @word quotesingle';",
            "sub quotesingle' lookup toSq;",
            "sub quotedbl' lookup toDq;",
            "sub grave' lookup toBt;",
        ]
    )
    rules.scan("Lex", "\n".join(body))


def highlight(font):
    rules = Rules(font)
    strings_and_comments(rules)
    rules.compile()
