"""Check the optional live bundle from local files, without a network connection."""

from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from checks.live_pixels import check_alignment, check_palettes
from checks.live_safety import (
    check_edits,
    check_failures,
    check_lifetime,
    check_limits,
    check_writes,
)
from checks.touch import check_native_input, check_touch
from tintline.base import ROOT

HTML = """<!doctype html><meta charset=utf-8>
<link rel="stylesheet" href="../tintline.css">
<link rel="stylesheet" href="../tintline-live.css">
<script src="../tintline-live.js" defer></script>
<style>
body{margin:0}textarea{display:block;margin:0;padding:8px 12px;border:2px solid gray;
font:20px/32px monospace;width:540px;height:224px;resize:none;outline:none;tab-size:4}
</style>
<form><div class="tintline-live">
<textarea class="tintline" data-palette="ink" data-language="javascript" data-comments="c"
  wrap="off" spellcheck="false" name="source" aria-label="Source">/* note
return 42;
*/ return 42;
const s = §start
return 42;
end§;</textarea></div></form>""".replace("§", chr(96))


def setup(page, url):
    page.set_default_timeout(6000)
    page.goto(url)
    page.evaluate("""async()=>{
      window.field=document.querySelector('#source,textarea')
      await document.fonts.ready
      window.ctrl=Tintline.attach(field)
      window.ink=()=>field.previousElementSibling?.firstElementChild
    }""")


def check_editor(page):
    page.wait_for_function("ctrl.active")
    assert page.evaluate("""() => {
      const layer=ink().parentElement
      return ctrl===Tintline.attach(field) && layer.inert && !layer.translate &&
        layer.getAttribute('aria-hidden')==='true' &&
        getComputedStyle(layer).pointerEvents==='none' &&
        new FormData(field.form).get('source')===ink().textContent &&
        ink().children.length===2
    }""")
    field = page.get_by_role("textbox", name="Source")
    original = field.input_value()
    field.focus()
    field.evaluate("e=>e.setSelectionRange(e.textLength,e.textLength)")
    field.press("Enter")
    page.keyboard.insert_text("/*\nhello\n*/")
    page.wait_for_function("ctrl.active && ink().textContent===field.value")
    assert field.input_value().endswith("/*\nhello\n*/")
    field.press("ControlOrMeta+z")
    page.wait_for_function(
        "!field.value.endsWith('hello\\n*/') && ink().textContent===field.value"
    )
    field.fill("/*\n<img src=x onerror=alert(1)>\n*/ return;")
    page.wait_for_function("ink().textContent===field.value")
    assert not page.locator("img").count()
    page.evaluate("field.dispatchEvent(new Event('compositionstart'))")
    assert page.evaluate(
        "!ctrl.active && getComputedStyle(field).color==='rgb(238, 237, 241)'"
    )
    page.evaluate("field.dispatchEvent(new Event('compositionend'))")
    page.wait_for_function("ctrl.active")
    page.evaluate("field.form.reset()")
    page.wait_for_function("ink().textContent===field.defaultValue")
    assert field.input_value() == original
    assert page.evaluate(r"""()=>{
      field.value='/*\nfirst\n*/'; field.setRangeText("new",3,8)
      field.setSelectionRange(2,5)
      return ctrl.refresh() && ink().textContent===field.value && field.selectionStart===2 && field.selectionEnd===5
    }""")
    assert page.evaluate("""()=>{
      const saved=field.value
      ctrl.destroy();ctrl.destroy()
      return !ctrl.active && !ctrl.refresh() && !ink() && field.value===saved &&
        getComputedStyle(field).color==='rgb(238, 237, 241)'
    }""")


def check_preview(page):
    assert page.evaluate(r"""()=>{
      const source="/*\n</pre><img onerror=alert(1)>\n*/\nconst s = `ab\ncd`;\n"
      const fragment=Tintline.preview(source, "javascript")
      if(!(fragment instanceof DocumentFragment) || fragment.textContent!==source ||
         fragment.querySelector("img") || fragment.querySelectorAll("span").length!==2 ||
         fragment.querySelector('[data-tintline="string"]').textContent!=="`ab\ncd`") return false
      const dense='"é" '.repeat(1000)
      const large="a".repeat(65536)
      return Tintline.preview(large,"go").textContent===large &&
        Tintline.preview(large+"a","go")===null &&
        Tintline.preview(dense,"javascript").textContent===dense &&
        Tintline.preview(dense+'"é"',"javascript")===null &&
        Tintline.preview("","c").textContent==="" &&
        Tintline.preview("/* שלום\nالعربية */","c").firstChild.dataset.tintline==="comment"
    }""")


