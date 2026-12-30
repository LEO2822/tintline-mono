"""Exercise the shipped editor and its generated pages without network access."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image
from playwright.sync_api import sync_playwright

from checks.paste import headless_shell
from checks.precision_safety import (
    check_edits,
    check_hidden_preview,
    check_no_script,
    check_restore,
    check_worker_failure,
    delay_confirmation,
)
from checks.precision_touch import (
    check_hidden_pane,
    check_size_transitions,
    check_touch_input,
)
from checks.touch import SAMPLE, check_rows
from checks.web_fonts import contains
from tintline.base import ROOT
from tintline.color import PALETTES, Role

EDITOR = (ROOT / "downloads/TintlineMono-precision.html").as_uri()


def open_editor(browser, errors, *, mobile=False, init=None, paste=False):
    page = browser.new_page(
        offline=True,
        has_touch=mobile,
        permissions=["clipboard-write", "clipboard-read"] if paste else None,
        viewport={"width": 390 if mobile else 1280, "height": 850},
    )
    page.set_default_timeout(6000)
    page.on("pageerror", errors.append)
    page.on(
        "request",
        lambda req: errors.append(req.url) if req.url.startswith("http") else None,
    )
    if init:
        page.add_init_script(init)
    page.goto(EDITOR)
    page.evaluate("document.fonts.ready")
    return page


def state(page, expected="ready"):
    page.locator(f'#status[data-state="{expected}"]').wait_for()
    assert page.locator("#save").is_enabled() == (expected == "ready")
    if expected == "ready":
        assert (
            page.locator("#result code").text_content()
            == page.locator("#source").input_value()
        )


def check_palettes(page):
    text = 'const value = new Map(); /* note */ log("ok", true, 42);'
    page.locator("#source").fill(text)
    state(page)
    page.add_style_tag(content="#result pre {font-size:28px}")
    for index in range(1, len(PALETTES)):
        name, _, colors = PALETTES[index]
        page.select_option("#palette", name.lower())
        image = Image.open(BytesIO(page.locator("#result").screenshot())).convert("RGB")
        for role, color in zip(Role, colors.split(), strict=True):
            assert contains(image, color), (name, role)
    page.select_option("#palette", "auto")
    for scheme, index in [("dark", 2), ("light", 1)]:
        page.emulate_media(color_scheme=scheme)
        image = Image.open(BytesIO(page.locator("#result").screenshot())).convert("RGB")
        for color in PALETTES[index][2].split():
            assert contains(image, color), (scheme, color)
    for mode in [{"media": "print"}, {"media": "screen", "forced_colors": "active"}]:
        page.emulate_media(**mode)
        assert page.locator("#result").evaluate("""e => {
          const ink = getComputedStyle(e.firstElementChild).color;
          return [...e.querySelectorAll("span")].every(s => getComputedStyle(s).color === ink);
        }"""), mode
    page.emulate_media(media="screen", forced_colors="none")


def check_download(page, directory):
    field = page.locator("#source")
    source = (
        "\n/* <img src=x onerror=alert(1)> & </pre></code> */\n"
        "const t = `🌱 ${n+1} </script><script>window.bad=true</script>`;\n"
        "// العربية 𝒙\n\n"
    )
    field.fill(source)
    page.select_option("#palette", "lagoon")
    state(page)
    delay_confirmation(page)
    page.locator("#save").click()
    with page.expect_download() as download:
        page.get_by_role("button", name="Confirm download").click()
    path = directory / "saved.html"
    download.value.save_as(path)
    html = path.read_text(encoding="utf-8")
    assert len(html.encode()) < 90_000
    assert "<script" not in html.lower() and "<img" not in html.lower()
    assert "SIL OPEN FONT LICENSE" in html and "@lezer" not in html
    assert html.count("data:font/woff2;base64,") == 1
    page.goto(path.as_uri())
    page.evaluate("document.fonts.ready")
    assert page.title() == "Code sample · Tintline Mono"
    assert page.locator("head meta[charset]").get_attribute("charset") == "utf-8"
    policy = page.locator(
        'head meta[http-equiv="Content-Security-Policy"]'
    ).get_attribute("content")
    assert "default-src 'none'" in policy and "font-src data:" in policy
    assert page.locator('head meta[name="viewport"]').count() == 1
    assert page.locator("code").text_content() == source
    assert not page.locator("script, img, iframe, link").count()
    assert page.locator("pre.tintline").get_attribute("data-palette") == "lagoon"
    assert page.locator('[data-token="number"]').text_content() == "1"
    assert page.evaluate("document.fonts.check('16px \"Tintline Mono\"')")


def check_desktop(browser, directory, errors):
    page = open_editor(browser, errors)
    try:
        state(page)
        assert page.evaluate("""[...document.fonts].some(f =>
          f.status==="loaded" && f.family.includes("Tintline Mono"))""")
        assert not page.locator(".tabs").is_visible()
        samples = set()
        for language in ("javascript", "typescript", "jsx", "tsx", "python", "rust"):
            page.select_option("#language", language)
            state(page)
            samples.add(page.locator("#source").input_value())
            assert page.locator("#result span").count() > 5, language
        assert len(samples) == 6
        page.select_option("#language", "javascript")
        state(page)
        check_edits(page, state)
        page.select_option("#language", "javascript")
        check_palettes(page)
        check_download(page, directory)
    finally:
        page.close()


def wait_for_colors(page, role="string"):
    # The offline editor blocks eval, including string-based wait predicates.
    assert page.evaluate(
        """async role=>{
      for(let n=0; n<100; n++){
        if(CSS.highlights?.get('tl-'+role)?.size) return true
        const layer=document.getElementById('mirror')
        if(!layer.hidden && layer.textContent===document.getElementById('source').value &&
           layer.querySelector('[data-token="'+role+'"]')) return true
        await new Promise(requestAnimationFrame)
      }
      return false
    }""",
        role,
    ), role


def check_phone(browser, errors, *, paste=False):
    page = open_editor(browser, errors, mobile=True, paste=paste)
    try:
        state(page)
        field = page.locator("#source")
        assert not field.is_visible() and page.locator("#result").is_visible()
        for width in (320, 360, 390, 412, 768):
            page.set_viewport_size({"width": width, "height": 840})
            assert page.evaluate(
                "document.documentElement.scrollWidth <= innerWidth"
            ), width
            for control in ("#language", "#palette", "#save", "#edit", "#preview"):
                box = page.locator(control).bounding_box()
                assert box["height"] >= 44, (width, control, box)
        page.set_viewport_size({"width": 412, "height": 880})
        page.tap("#edit")
        assert field.is_visible() and not page.locator("#result").is_visible()
        assert page.locator("#live").is_visible()
        wait_for_colors(page, "keyword")
        check_size_transitions(page, state, paste=paste)
        check_hidden_pane(page, state, wait_for_colors)
        for sample in [SAMPLE, SAMPLE[:-2]]:
            field.fill(sample)
            state(page, "editing")
            wait_for_colors(page)
            check_rows(field)
            assert field.input_value() == sample
        page.tap("#preview")
        state(page, "syntax")
        assert page.evaluate(
            "!CSS.highlights?.size && document.getElementById('mirror').hidden"
        )
        page.tap("#edit")
        wait_for_colors(page)
        check_rows(field)
        page.locator("#live").uncheck()
        assert page.evaluate(
            "!CSS.highlights?.size && document.getElementById('mirror').hidden"
        )
        page.locator("#live").check()
        wait_for_colors(page)
        check_rows(field)
        text = 's = f"""{row["label"]}\n{value + 7} days"""\n# 🌱'
        field.fill(text)
        page.select_option("#language", "python")
        field.evaluate("e => e.setSelectionRange(3, 13)")
        page.tap("#preview")
        state(page)
        assert page.locator('[data-token="number"]').text_content() == "7"
        assert page.locator("#result").is_visible()
        page.tap("#edit")
        assert field.input_value() == text
        assert field.evaluate("e => [e.selectionStart, e.selectionEnd]") == [3, 13]
        page.tap("#device summary")
        for _ in range(2):
            page.tap("#check")
            page.locator("#check:enabled").wait_for()
            assert page.locator("#report").text_content() == (
                "Font loaded. All 6 parser examples passed."
            )
        assert field.input_value() == text
        assert page.locator("#language").input_value() == "python"
        assert field.evaluate("e => [e.selectionStart, e.selectionEnd]") == [3, 13]
        assert page.locator("#save").is_enabled()
        page.emulate_media(color_scheme="light")
        block = page.locator("#device pre")
        picture = Image.open(BytesIO(block.screenshot())).convert("RGB")
        for role in (Role.KEYWORD, Role.NUMBER):
            assert contains(picture, PALETTES[1][2].split()[role]), role
        check_hidden_preview(page, state)
        assert field.is_visible() and page.locator("#result").is_visible()
    finally:
        page.close()


def main():
    with TemporaryDirectory(dir=ROOT / ".work") as folder, sync_playwright() as pw:
        for engine in (pw.chromium, pw.firefox, pw.webkit):
            # Only the dedicated shell has an isolated in-memory clipboard.
            paste = engine.name == "chromium"
            browser = engine.launch(executable_path=headless_shell() if paste else None)
            errors = []
            try:
                check_desktop(browser, Path(folder), errors)
                check_phone(browser, errors, paste=paste)
                check_touch_input(browser, errors, open_editor, state, wait_for_colors)
                check_restore(browser, open_editor, errors, state)
                check_no_script(browser, EDITOR)
                check_worker_failure(browser, open_editor, errors, state)
                assert not errors, errors
                print(
                    engine.name,
                    "precision editor and offline export passed",
                    flush=True,
                )
            finally:
                browser.close()


if __name__ == "__main__":
    main()
