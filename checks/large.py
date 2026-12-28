"""Check the fast editing surface and incremental scans with real browser input."""

from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from checks.live import HTML, setup
from checks.live_pixels import check_palettes, frame, row_boxes
from checks.paste import FAST_HTML, headless_shell, paste
from tintline.base import ROOT


def check_controls(browser, root, chromium):
    """Fast paste must preserve native controls with form or label behavior."""
    sample = FAST_HTML[FAST_HTML.index('<div class="tintline-live"') :]
    controls = []
    for n, attr in enumerate(
        (
            "disabled",
            "readonly",
            "placeholder=sample",
            "name=code",
            "form=future",
            "required",
            "maxlength=100",
            "minlength=1",
            "autofocus",
            "contenteditable=false",
        )
    ):
        controls.append(sample.replace('id="source"', f'id="field{n}" {attr}'))
    controls.extend(
        [
            sample.replace('id="source" data-fast-paste', 'id="regular"'),
            sample.replace('id="source"', 'id="wrapped"').replace(
                'wrap="off"', 'wrap="soft"'
            ),
            '<label for="labelled">Label</label>'
            + sample.replace('id="source"', 'id="labelled"'),
            "<fieldset disabled>"
            + sample.replace('id="source"', 'id="inherited"')
            + "</fieldset>",
            "<form>" + sample.replace('id="source"', 'id="inForm"') + "</form>",
            sample.replace('id="source"', 'id="changed"')
            + '<script>document.getElementById("changed").value="draft"</script>',
        ]
    )
    path = root / "controls.html"
    path.write_text(FAST_HTML + "".join(controls))
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", errors.append)
    try:
        page.goto(path.as_uri())
        assert page.locator("textarea:not(#source)").count() == len(controls)
        assert page.locator("#changed").input_value() == "draft"
        assert page.evaluate("labelled.labels[0].control===labelled")
        assert page.locator("#inherited").is_disabled()
        assert page.locator("pre#source").count() == int(chromium)
        assert (
            page.evaluate("""() => {
          const el = document.createElement('pre')
          el.contentEditable = 'plaintext-only'
          el.textContent = 'text'
          try {
            const instance = Tintline.attach(el)
            const protectedText = !el.translate && el.getAttribute("writingsuggestions")==="false"
            instance.destroy()
            return protectedText && Tintline.sourceText(el) === 'text'
          } catch (e) {
            if (!(e instanceof TypeError) || Tintline.sourceText(el) !== null) throw e
            return false
          }
        }""")
            == chromium
        )
        assert not errors, errors
    finally:
        page.close()


def check_page_copy_and_drag(page):
    page.evaluate("""()=>{
      document.body.prepend(document.createTextNode('intro'))
      document.body.append(document.createTextNode('outro'))
      getSelection().selectAllChildren(document.body)
    }""")
    page.keyboard.press("ControlOrMeta+c")
    color = page.evaluate("""async()=>{
        const [item] = await navigator.clipboard.read()
        const html = await (await item.getType("text/html")).text()
        const doc = new DOMParser().parseFromString(html,"text/html")
        return doc.querySelector("pre#source").style.color
    }""")
    assert color and color not in ("rgba(0, 0, 0, 0)", "transparent"), color
    page.wait_for_function("ctrl.active")
    x, y, selected = page.evaluate("""()=>{
      field.focus()
      const range = document.createRange()
      range.setStart(field.firstChild, 0)
      range.setEnd(field.firstChild, 7)
      const s = getSelection()
      s.removeAllRanges()
      s.addRange(range)
      field.addEventListener("dragstart", e=>{
        window.dragged = [e.isTrusted, e.dataTransfer.types, e.dataTransfer.getData("text/plain")]
        e.preventDefault()
      }, {once: true})
      const {x,y,width,height} = range.getBoundingClientRect()
      return [x+width/2, y+height/2, s.toString()]
    }""")
    page.mouse.move(x, y)
    page.mouse.down()
    try:
        # Hold the selection before moving. On macOS a quick move selects new text.
        page.wait_for_timeout(300)
        page.mouse.move(x + 100, y + 80, steps=5)
    finally:
        page.mouse.up()
    assert page.evaluate("window.dragged") == [True, ["text/plain"], selected]