def check_font_failure(browser, path):
    # Start with an unreadable font and restore the real stylesheet later.
    (path / "missing").mkdir(exist_ok=True)
    (path / "missing" / "TintlineMono-Regular.woff2").write_bytes(b"invalid font")
    (path / "failed.css").write_text(
        (ROOT / "tintline.css").read_text().replace("./fonts/", "./missing/")
    )
    fixture = path / "failed.html"
    fixture.write_text(HTML.replace("../tintline.css", "failed.css"))
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", errors.append)
    try:
        setup(page, fixture.as_uri())
        assert page.evaluate("""async()=>{
          const failed = await document.fonts.load('20px "Tintline Mono"').then(()=>false,()=>true)
          return failed && !ctrl.refresh() && getComputedStyle(field).color==="rgb(238, 237, 241)"
        }""")
        page.evaluate("""document.querySelector("link").href="../tintline.css" """)
        page.wait_for_function("ctrl.active && ink().textContent===field.value")
        assert not errors, errors
    finally:
        page.close()


def check_offline(browser, file):
    page = browser.new_page(offline=True, viewport={"width": 390, "height": 800})
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", errors.append)
    page.on(
        "request",
        lambda req: errors.append(req.url) if req.url.startswith("http") else None,
    )
    setup(page, file.as_uri())
    page.wait_for_function("ctrl.active")
    assert page.evaluate(
        "document.body.scrollWidth<=innerWidth && field.scrollWidth<=field.clientWidth+1"
    )
    assert page.locator(".extra").is_visible()
    field = page.get_by_role("textbox", name="Source")
    text = 'value = """First\nreturn "text"\nlast"""'
    field.fill(text)
    page.locator("#language").select_option("python")
    page.locator("#theme").select_option("paper")
    page.wait_for_function(
        "ctrl.active && ink().dataset.palette==='paper' && ink().dataset.comments==='python'"
    )
    assert page.locator('[data-tintline="string"]').text_content() == text[8:]
    page.locator("#multi").uncheck()
    page.wait_for_function("!ctrl.active")
    assert page.evaluate("Tintline.sourceText(field)") == text
    assert page.locator(".base").is_visible()
    page.locator("#language").select_option("mysql")
    text = "SELECT 'it\\'s ok', `order`, n--1; # 'ignored'\nSELECT 42;"
    field.fill(text)
    page.locator("#multi").check()
    page.wait_for_function(
        "ctrl.active && ink().dataset.language==='mysql' && ink().textContent===Tintline.sourceText(field)"
    )
    assert page.locator("[data-tintline]").all_text_contents() == [
        "'it\\'s ok'",
        "`order`",
        "-",
        "# 'ignored'",
    ]
    assert page.evaluate("""() => {
        const token = ink().querySelector('[data-tintline="plain"]')
        return getComputedStyle(token).fontFeatureSettings.includes('calt')
          && !getComputedStyle(token).fontFeatureSettings.includes('ss03')
          && getComputedStyle(ink()).fontFeatureSettings.includes('ss03')
    }""")
    assert not errors, errors
    page.close()


def main():
    with TemporaryDirectory(dir=ROOT) as path, sync_playwright() as pw:
        fixture = Path(path) / "live.html"
        fixture.write_text(HTML)
        for engine in (pw.chromium, pw.firefox, pw.webkit):
            browser = engine.launch()
            try:
                check_font_failure(browser, Path(path))
                check_touch(browser, ROOT / "downloads/TintlineMono-live.html")
                touch = browser.new_page(offline=True, has_touch=True)
                try:
                    setup(touch, fixture.as_uri())
                    check_native_input(touch)
                finally:
                    touch.close()
                check_offline(browser, ROOT / "live.html")
                check_offline(browser, ROOT / "downloads/TintlineMono-live.html")
                page = browser.new_page(offline=True)
                errors = []
                page.on("pageerror", errors.append)
                setup(page, fixture.as_uri())
                check_preview(page)
                check_writes(page)
                check_palettes(page)
                check_alignment(page)
                check_failures(page)
                check_limits(page)
                check_edits(page)
                check_editor(page)
                check_lifetime(page)
                assert not errors, errors
                page.close()
                print(engine.name, "live editing passed", flush=True)
            finally:
                browser.close()


if __name__ == "__main__":
    main()
