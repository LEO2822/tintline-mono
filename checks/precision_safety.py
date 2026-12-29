"""Fallback and input integrity checks for the offline parser editor."""


def check_restore(browser, start, errors, wait):
    # Exercise browser restoration both with and without a saved text value.
    init = """addEventListener('DOMContentLoaded', () => {
      document.getElementById('language').value = 'python';
      document.getElementById('palette').value = 'paper';
      document.getElementById('source').value = DRAFT;
    })"""
    for draft, event in [
        ("", "DOMContentLoaded"),
        ('name = "夜"\nprint(name)', "DOMContentLoaded"),
        ("print(915)", "pageshow"),
    ]:
        setup = init.replace("DRAFT", repr(draft)).replace("DOMContentLoaded", event)
        page = start(browser, errors, init=setup)
        try:
            wait(page)
            field = page.locator("#source")
            expected = field.input_value()
            if draft:
                assert expected == draft
            else:
                assert expected.startswith("# ")
            assert page.locator("#result pre").get_attribute("data-palette") == "paper"
            page.select_option("#language", "rust")
            assert (field.input_value() == expected) == bool(draft)
        finally:
            page.close()

    page = start(browser, errors)
    try:
        wait(page)
        page.select_option("#language", "python")
        wait(page)
        page.reload()
        wait(page)
        current = page.locator("#language").input_value()
        sample = page.locator("#source").input_value()
        assert sample.startswith({"javascript": "// ", "python": "# "}[current])
        page.locator("#source").fill("")
        wait(page, "empty")
        page.evaluate("""() => {
          dispatchEvent(new PageTransitionEvent('pagehide', {persisted: true}))
          dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))
        }""")
        page.evaluate("() => new Promise(resolve => setTimeout(resolve, 0))")
        assert not page.locator("#source").input_value()
        page.evaluate("""() => {
          dispatchEvent(new PageTransitionEvent('pagehide', {persisted: true}))
          dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))
          document.getElementById('language').value = 'python'
          document.getElementById('source').value = 'print(415)'
        }""")
        wait(page)
        assert page.locator('[data-token="number"]').text_content() == "415"
    finally:
        page.close()


def delay_confirmation(page):
    # Hold the real download link past the former one-second expiry.
    page.evaluate("""() => {
      document.addEventListener("click", function hold(event) {
        const link = event.target
        if (!(link instanceof HTMLAnchorElement && link.download)) return
        event.preventDefault()
        document.removeEventListener("click", hold)
        const confirm = document.createElement("button")
        confirm.textContent = "Confirm download"
        confirm.disabled = true
        setTimeout(() => { confirm.disabled = false }, 1200)
        confirm.onclick = () => {
          document.body.append(link)
          link.click()
        }
        document.body.append(confirm)
      })
    }""")


def check_edits(page, wait):
    field = page.locator("#source")
    assert page.get_by_role("region", name="Preview").is_visible()
    page.evaluate("window.lastNotice = document.getElementById('notice').firstChild")
    field.fill("const n = 1;")
    wait(page)
    assert page.evaluate(
        "window.lastNotice === document.getElementById('notice').firstChild"
    )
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
        assert (
            page.get_by_role("status").text_content()
            == page.locator("#status").text_content()
        )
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


def check_hidden_preview(page, wait):
    field = page.locator("#source")
    # Switching languages can start a draft for the previous short example.
    # Start empty so each job below belongs to one of the measured pastes.
    field.fill("")
    wait(page, "empty")
    page.select_option("#language", "javascript")
    page.evaluate("""() => {
        window.jobs = []
        const post = Worker.prototype.postMessage
        Worker.prototype.postMessage = function(...args) {
          window.jobs.push(args[0].mode || "preview")
          return post.apply(this, args)
        }
    }""")
    source = "".join(f"let v{i} = {i}; // note\n" for i in range(1000))
    result = page.locator("#result")
    for number in range(10):
        field.fill(source + f"let x = {number};")
        wait(page, "editing")
    page.evaluate("() => new Promise(r => setTimeout(r, 260))")
    assert page.evaluate("window.jobs") == []
    assert "Live color paused" in page.locator("#status").text_content()
    assert result.text_content() == ""
    # Let Firefox finish scrolling to the paste caret before a separate user scroll.
    field.blur()
    page.evaluate(
        "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
    )
    field.evaluate("e => {e.scrollTop = 9000}")
    assert field.evaluate("e => e.scrollTop") == 9000
    page.tap("#preview")
    wait(page)
    assert page.evaluate("window.jobs.length") == 1
    assert result.locator("span").count() == 3002
    assert abs(result.evaluate("e => e.scrollTop") - 9000) <= 1
    result.evaluate("e => {e.scrollTop = 5500}")
    page.tap("#edit")
    assert abs(field.evaluate("e => e.scrollTop") - 5500) <= 1
    field.fill("let latest = 77;")
    wait(page, "editing")
    page.evaluate("dispatchEvent(new Event('beforeprint'))")
    assert result.text_content() == field.input_value()
    assert not result.locator("span").count()
    page.set_viewport_size({"width": 1050, "height": 700})
    wait(page)
    assert (
        page.evaluate(
            "window.jobs.filter(mode=>mode==='preview'||mode==='view').length"
        )
        == 2
    )
    assert result.locator('[data-token="number"]').text_content() == "77"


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
        assert not page.locator("#device").is_visible()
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
            else:
                page.click("#device summary")
                page.click("#check")
                page.locator("#check:enabled").wait_for()
                assert "parser stopped" in page.locator("#report").text_content()
            page.locator("#source").fill("let x = 2;")
            assert page.locator("#source").input_value() == "let x = 2;"
            assert page.locator("#save").is_disabled()
        finally:
            page.close()

    init = """window.goodWorker = Worker;
      window.starts = 0;
      window.Worker = class {
        constructor() { window.starts++; throw new Error('unavailable'); }
      }"""
    page = start(browser, errors, init=init, mobile=True)
    try:
        wait(page, "worker")
        page.tap("#edit")
        live = page.locator("#live")
        assert live.is_visible()
        page.locator("#status", has_text="Turn it on to retry").wait_for()
        assert not live.is_checked()
        field = page.locator("#source")
        for n in range(8):
            field.fill(f"const value = {n};")
        page.evaluate("() => new Promise(r => setTimeout(r, 300))")
        assert page.evaluate("window.starts") == 2
        assert field.input_value() == "const value = 7;"
        assert page.locator("#save").is_disabled()
        page.evaluate("() => { window.Worker = window.goodWorker }")
        page.tap("#preview")
        wait(page)
        page.tap("#edit")
        assert not live.is_checked()
        live.check()
        assert page.locator("#save").is_enabled()
        assert field.input_value() == "const value = 7;"
        assert page.evaluate("""!!(CSS.highlights?.get('tl-keyword')?.size ||
              document.querySelector('#mirror:not([hidden]) [data-token=keyword]'))""")
    finally:
        page.close()