def check_clipboard(browser, file):
    page = browser.new_page(permissions=["clipboard-write", "clipboard-read"])
    errors = []
    page.on("pageerror", errors.append)
    try:
        setup(page, file.as_uri())
        page.wait_for_function("ctrl.active")
        assert page.evaluate("field.nodeName === 'PRE' && field.isContentEditable")
        assert page.get_by_role("textbox", name="Source").count() == 1
        check_page_copy_and_drag(page)
        page.evaluate("field.focus()")
        for source in [
            "/*\nif (true) 42\n*/",
            "/*\n\nlast\n*/\n",
            "\n\nA\nB\n\n\n",
            "\n",
            " \tword\t \n  \n",
            "/*\nline\u00a0one\n*/\n",
            "'🪐' 日本 e\u0301\n\t/* 🦀\ntext\n*/\n",
            "/*\n</pre><img src=x>\n*/",
        ]:
            page.keyboard.press("ControlOrMeta+a")
            before = page.evaluate("Tintline.sourceText(field)")
            page.evaluate("text=>navigator.clipboard.writeText(text)", source)
            page.keyboard.press("ControlOrMeta+v")
            actual = page.evaluate("Tintline.sourceText(field)")
            assert actual == source, (source, actual)
            assert not page.locator("img").count()
            page.keyboard.press("ControlOrMeta+z")
            assert page.evaluate("Tintline.sourceText(field)") == before
            page.keyboard.press("ControlOrMeta+Shift+z")
            assert page.evaluate("Tintline.sourceText(field)") == source
            page.keyboard.press("ControlOrMeta+a")
            page.keyboard.press("ControlOrMeta+c")
            copied = page.evaluate("navigator.clipboard.readText()")
            assert copied == source, (source, copied)
            assert page.evaluate(
                "async () => (await navigator.clipboard.read()).every(item => item.types.join()==='text/plain')"
            )
            page.keyboard.press("ControlOrMeta+x")
            assert page.evaluate("Tintline.sourceText(field)") == ""
            assert page.evaluate("navigator.clipboard.readText()") == source
            page.keyboard.press("ControlOrMeta+z")
            assert page.evaluate("Tintline.sourceText(field)") == source
        assert page.evaluate(
            "!field.translate && field.getAttribute('writingsuggestions')==='false'"
        )
        check_insertions(page)
        page.keyboard.press("ControlOrMeta+a")
        expected = ""
        for key, added in [
            ("a", "a"),
            ("Enter", "\n"),
            ("Enter", "\n"),
            ("b", "b"),
            ("Shift+Enter", "\n"),
            ("c", "c"),
        ]:
            page.keyboard.press(key)
            expected += added
            assert page.evaluate("Tintline.sourceText(field)") == expected
        page.keyboard.press("Backspace")
        assert page.evaluate("Tintline.sourceText(field)") == expected[:-1]
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.insert_text("/*\nhi\n*/")
        page.wait_for_function(
            "ctrl.active && ink().textContent===Tintline.sourceText(field)"
        )
        page.evaluate("field.dispatchEvent(new Event('compositionstart'))")
        assert page.evaluate(
            "!ctrl.active && getComputedStyle(field).color!=='rgba(0, 0, 0, 0)'"
        )
        page.evaluate("field.dispatchEvent(new Event('compositionend'))")
        page.wait_for_function("ctrl.active")
        page.evaluate("field.append(document.createElement('b'))")
        page.wait_for_function("!ctrl.active && Tintline.sourceText(field)===null")
        page.evaluate("field.lastChild.remove()")
        page.wait_for_function("ctrl.active")
        assert not errors, errors
    finally:
        page.close()


def check_insertions(page):
    original = "/*\nabc\ndef\n*/"
    for offset in (3, 5, 6):
        for pasted in ("X\n", "\nX", "α\r\nβ"):
            page.evaluate(
                """async ([text, at, inserted])=>{
              field.textContent=text
              getSelection().collapse(field.firstChild,at)
              await navigator.clipboard.writeText(inserted)
            }""",
                [original, offset, pasted],
            )
            page.keyboard.press("ControlOrMeta+v")
            text = original[:offset] + pasted.replace("\r\n", "\n") + original[offset:]
            assert page.evaluate("Tintline.sourceText(field)") == text
            page.keyboard.press("ControlOrMeta+z")
            assert page.evaluate("Tintline.sourceText(field)") == original
    page.evaluate("getSelection().collapse(field.firstChild, 5)")
    session = page.context.new_cdp_session(page)
    try:
        session.send(
            "Input.imeSetComposition",
            {"text": "かな", "selectionStart": 2, "selectionEnd": 2},
        )
        assert page.evaluate(
            "!ctrl.active && Tintline.sourceText(field).includes('abかなc')"
        )
        session.send("Input.insertText", {"text": "仮名"})
        page.wait_for_function("ctrl.active && ink().textContent.includes('ab仮名c')")
        page.keyboard.press("ControlOrMeta+z")
        assert page.evaluate("Tintline.sourceText(field)") == original
    finally:
        session.detach()


