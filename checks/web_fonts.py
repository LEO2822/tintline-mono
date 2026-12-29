"""Render the public files in real browsers with page JavaScript disabled."""

from io import BytesIO
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from codeblock import render, standalone
from tintline.base import ROOT
from tintline.color import PALETTES, Role

SAMPLE = 'const n: number = read(42, "ok", true); // note'
CASES = {
    "python": ("yield end, total // count #comment", "#", Role.COMMENT),
    "c": ("total // 2", "2", Role.COMMENT),
    "sql": ("Select class, n--comment", "m", Role.COMMENT),
    "continue": ("inside */ return", "i", Role.COMMENT),
    "doc": ("  * return */ x", "r", Role.COMMENT),
    "rust": ("'outer: return", "n", Role.KEYWORD),
}
MULTILINE = "/* head\nreturn\nend */\nconst s = `A\nreturn\nB`; return 42;"
LANGUAGES = {
    "javascript": ("const", "string"),
    "typescript": ("interface", "move"),
    "python": ("yield", "end"),
    "rust": ("let", "var"),
    "go": ("range", "val"),
    "c": ("register", "func"),
    "cpp": ("constexpr", "str"),
    "sql": ("Select", "let"),
}
DOC_LANGUAGES = ("javascript", "typescript", "go", "rust", "c", "cpp")


def fixture(dest: Path):
    (dest / "fonts").mkdir()
    for file in (ROOT / "fonts").glob("*.woff2"):
        copyfile(file, dest / "fonts" / file.name)
    copyfile(ROOT / "tintline.css", dest / "tintline.css")
    copyfile(ROOT / "tintline-tokens.css", dest / "tintline-tokens.css")
    html = [
        '<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="tintline.css">',
        '<link rel="stylesheet" href="tintline-tokens.css">',
        (
            "<style>body{margin:0}textarea,pre{display:block;margin:0;border:none;padding:0;"
            "font:32px/48px monospace;width:950px;height:48px;overflow:hidden;resize:none}"
            "#bold{font-weight:700}</style>"
        ),
    ]
    for name, _, _ in PALETTES:
        html.append(
            f'<pre class="tintline" data-palette="{name.lower()}">{SAMPLE}</pre>'
        )
    for tag, (text, _, _) in CASES.items():
        html.append(f'<pre class="tintline" data-comments="{tag}">{text}</pre>')
    html.append(f'<pre class="tintline" data-highlight="off">{SAMPLE}</pre>')
    html.append(
        f'<textarea id="bold" class="tintline" data-palette="ink">{SAMPLE}</textarea>'
    )
    for cut, palette in (("ascii", "clay"), ("latin", "lagoon")):
        html.append(
            f'<pre class="tintline" data-subset="{cut}" data-palette="{palette}">{SAMPLE}</pre>'
        )
    for name, weight in [("clay", 545), ("lagoon", 700), ("signal", 900)]:
        html.append(
            f'<pre class="tintline" data-variable data-palette="{name}" style="font-weight:{weight}">{SAMPLE}</pre>'
        )
    html.extend(
        [
            "<style>.multi pre{height:auto}.multi code{font-size:inherit}</style><div class=multi>",
            render(MULTILINE, "javascript", "paper"),
            render('let x = r#"Hello, "мир""#; return 42;', "rust", "paper"),
            "</div>",
            f'<pre class="tintline" data-palette="auto">{SAMPLE}</pre>',
        ]
    )
    path = dest / "check.html"
    for language, (keyword, identifier) in LANGUAGES.items():
        html.append(
            f'<pre class="tintline" id="{language}" data-language="{language}" '
            f'data-palette="paper">{keyword} {identifier};</pre>'
        )
        if language in DOC_LANGUAGES:
            html.append(
                f'<pre class="tintline" id="doc-{language}" data-comments="doc" data-language="{language}" '
                f'data-palette="paper"> * doc */ {keyword} {identifier};</pre>'
            )
    html.append(
        '<pre id="continued" class="tintline" data-palette="paper">   * Look here */ return 42;</pre>'
    )
    # A site theme can reset contextual alternates via the font shorthand.
    html.append(
        '<style>#theme{font:32px/48px "Tintline Mono"}</style>'
        '<pre id="theme" class="tintline" data-palette="ink" data-highlight="tokens">'
        '<code><span data-token="string">`start </span>${place + '
        '<span data-token="number">42</span>}<span data-token="string">`</span></code></pre>'
    )
    path.write_text("".join(html))
    return path.as_uri()


def contains(im, hex_code):
    color = bytes.fromhex(hex_code)
    return any(
        max(abs(a - b) for a, b in zip(rgb, color)) <= 2
        for _, rgb in im.getcolors(65536)
    )


