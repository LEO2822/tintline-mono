"""Check live touch editing and the read-only preview in the same native field."""

from io import BytesIO

from PIL import Image

from checks.web_fonts import contains
from tintline.color import PALETTES, Role

SAMPLE = """/* one
return "blue";
*/
function x() {
return "blue";
}
const s = `one
return "blue";
end`;"""


def check_rows(field, palette=2):
    """The same return statement needs three distinct colors."""
    top, line = field.evaluate("""e=>{
      const s=getComputedStyle(e)
      return [e.clientTop+parseFloat(s.paddingTop)-e.scrollTop,parseFloat(s.lineHeight)]
    }""")
    image = Image.open(BytesIO(field.screenshot())).convert("RGB")
    colors = PALETTES[palette][2].split()
    for row, expected in [
        (1, {Role.COMMENT}),
        (4, {Role.KEYWORD, Role.STRING}),
        (7, {Role.STRING}),
    ]:
        y = round(top + row * line)
        strip = image.crop((0, y, image.width, round(y + line)))
        found = {role for role in Role if contains(strip, colors[role])}
        assert found == expected, (row, expected, found, top, line, image.size)


def check_native_input(page):
    field = page.get_by_role("textbox", name="Source")
    assert page.evaluate("!ctrl.refresh() && matchMedia('(pointer:coarse)').matches")
    page.evaluate("field.dataset.multiline='on'")
    page.wait_for_function("ctrl.active")
    field.fill("/*\nword\n*/\nconst price = 42;")
    field.evaluate("e=>e.setSelectionRange(3,7)")
    if page.context.browser.browser_type.name == "chromium":
        driver = page.context.new_cdp_session(page)
        try:
            for word in ["n", "にほん", "日本語"]:
                driver.send(
                    "Input.imeSetComposition",
                    {
                        "text": word,
                        "selectionStart": len(word),
                        "selectionEnd": len(word),
                    },
                )
                page.wait_for_function("ctrl.active && ink().textContent===field.value")
                assert field.input_value() == f"/*\n{word}\n*/\nconst price = 42;"
                assert field.evaluate(
                    "e=>e.selectionStart===e.selectionEnd && document.activeElement===e"
                )
            driver.send("Input.insertText", {"text": "日本語"})
            field.press("ControlOrMeta+z")
            assert field.input_value() == "/*\nword\n*/\nconst price = 42;"
        finally:
            driver.detach()
    else:
        page.evaluate("field.dispatchEvent(new Event('compositionstart'))")
        page.keyboard.insert_text("日本語")
        page.wait_for_function("ctrl.active && ink().textContent===field.value")
        page.evaluate("field.dispatchEvent(new Event('compositionend'))")
        assert field.input_value() == "/*\n日本語\n*/\nconst price = 42;"
    assert page.evaluate("new FormData(field.form).get('source')===field.value")
    field.fill("/*\n" + ("x" * 80 + "\n") * 150 + "*/")
    # Firefox can finish scrolling to the insertion caret after the paste.
    # Let that native scroll settle before starting a separate swipe.
    field.blur()
    page.wait_for_function("ctrl.active && ink().textContent.includes('xxxxx')")
    page.evaluate(
        "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
    )
    assert page.evaluate("""()=>{
      if(!ctrl.refresh())return false
      field.dispatchEvent(new Event("touchmove"))
      field.scrollTop=2400
      field.scrollLeft=200
      return !ctrl.active && getComputedStyle(field).color!=="rgba(0, 0, 0, 0)"
    }""")
    page.wait_for_function("""()=>{
      const first=Math.max(0, Math.floor(field.scrollTop/32)-3)
      return ctrl.active && parseFloat(ink().style.left)===12-field.scrollLeft &&
        parseFloat(ink().style.top)===8+first*32-field.scrollTop
    }""")
    assert page.evaluate("""()=>{
      if (field.scrollTop!==2400 || field.scrollLeft!==200) return false
      field.value="/*\\n"+"row\\n".repeat(16400)+"*/"
      if(ctrl.refresh() || field.textLength<=65536) return false
      field.form.reset()
      return ctrl.refresh()
    }""")
    page.evaluate("field.dispatchEvent(new Event('touchmove'));ctrl.destroy()")
    page.wait_for_timeout(180)
    assert page.evaluate("!ctrl.active && !ink() && field.value===field.defaultValue")