def check_alignment(browser, file):
    page = browser.new_page(
        offline=True, permissions=["clipboard-write", "clipboard-read"]
    )
    try:
        setup(page, file.as_uri())
        page.wait_for_function("ctrl.active")
        check_palettes(page)
        for mode, row in (
            ("short", 0),
            ("short", 18194),
            ("short", 24990),
            ("trailing", 10000),
            ("clipboard", 10000),
        ):
            trailing = mode != "short"
            source = "/*\n" + "MWxyz hello\nab\n" * (4999 if trailing else 12499) + "*/"
            if trailing:
                source += "\n"
            if mode == "clipboard":
                page.evaluate(
                    """text=>{
                  field.textContent='a'
                  field.focus()
                  getSelection().selectAllChildren(field)
                  return navigator.clipboard.writeText(text)
                }""",
                    source,
                )
                page.keyboard.press("ControlOrMeta+v")
            else:
                page.evaluate("text=>field.textContent=text", source)
            assert page.evaluate("Tintline.sourceText(field)") == source
            page.evaluate(
                """row=>{
              field.scrollTop=32*row
              delete field.dataset.multiline
            }""",
                row,
            )
            page.wait_for_function("ctrl.active && ink().textContent.includes('MWxyz')")
            active = row_boxes(frame(page))
            page.evaluate("field.dataset.multiline='off';ctrl.refresh()")
            native = row_boxes(frame(page))
            for a, b in zip(active, native, strict=True):
                assert (
                    a and b and max(abs(x - y) for x, y in zip(a, b, strict=True)) <= 1
                ), (mode, row, a, b)
            if mode == "clipboard":
                page.keyboard.press("k")
                assert page.evaluate("Tintline.sourceText(field)") == source + "k"
    finally:
        page.close()


def check_pending(browser, file):
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", errors.append)
    try:
        setup(page, file.as_uri())
        page.wait_for_function("ctrl.active")
        assert page.evaluate("field instanceof HTMLTextAreaElement")
        assert page.evaluate(r"""async()=>{
          const frame=()=>new Promise(requestAnimationFrame)
          const source="let n = j / 2;\n".repeat(7500)
          for(let i=0;i<8;i++){
            field.value=source+"/*\ngeneration "+i+"\n*/"
            field.scrollTop=field.scrollHeight
            await frame()
            if(ctrl.active&&!field.value.endsWith(ink().textContent))return false
          }
          field.dataset.language="python"
          field.value=source+"'''top\nfinal choice\n'''"
          field.scrollTop=field.scrollHeight
          return true
        }""")
        page.wait_for_function("""ctrl.active && ink().dataset.language==='python' &&
            ink().lastElementChild?.dataset.tintline==='string' &&
            field.value.endsWith(ink().textContent) && ink().textContent.includes('final choice')""")
        page.evaluate(r"""()=>{
          field.value="/*\nx\n*/\n"+"let n = j / 2;\n".repeat(7000)
          field.dataset.language="javascript"
          ctrl.refresh()
          ctrl.destroy()
        }""")
        frame(page)
        assert page.evaluate(
            "!ctrl.active && !document.querySelector('.tintline-layer')"
        )
        assert not errors, errors
    finally:
        page.close()


def main():
    with TemporaryDirectory(dir=ROOT) as directory, sync_playwright() as pw:
        root = Path(directory)
        fast = root / "fast.html"
        normal = root / "normal.html"
        fast.write_text(FAST_HTML)
        normal.write_text(HTML.replace("tintline-live.js", "tintline-editor.js"))
        for engine in [pw.chromium, pw.firefox, pw.webkit]:
            browser = engine.launch(
                executable_path=headless_shell() if engine.name == "chromium" else None
            )
            try:
                check_controls(browser, root, engine.name == "chromium")
                if engine.name == "chromium":
                    check_clipboard(browser, fast)
                    check_clipboard(browser, ROOT / "downloads/TintlineMono-live.html")
                    check_alignment(browser, fast)
                    paste(browser, fast.as_uri(), "fast", 10000)
                check_pending(browser, normal)
                print(f"{engine.name} large editor passed", flush=True)
            finally:
                browser.close()


if __name__ == "__main__":
    main()