def check(browser, url):
    errors = []
    page = browser.new_page(
        java_script_enabled=False, viewport={"width": 960, "height": 1200}
    )
    page.on("requestfailed", lambda request: errors.append(request.url))
    page.on(
        "console", lambda msg: errors.append(msg.text) if msg.type == "error" else None
    )
    page.goto(url, wait_until="networkidle")
    im = Image.open(BytesIO(page.screenshot())).convert("RGB")
    assert not errors, errors

    def row(i):
        return im.crop((0, 48 * i, 950, 48 * (i + 1)))

    def expect_palette(index, palette):
        for role, color in zip(Role, PALETTES[palette][2].split(), strict=True):
            assert contains(row(index), color), (index, role, color)

    for i in range(len(PALETTES)):
        expect_palette(i, i)
    for i, (text, probe, role) in enumerate(CASES.values(), len(PALETTES)):
        x = round(text.rindex(probe) * 19.2)
        assert contains(
            row(i).crop((x, 0, x + 19, 48)), PALETTES[0][2].split()[role]
        ), text
        if text.startswith(("Select", "yield")):
            assert contains(
                row(i).crop((0, 0, 19, 48)), PALETTES[0][2].split()[Role.KEYWORD]
            )
            start = round((text.index(" ") + 1) * 19.2)
            identifier = row(i).crop((start, 0, start + 56, 48))
            colors = identifier.getcolors(65536)
            assert any(r < 80 for _, (r, _, _) in colors)
            assert all(max(rgb) - min(rgb) <= 2 for _, rgb in colors), text
    off = len(PALETTES) + len(CASES)
    assert all(r == g == b for _, (r, g, b) in row(off).getcolors(65536))
    for index, palette in enumerate([2, 3, 4, 3, 4, 5], off + 1):
        expect_palette(index, palette)
    block = off + 7
    assert page.locator(".multi code").first.text_content() == MULTILINE
    for delta, role in [
        (1, Role.COMMENT),
        (4, Role.STRING),
        (5, Role.KEYWORD),
        (5, Role.NUMBER),
    ]:
        assert contains(row(block + delta), PALETTES[1][2].split()[role]), (delta, role)
    mixed = page.locator(".multi code").last
    span = mixed.locator("span")
    raw = Image.open(BytesIO(span.screenshot())).convert("RGB")
    text = span.text_content()
    cell = raw.width / len(text)
    for word in ("Hello", "мир"):
        start = text.index(word)
        fragment = raw.crop((start * cell, 0, (start + len(word)) * cell, raw.height))
        assert contains(fragment, PALETTES[1][2].split()[Role.STRING]), word
    assert all(r == g == b or g > r for _, (r, g, b) in raw.getcolors(65536))
    complete = Image.open(BytesIO(mixed.screenshot())).convert("RGB")
    assert contains(complete, PALETTES[1][2].split()[Role.NUMBER])
    for language, (keyword, identifier) in LANGUAGES.items():
        sample = page.locator(f"#{language}")
        image = Image.open(BytesIO(sample.screenshot())).convert("RGB")
        split = round((len(keyword) + 0.5) * 19.2)
        assert contains(
            image.crop((0, 0, split, 48)), PALETTES[1][2].split()[Role.KEYWORD]
        ), language
        names = image.crop(
            (split, 0, split + round((len(identifier) + 0.5) * 19.2), 48)
        )
        assert contains(names, "24232a"), language
        assert not any(contains(names, color) for color in PALETTES[1][2].split()), (
            language
        )
        if language in DOC_LANGUAGES:
            shot = page.locator(f"#doc-{language}").screenshot()
            doc = Image.open(BytesIO(shot)).convert("RGB")
            end = len(" * doc */ ") * 19.2
            assert contains(
                doc.crop((0, 0, end, 48)), PALETTES[1][2].split()[Role.COMMENT]
            ), language
            # Subpixel smoothing can round a channel one step differently.
            difference = ImageChops.difference(
                doc.crop((end, 0, end + split + names.width, 48)),
                image.crop((0, 0, split + names.width, 48)),
            )
            assert all(high <= 1 for _, high in difference.getextrema()), language
    doc = Image.open(BytesIO(page.locator("#continued").screenshot())).convert("RGB")
    end = round(len("   * Look here */ ") * 19.2)
    assert contains(doc.crop((0, 0, end, 48)), PALETTES[1][2].split()[Role.COMMENT])
    tail = doc.crop((end, 0, doc.width, 48))
    assert not contains(tail, PALETTES[1][2].split()[Role.COMMENT])
    assert contains(tail, PALETTES[1][2].split()[Role.KEYWORD])
    tokens = Image.open(BytesIO(page.locator("#theme").screenshot())).convert("RGB")
    expression = tokens.crop((round(7 * 19.2), 0, round(17 * 19.2), 48))
    assert contains(expression, "eeedf1")
    assert not contains(expression, PALETTES[2][2].split()[Role.STRING])
    for role in (Role.STRING, Role.NUMBER):
        assert contains(tokens, PALETTES[2][2].split()[role]), role
    area = page.locator("textarea")
    assert area.input_value() == SAMPLE
    area.fill("return 42;")
    assert area.input_value() == "return 42;"
    rendered = Image.open(BytesIO(area.screenshot())).convert("RGB")
    assert contains(rendered, PALETTES[2][2].split()[Role.NUMBER])
    assert contains(rendered, PALETTES[2][2].split()[Role.KEYWORD])
    # Keep the system's colored focus ring outside the text-color check.
    area.blur()
    automatic = page.locator('[data-palette="auto"]')
    for scheme, palette in [("light", 1), ("dark", 2)]:
        page.emulate_media(color_scheme=scheme)
        rendered = Image.open(BytesIO(automatic.screenshot())).convert("RGB")
        for ink in PALETTES[palette][2].split():
            assert contains(rendered, ink), (scheme, ink)
    for mode in [{"media": "print"}, {"media": "screen", "forced_colors": "active"}]:
        page.emulate_media(**mode)
        picture = Image.open(BytesIO(page.screenshot())).convert("RGB")
        colors = picture.getcolors(65536)
        assert sum(n for n, rgb in colors if max(rgb) < 120) > 2000, mode
        assert all(max(rgb) - min(rgb) <= 2 for n, rgb in colors), mode

    page.close()