def check_history(browser, root):
    draft = "// Draft 219\nfn add() -> u32 { 47 }"
    for file in (
        "index.html",
        "downloads/TintlineMono-live.html",
        "downloads/TintlineMono-precision.html",
        "downloads/TintlineMono-demo.html",
    ):
        page = browser.new_page(
            offline=True, has_touch=True, viewport={"width": 390, "height": 844}
        )
        try:
            page.set_default_timeout(6000)
            page.goto((root / file).as_uri())
            if "precision" in file:
                page.locator("#status[data-state=ready]").wait_for()
                page.tap("#edit")
            field = page.locator("textarea")
            field.fill(draft)
            language = page.locator("#language")
            if language.count():
                language.select_option("rust")
            page.goto((root / "example.html").as_uri())
            page.go_back()
            page.evaluate(
                "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
            )
            assert field.input_value() == draft, file
            if language.count():
                assert language.input_value() == "rust", file
            if "live" in file:
                assert field.get_attribute("data-language") == "rust"
        finally:
            page.close()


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
        multi = page.locator("#multiline" if playground else "#multi")
        assert multi.is_visible() and multi.is_checked()
        assert field.evaluate("e=>Tintline.attach(e).refresh()")
        assert field.evaluate("""e=>{
          const text=getComputedStyle(e)
          const layer=getComputedStyle(e.previousElementSibling.firstElementChild)
          return ["font-size","line-height","-webkit-text-size-adjust","text-size-adjust"].every(
             key=>text.getPropertyValue(key)===layer.getPropertyValue(key))
        }""")
        multi.uncheck()
        assert not field.evaluate("e=>Tintline.attach(e).refresh()")
        multi.check()
        field.fill(SAMPLE)
        field.evaluate("e=>{e.setSelectionRange(0,0);e.scrollTop=e.scrollLeft=0}")
        page.wait_for_function(
            "Tintline.attach(document.querySelector('textarea')).refresh()"
        )
        check_rows(field)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert field.evaluate("e=>document.activeElement===e")
        assert page.get_by_role("textbox").count() == (2 if playground else 1)
        if playground:
            assert page.get_by_role("textbox", name="Type tester text").count() == 1
        source = "/* comment\nreturn 42;\n*/\nconst n = `one\nreturn 42;\nthree`;\n<img src=x>\n"
        field.fill(source)
        page.wait_for_function("""()=>{
          const e=document.querySelector('textarea')
          return Tintline.attach(e).active && e.previousElementSibling.textContent===e.value
        }""")
        field.evaluate("e=>e.setSelectionRange(3,10)")
        button.click()
        assert preview.is_visible() and field.is_hidden()
        assert multi.is_disabled()
        page.wait_for_function(
            "!Tintline.attach(document.querySelector('textarea')).active"
        )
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
        assert multi.is_enabled()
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
        assert not field.evaluate("e=>Tintline.attach(e).refresh()")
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
        # Simulate a browser that restores form values without sending input events.
        page.evaluate("""() => {
          dispatchEvent(new PageTransitionEvent("pageshow", {persisted:true}))
          document.querySelector("textarea").value="/* restored */"
          document.querySelector("#palette, #theme").value="lagoon"
          const language=document.querySelector("#language")
          if(language)language.value="rust"
        }""")
        page.wait_for_function(
            "document.querySelector('textarea').dataset.palette==='lagoon'"
        )
        assert field.input_value() == "/* restored */"
        if not playground:
            assert field.get_attribute("data-language") == "rust"
        assert not errors, errors
    finally:
        page.close()
