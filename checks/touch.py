"""Check a touch-first device without layering anything over the keyboard input."""

from io import BytesIO

from PIL import Image

from checks.web_fonts import contains
from tintline.color import PALETTES, Role


def check_touch(browser, file):
    page = browser.new_page(
        offline=True,
        has_touch=True,
        viewport={"width": 320, "height": 790},
    )
    errors = []
    page.on("pageerror", errors.append)
    page.on(
        "request",
        lambda req: errors.append(req.url) if req.url.startswith("http") else None,
    )
    page.set_default_timeout(5000)
    try:
        page.goto(file.as_uri())
        page.evaluate("document.fonts.ready")
        assert page.evaluate("matchMedia('(pointer: coarse)').matches")
        field = page.locator("textarea")
        preview = page.locator("#preview")
        button = page.locator("#read")
        assert field.is_visible() and button.is_visible() and preview.is_hidden()
        assert not field.evaluate("e=>Tintline.attach(e).refresh()")
        source = "/* comment\nreturn 42;\n*/\nconst n = `one\nreturn 42;\nthree`;\n<img src=x>\n"
        field.fill(source)
        field.evaluate("e=>e.setSelectionRange(3,10)")
        button.click()
        assert preview.is_visible() and field.is_hidden()
        assert preview.text_content() == source
        assert not preview.locator("img").count()
        assert (
            preview.locator("[data-tintline=comment]").text_content()
            == "/* comment\nreturn 42;\n*/"
        )
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        image = Image.open(BytesIO(preview.screenshot())).convert("RGB")
        for role in (Role.STRING, Role.COMMENT, Role.KEYWORD):
            assert contains(image, PALETTES[2][2].split()[role]), role
        page.locator("#theme").select_option("paper")
        assert preview.get_attribute("data-palette") == "paper"
        page.locator("#language").select_option("python")
        assert not preview.locator("[data-tintline=comment]").count()
        button.click()
        assert preview.is_hidden() and field.is_visible()
        assert field.input_value() == source
        assert field.evaluate("e=>[e.selectionStart,e.selectionEnd]") == [3, 10]
        field.fill("x" * 65537)
        button.click()
        assert field.is_visible() and preview.is_hidden()
        assert "too large" in page.locator(".base").text_content()
        assert field.input_value() == "x" * 65537
        assert not errors, errors
    finally:
        page.close()