def check_subset(browser, url, cut):
    page = browser.new_page(java_script_enabled=False)
    page.goto(url, wait_until="networkidle")
    loaded = page.evaluate(
        "[...document.fonts].filter(f => f.status === 'loaded').map(f => f.family)"
    )
    assert len(loaded) == 1 and f"Tintline {cut}" in loaded[0], loaded
    page.close()


def check_portable(browser, url):
    page = browser.new_page(
        java_script_enabled=False, offline=True, device_scale_factor=2
    )
    requests = []
    page.on("request", lambda r: requests.append(r.url))
    page.goto(url, wait_until="networkidle")
    assert page.locator("code").text_content() == SAMPLE
    picture = Image.open(BytesIO(page.locator("code").screenshot())).convert("RGB")
    for color in PALETTES[2][2].split():
        assert contains(picture, color), color
    assert all(address == url or address.startswith("data:") for address in requests)
    page.close()


def check_editable_demo(browser):
    url = (ROOT / "downloads/TintlineMono-demo.html").as_uri()
    page = browser.new_page(
        java_script_enabled=False, offline=True, viewport={"width": 320, "height": 800}
    )
    page.goto(url, wait_until="networkidle")
    assert page.evaluate("""[...document.querySelectorAll('textarea, pre')].every(
        el => el.scrollWidth <= el.clientWidth + 1
    )""")
    code = page.locator("#example")
    line = 'return "café"; // return 42'
    code.fill(line)
    code.blur()
    active = Image.open(BytesIO(code.screenshot())).convert("RGB")
    for role in (Role.KEYWORD, Role.STRING, Role.COMMENT):
        assert contains(active, PALETTES[2][2].split()[role]), role
    page.locator("#color").uncheck()
    plain = Image.open(BytesIO(code.screenshot())).convert("RGB")
    assert not contains(plain, PALETTES[2][2].split()[Role.KEYWORD])
    assert code.input_value() == line
    page.close()


def main():
    with TemporaryDirectory(dir=ROOT) as temp, sync_playwright() as pw:
        url = fixture(Path(temp))
        single = Path(temp) / "portable.html"
        single.write_text(standalone(SAMPLE, "typescript"))
        for cut in ("ASCII", "Latin"):
            Path(temp, f"{cut}.html").write_text(
                '<!doctype html><meta charset=utf-8><link rel="stylesheet" href="tintline.css">'
                f'<pre class="tintline" data-subset="{cut.lower()}">{SAMPLE}</pre>'
            )
        for engine in (pw.chromium, pw.firefox, pw.webkit):
            browser = engine.launch()
            try:
                check(browser, url)
                check_portable(browser, single.as_uri())
                check_editable_demo(browser)
                for cut in ("ASCII", "Latin"):
                    check_subset(browser, Path(temp, f"{cut}.html").as_uri(), cut)
                print(engine.name, browser.version, "passed")
            finally:
                browser.close()


if __name__ == "__main__":
    main()
