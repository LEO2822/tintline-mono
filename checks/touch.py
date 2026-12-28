"""Check a touch-first device without layering anything over the keyboard input."""

from io import BytesIO

from PIL import Image

from checks.web_fonts import contains
from tintline.color import PALETTES, Role


def check_touch(browser, file, *, playground=False):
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
        page.add_init_script("""Object.defineProperty(navigator,"clipboard",{
          value:{writeText:async text=>{window.copied=text}}
        })""")
        page.goto(file.as_uri())
        page.evaluate("document.fonts.ready")
        assert page.evaluate("matchMedia('(pointer: coarse)').matches")
        field = page.locator("textarea")
        preview = page.locator("#preview")
        button = page.locator("#show-preview" if playground else "#read")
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
        page.locator("#palette" if playground else "#theme").select_option("paper")
        assert preview.get_attribute("data-palette") == "paper"
        if playground:
            page.locator("#weight").select_option("500")
            assert preview.get_attribute("data-variable") is not None
            page.locator("#copy-code").click()
            assert page.evaluate("window.copied") == source
        else:
            page.locator("#language").select_option("python")
            assert not preview.locator("[data-tintline=comment]").count()
        button.click()
        assert preview.is_hidden() and field.is_visible()
        assert field.input_value() == source
        assert field.evaluate("e=>[e.selectionStart,e.selectionEnd]") == [3, 10]
        long_text = "line\n" * 100 + "\n"
        field.fill(long_text)
        height, scroll = field.evaluate("""e=>{
          e.scrollTop=e.scrollHeight
          return [e.scrollHeight,e.scrollTop]
        }""")
        button.click()
        assert preview.text_content() == long_text
        assert preview.evaluate(
            "e=>!getComputedStyle(e,'::after').content.includes('\\u200b')"
        )
        heights = preview.evaluate("e=>[e.scrollHeight,e.scrollTop]")
        assert abs(heights[0] - height) <= 1 and abs(heights[1] - scroll) <= 1, (
            height,
            scroll,
            heights,
        )
        button.click()
        assert field.input_value() == long_text
        assert abs(field.evaluate("e=>e.scrollTop") - scroll) <= 1
        field.fill("x" * 65537)
        button.click()
        assert field.is_visible() and preview.is_hidden()
        assert (
            "too large"
            in page.locator("#notice" if playground else ".base").text_content()
        )
        assert field.input_value() == "x" * 65537
        if playground:
            field.fill(source)
            button.click()
            page.locator("[data-example=py]").click()
            assert preview.get_attribute("data-language") == "python"
            assert preview.text_content() == field.input_value()
            page.locator("[data-example=js]").click()
            assert preview.text_content() == source
            page.locator("#reset-code").click()
            assert preview.text_content() != source
            page.locator("#reset-code").click()
            assert preview.text_content() == source
            page.locator("#highlight").uncheck()
            assert field.is_visible() and button.is_disabled() and preview.is_hidden()
        assert not errors, errors
    finally:
        page.close()
