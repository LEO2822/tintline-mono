"""Fallback and input integrity checks for the offline parser editor."""


def check_edits(page, wait):
    field = page.locator("#source")
    field.fill("const n = 1;")
    wait(page)
    assert field.evaluate("""e => {
      const save = document.querySelector('#save')
      const result = document.querySelector('#result')
      e.dispatchEvent(new CompositionEvent("compositionstart"))
      e.value = 'const name = "旅";'
      e.dispatchEvent(new InputEvent("input", {isComposing: true}))
      return save.disabled && !result.querySelector('span') &&
        result.textContent === e.value
    }""")
    field.evaluate("e => e.dispatchEvent(new CompositionEvent('compositionend'))")
    wait(page)
    assert page.locator('[data-token="string"]').text_content() == '"旅"'
    for text, status in [
        ("", "empty"),
        ("if (", "syntax"),
        ("({" * 9000, "complexity"),
        ("x" * 65_537, "size"),
    ]:
        field.fill(text)
        wait(page, status)
        assert field.input_value() == text
        assert not page.locator("#result span").count()
    text = "".join(f"let val{i} = {i};\n" for i in range(500))
    field.fill(text)
    wait(page)
    assert page.locator("#result span").count() == 1000
    field.evaluate("e => { e.scrollTop = 1600 }")
    page.evaluate("""() => new Promise(resolve => requestAnimationFrame(() =>
      requestAnimationFrame(() => requestAnimationFrame(() => resolve(true)))))""")
    assert page.locator("#result").evaluate("e => e.scrollTop") > 1400
    page.select_option("#language", "rust")
    page.select_option("#language", "typescript")
    field.fill("const latest: string = 'only this';")
    wait(page)
    assert page.locator('[data-token="string"]').text_content() == "'only this'"
    assert page.locator("#result span").count() == 3


def check_no_script(browser, url):
    page = browser.new_page(
        java_script_enabled=False, offline=True, viewport={"width": 350, "height": 710}
    )
    try:
        page.set_default_timeout(5000)
        page.goto(url)
        field = page.get_by_role("textbox", name="Source code")
        field.fill("let x = 2;")
        assert field.input_value() == "let x = 2;"
        assert field.get_attribute("data-language") == "javascript"
        assert not page.locator("#save").is_visible()
        assert not page.locator("#result").is_visible()
    finally:
        page.close()


def check_worker_failure(browser, start, errors, wait):
    for reason, worker in [
        ("worker", "class { constructor(){throw new Error('unavailable')} }"),
        ("time", "class { postMessage(){} terminate(){window.stopped = true} }"),
    ]:
        page = start(browser, errors, init=f"window.Worker = {worker}")
        try:
            wait(page, reason)
            assert (
                page.locator("#result pre").text_content()
                == page.locator("#source").input_value()
            )
            if reason == "time":
                assert page.evaluate("window.stopped")
            page.locator("#source").fill("let x = 2;")
            assert page.locator("#source").input_value() == "let x = 2;"
            assert page.locator("#save").is_disabled()
        finally:
            page.close()
