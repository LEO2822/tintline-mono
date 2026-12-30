"""Exercise the local playground, including the downloadable result."""

import sys
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from itertools import pairwise
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from threading import Thread

from fontTools.ttLib import TTFont
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from checks.touch import check_history, check_touch
from release import SITE
from tintline.base import ROOT

VARIABLE = "TintlineMono-Variable.woff2"


class StaticFiles(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        if self.path == "/?strict":
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; base-uri 'none'; form-action 'none'; "
                "font-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'",
            )
        super().end_headers()


@contextmanager
def website():
    with TemporaryDirectory(dir=ROOT) as folder:
        for source in SITE:
            destination = Path(folder) / source
            destination.parent.mkdir(parents=True, exist_ok=True)
            copyfile(ROOT / source, destination)
        handler = partial(StaticFiles, directory=folder)
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}/"
            finally:
                server.shutdown()
                thread.join()


def check_strict(browser, url):
    """Exercise a static host that rejects inline code and network requests."""
    page = browser.new_page()
    errors = []
    page.on("pageerror", errors.append)
    page.add_init_script("""window.violations = []
        document.addEventListener('securitypolicyviolation', event =>
          violations.push([event.effectiveDirective, event.blockedURI]))""")
    try:
        response = page.goto(url + "?strict")
        assert "default-src 'none'" in response.headers["content-security-policy"]
        source = '/*\n</textarea><img src="missing">\n*/\nlet count = 5;'
        code = page.locator("#code")
        code.fill(source)
        page.locator("#weight").select_option("200")
        page.locator("#palette").select_option("signal")
        page.wait_for_function(
            """()=>{
          const code=document.querySelector('#code')
          const layer=document.querySelector('.tintline-layer')
          const style=layer && getComputedStyle(layer.firstChild)
          return layer?.hidden === false && layer.textContent===code.value &&
            style.fontFamily.includes('Mono VF') && style.fontWeight==='200'
        }""",
            timeout=8000,
        )
        assert code.input_value() == source
        assert not page.locator(".tintline-layer img").count()
        assert page.evaluate("violations") == []
        assert not errors, errors
    finally:
        page.close()


def check_snippets(page):
    for mode in ("live", "box", "block"):
        page.locator(f'.formats input[value="{mode}"]').check()
        page.locator("#copy-snippet").click()
        copied = page.evaluate("window.copied")
        assert "pasted" not in copied
        assert ("tintline-live" in copied) == (mode == "live")
        assert ('data-multiline="on"' in copied) == (mode == "live")
        assert ("<textarea" in copied) == (mode != "block")
        page.evaluate("""() => new Promise(resolve => {
            const frame = document.createElement('iframe');
            frame.onload = () => resolve(true);
            frame.srcdoc = '<!doctype html>' + window.copied;
            document.body.append(frame);
            frame.scrollIntoView();
        })""")
        frame = page.frames[-1]
        field = frame.locator("pre" if mode == "block" else "textarea")
        sample = 'console.log("Hello, world!");'
        assert field.evaluate("e => e.value ?? e.textContent") == sample
        assert field.evaluate(
            "e => getComputedStyle(e).fontFamily.includes('Tintline')"
        )
        assert frame.evaluate("!!window.Tintline") == (mode == "live")
        # The page draws Regular with the variable font. The example uses the static file.
        loaded = frame.evaluate("""async () => {
          document.body.getBoundingClientRect()
          await document.fonts.ready
          return [...document.fonts].filter(face => face.status === 'loaded')
            .map(face => [face.family.replaceAll('"', ''), face.weight])
        }""")
        assert loaded == [["Tintline Mono", "400"]], loaded
        if mode == "live":
            field.fill("/* First\n return 5; */")
            frame.wait_for_function(
                "Tintline.attach(document.querySelector('textarea')).active"
            )
            assert (
                frame.locator(".tintline-layer").text_content() == field.input_value()
            )
        page.locator("iframe").evaluate("e=>e.remove()")


def lens_gap(page):
    """Return the largest distance between a letter and its copy in a slash."""
    return page.evaluate("""() => {
      const [base, ...copies] = [...document.querySelectorAll('#poster pre')]
        .map(e => {
          const range = document.createRange()
          range.selectNodeContents(e)
          return range.getBoundingClientRect()
        })
      return Math.max(...copies.flatMap(b =>
        ['left', 'top', 'right', 'bottom'].map(k => Math.abs(b[k] - base[k]))))
    }""")


def slash_edges(page):
    return page.evaluate("""() => {
      const box = document.querySelector('#poster').getBoundingClientRect()
      return [...document.querySelectorAll('.slash')].map(e => {
        const r = e.getBoundingClientRect()
        return [r.left - box.left + box.height * .2, e.offsetWidth]
      })
    }""")


def wait_for_slashes(page):
    page.wait_for_function("""() =>
      !document.querySelector('#poster').matches('.moving, .held') &&
      document.querySelector('#poster').getAnimations({subtree: true})
        .every(a => a.playState === 'finished')""")


def check_slashes(page):
    """The letters stay in place under every slash, however the slashes move."""
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_function("!document.querySelector('#poster.open')")
    wait_for_slashes(page)
    assert page.get_by_role("heading", level=1).text_content() == "Tintline Mono"
    names = page.locator("#poster pre").all_text_contents()
    assert set(names) == {'Tint()\n"line"\n//Mono'} and len(names) == 4
    assert lens_gap(page) < 0.6
    box = page.locator("#poster").bounding_box()
    y = box["y"] + box["height"] / 2

    def apart():
        edges = slash_edges(page)
        assert edges[0][0] >= -1
        assert edges[2][0] + edges[2][1] <= box["width"] + 1, edges
        assert all(b[0] - a[0] >= a[1] for a, b in pairwise(edges)), edges
        return [left for left, _ in edges]

    before = apart()
    start = before[0] + slash_edges(page)[0][1] / 2
    page.mouse.move(start, y)
    page.mouse.down()
    page.mouse.move(start + box["width"] * 0.2, y, steps=4)
    page.mouse.move(box["width"] * 0.95, y, steps=4)
    # The first slash pushes the other two against the edge and stops.
    pushed = apart()
    assert all(new > old for old, new in zip(before, pushed, strict=True))
    assert lens_gap(page) < 0.6
    page.wait_for_timeout(100)
    page.mouse.up()
    wait_for_slashes(page)
    apart()
    # A tap brings the nearest slash. Nobody has to drag.
    page.mouse.click(box["width"] * 0.1, y)
    wait_for_slashes(page)
    left, width = slash_edges(page)[0]
    assert abs(left + width / 2 - box["width"] * 0.1) < max(4, width), left
    slash = page.get_by_role("slider", name="Mint slash")
    slash.press("End")
    wait_for_slashes(page)
    assert slash.get_attribute("aria-valuenow") == "100"
    slash.press("ArrowLeft")
    wait_for_slashes(page)
    assert int(slash.get_attribute("aria-valuenow")) < 100
    apart()
    assert lens_gap(page) < 0.6
    # The yellow slash fills the poster on the way to the yellow section.
    page.evaluate("scrollTo(0, document.querySelector('#poster').clientHeight * 0.88)")
    page.wait_for_function("""() => {
      const box = document.querySelector('#poster').getBoundingClientRect()
      const r = document.querySelector('.yellow').getBoundingClientRect()
      const lean = box.height * .4
      return r.left + lean <= box.left + 1 && r.right - lean >= box.right - 1
    }""")
    assert lens_gap(page) < 0.6
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_moving_mark(page):
    mover = page.get_by_role("slider", name="Position of the mark")
    text = page.locator("#moved")
    mover.press("Home")
    assert text.text_content() == '//tint("ink", 42)'
    for _ in range(6):
        mover.press("ArrowRight")
    assert text.text_content() == 'tint("//ink", 42)'
    assert mover.get_attribute("aria-valuetext") == text.text_content()
    # The tile sits exactly under the two slashes.
    page.wait_for_function("""() => {
      const range = document.createRange()
      const text = document.querySelector('#moved').firstChild
      range.setStart(text, 6)
      range.setEnd(text, 8)
      const mark = range.getBoundingClientRect()
      const tile = document.querySelector('.mover-slab').getBoundingClientRect()
      return Math.abs(mark.left + mark.right - tile.left - tile.right) < 2.5
    }""")
    page.get_by_role("button", name="Quote").click()
    assert text.text_content() == 'tint(""ink", 42)'
    mover.press("End")
    assert text.text_content() == 'tint("ink", 42)"'
    page.get_by_role("button", name="Slashes").click()


def check_calm(browser, url):
    """Reduced motion keeps every control and drops the movement."""
    context = browser.new_context(
        reduced_motion="reduce", viewport={"width": 390, "height": 760}
    )
    page = context.new_page()
    try:
        page.goto(url)
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.getAnimations().length") == 0
        slash = page.get_by_role("slider", name="Coral slash")
        slash.press("Home")
        assert slash.get_attribute("aria-valuenow") == "0"
        assert not page.locator("#poster.moving").count()
        page.evaluate("scrollTo(0, 300)")
        page.wait_for_timeout(100)
        assert not page.locator("#poster.open").count()
        page.locator("#moved").scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        assert page.locator("#mover").input_value() == "10"
        page.locator("#palette").select_option("clay")
        assert page.evaluate("document.getAnimations().length") == 0
    finally:
        context.close()


def check_one_font(browser, url):
    """A visit downloads one font file, and it draws what the static fonts draw."""
    page = browser.new_page(viewport={"width": 390, "height": 760})
    requests = []
    page.on(
        "request", lambda r: requests.append(r) if r.resource_type == "font" else None
    )
    try:
        page.goto(url)
        page.wait_for_load_state("networkidle")
        assert [r.url.split("/")[-1] for r in requests] == [VARIABLE], requests
        size = (ROOT / "fonts" / VARIABLE).stat().st_size
        assert len(requests[0].response().body()) == size
        for section in page.locator("main > section").all():
            section.scroll_into_view_if_needed()
        for weight in ("700", "300", "400"):
            page.locator("#weight").select_option(weight)
        page.locator("#palette").select_option("auto")
        for scheme in ("dark", "light"):
            page.emulate_media(color_scheme=scheme)
        # A character that is not in the font must not start another download.
        page.locator("#test").fill("\U0001f3a8 \u6f22")
        page.locator("#code").fill('return "\U0001f3a8 \u6f22 cafe\u0301";\n// 0O 1lI')
        page.locator("#sets [data-set=accents]").click()
        page.wait_for_load_state("networkidle")
        page.evaluate("document.fonts.ready")
        assert len(requests) == 1, [r.url for r in requests]

        page.locator("#reset-code").click()
        page.locator("#code").blur()
        # The reset message covers part of the editor for a moment.
        page.wait_for_function("!document.querySelector('#notice').textContent")
        for weight, limit in (("400", 24), ("700", 96)):
            page.locator("#weight").select_option(weight)
            page.wait_for_function(
                "window.Tintline.attach(document.querySelector('#code')).active"
            )
            shots = []
            for family in ("Tintline Mono VF", "Tintline Mono"):
                page.evaluate(
                    """async ([family, weight]) => {
                      await document.fonts.load(`${weight} 16px "${family}"`)
                      for (const e of document.querySelectorAll('.editor .tintline'))
                        e.style.setProperty('font-family', `"${family}"`)
                      await new Promise(done =>
                        requestAnimationFrame(() => requestAnimationFrame(done)))
                    }""",
                    [family, weight],
                )
                shot = page.locator(".editor").screenshot()
                shots.append(Image.open(BytesIO(shot)).convert("L"))
            change = ImageChops.difference(*shots).getextrema()[1]
            assert change <= limit, (browser.version, weight, change)
    finally:
        page.close()


def check_motion(browser, url):
    """Movement ends off the screen, on request and when a person takes over."""
    page = browser.new_page(viewport={"width": 390, "height": 760})
    page.set_default_timeout(8000)
    mover = page.locator("#mover")

    def show_mark():
        page.evaluate("""document.querySelector('.mover-line')
          .scrollIntoView({block: 'center', behavior: 'instant'})""")

    def start_demo():
        page.goto(url)
        show_mark()
        page.wait_for_function("document.querySelector('#mover').value === '14'")

    def value_holds():
        value = mover.input_value()
        page.wait_for_timeout(400)
        assert mover.input_value() == value
        return value

    try:
        start_demo()
        page.wait_for_function("document.querySelector('#mover').value === '10'")
        assert value_holds() == "10"

        # A chip takes the mark where it is. The demonstration does not come back.
        start_demo()
        page.get_by_role("button", name="Quote").click()
        assert int(value_holds()) > 10
        assert page.locator("#moved").text_content().count('"') == 3
        page.evaluate("scrollTo(0, 0)")
        page.wait_for_timeout(100)
        show_mark()
        value_holds()

        start_demo()
        box = mover.bounding_box()
        page.mouse.move(box["x"] + 4, box["y"] + box["height"] / 2)
        page.mouse.down()
        assert value_holds() != "10"
        page.mouse.up()

        # It ends in its first position when the tile leaves the screen.
        start_demo()
        page.evaluate("scrollTo(0, document.body.scrollHeight)")
        page.wait_for_function("document.querySelector('#mover').value === '10'")
        assert value_holds() == "10"

        # Scrolling below the poster changes nothing in it.
        page.evaluate("""() => {
          window.changes = 0
          new MutationObserver(list => changes += list.length)
            .observe(document.querySelector('.poster'), {attributes: true, subtree: true})
        }""")
        for y in (3000, 3400, 5000):
            page.evaluate("y => scrollTo(0, y)", y)
            page.wait_for_timeout(60)
        assert page.evaluate("changes") == 0

        # A throw stops when the poster leaves the screen.
        page.evaluate("scrollTo(0, 0)")
        page.wait_for_function("!document.querySelector('#poster.open')")
        wait_for_slashes(page)
        slash = page.get_by_role("slider", name="Coral slash")
        slash.press("End")
        page.evaluate("scrollTo(0, 3000)")
        page.wait_for_function("!document.querySelector('#poster.moving')")

        # The system setting can change while the page is open.
        start_demo()
        page.emulate_media(reduced_motion="reduce")
        page.wait_for_function("document.querySelector('#mover').value === '10'")
        value_holds()
        page.evaluate("scrollTo(0, 200)")
        page.wait_for_timeout(100)
        assert not page.locator("#poster.open").count()
        assert page.locator("#poster").evaluate("e => e.style.translate") == ""
        assert page.evaluate("document.getAnimations().length") == 0
        before = slash_edges(page)
        page.emulate_media(reduced_motion="no-preference")
        page.evaluate("scrollTo(0, 0)")
        page.wait_for_function("!document.querySelector('#poster.open')")
        assert page.evaluate("""!document.querySelector('#poster')
          .getAnimations({subtree: true}).length""")
        assert all(
            abs(a[0] - b[0]) < 1 for a, b in zip(before, slash_edges(page), strict=True)
        )
        slash.press("End")
        page.emulate_media(reduced_motion="reduce")
        page.wait_for_function("!document.querySelector('#poster.moving')")
        assert lens_gap(page) < 0.6
    finally:
        page.close()


def check_specimen(page):
    toggle = page.get_by_role("switch", name="Punctuation")
    hero = page.locator("#stack")
    marked = hero.text_content()
    assert marked.splitlines() == ["   return", '  "return"', "// return"]
    toggle.click()
    assert toggle.get_attribute("aria-checked") == "false"
    assert hero.text_content().splitlines() == ["   return", "   return ", "   return"]
    assert page.locator(".tag").all_text_contents() == ["Keyword"] * 3
    toggle.press("Space")
    assert toggle.get_attribute("aria-checked") == "true"
    assert hero.text_content() == marked
    assert page.locator(".tag").all_text_contents() == ["Keyword", "String", "Comment"]

    sample = page.get_by_role("textbox", name="Type tester text")
    examples = set()
    for _ in range(8):
        value = sample.input_value()
        assert value not in examples
        examples.add(value)
        assert sample.evaluate("""e => e.scrollLeft === 0 &&
          e.scrollWidth <= e.clientWidth + 1 && !e.list"""), (page.viewport_size, value)
        page.locator("#next-line").click()
    assert sample.input_value() == 'paint("mint")'
    sample.fill("type('Tintline')")
    page.locator("#next-line").click()
    page.locator("#next-line").click()
    page.locator("#restore-line").click()
    assert sample.input_value() == "type('Tintline')"
    assert page.locator("#restore-line").is_hidden()
    page.locator("#test-color").uncheck()
    assert sample.get_attribute("data-highlight") == "off"
    page.locator("#test-color").check()
    assert sample.get_attribute("data-highlight") == "on"
    page.locator('.styles [value="900"]').click()
    assert sample.evaluate("e=>getComputedStyle(e).fontWeight") == "900"
    assert page.locator("#test-weight-value").text_content() == "900 Black"
    page.locator("#test-weight").press("ArrowLeft")
    assert sample.evaluate("e=>getComputedStyle(e).fontWeight") == "899"
    assert page.locator('.styles [aria-pressed="true"]').count() == 0
    size = page.locator("#test-size")
    size.press("Home")
    small = sample.evaluate("e=>parseFloat(getComputedStyle(e).fontSize)")
    size.press("End")
    assert sample.evaluate("e=>parseFloat(getComputedStyle(e).fontSize)") > small
    assert sample.input_value() == "type('Tintline')"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_no_script(browser, url):
    page = browser.new_page(
        java_script_enabled=False, viewport={"width": 360, "height": 800}
    )
    try:
        page.goto(url)
        for selector in (
            "#marks",
            "#sets",
            "#next-line",
            "#test-weight",
            "#test-color",
            "#mover",
            ".palettes",
        ):
            assert page.locator(selector).is_hidden(), selector
        assert page.locator("#stack").is_visible()
        # The slashes, the moved mark and all seven colors are plain markup.
        assert lens_gap(page) < 0.6
        assert page.locator("#moved").text_content() == 'tint("ink"//, 42)'
        assert page.locator(".ledger div:visible").count() == 7
        assert page.locator(".masthead [download]").is_visible()
        assert page.locator("#test").is_editable()
        assert page.locator("#code").is_editable()
    finally:
        page.close()


def check(browser, width, url):
    page = browser.new_page(viewport={"width": width, "height": 850})
    page.set_default_timeout(8000)
    errors = []
    fonts = set()

    def expect_weights(*names):
        loaded = page.evaluate("""async () => {
          document.body.getBoundingClientRect()
          await document.fonts.ready
          return [...document.fonts]
            .filter(face => face.status === 'loaded')
            .map(face => face.family.includes('Mono VF') ? 'Variable' :
              face.weight === '700' ? 'Bold' : 'Regular')
        }""")
        assert set(loaded) == set(names), loaded
        if url.startswith("http"):
            assert fonts == {f"TintlineMono-{name}.woff2" for name in names}, fonts

    def check_spacing():
        assert page.evaluate("""() => {
          const a = document.querySelector('.type-controls').getBoundingClientRect();
          const b = document.querySelector('.switch').getBoundingClientRect();
          return b.left - a.right >= 5 || b.top - a.bottom >= 4;
        }"""), (browser.version, width, page.locator("#weight").input_value())

    page.on(
        "request",
        lambda r: (
            fonts.add(r.url.split("/")[-1])
            if r.resource_type == "font" and r.frame == page.main_frame
            else None
        ),
    )
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on(
        "console", lambda msg: errors.append(msg.text) if msg.type == "error" else None
    )
    page.on(
        "request",
        lambda r: (
            errors.append(r.url)
            if r.url.startswith("http") and not r.url.startswith(url)
            else None
        ),
    )
    page.add_init_script("""Object.defineProperty(navigator, "clipboard", {
      value: { writeText: async text => {
        if (window.denyCopy) throw Error('denied');
        window.copied = text;
      } }
    })""")
    page.goto(url)
    expect_weights("Variable")
    assert not errors, errors
    code = page.locator("#code")
    snippet = page.locator("#snippet")
    assert "data-variable" not in snippet.text_content()
    assert "data-highlight" not in snippet.text_content()
    initial = code.input_value()
    layer = page.locator(".tintline-layer")
    multiline = page.locator("#multiline")
    page.wait_for_function(
        "window.Tintline.attach(document.querySelector('#code')).active"
    )
    assert layer.text_content() == initial
    assert layer.locator('[data-tintline="comment"]').count() == 1
    multiline.uncheck()
    assert layer.is_hidden() and code.input_value() == initial
    multiline.check()
    assert layer.is_visible() and code.input_value() == initial
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    check_spacing()
    for key, label in [
        ("py", "python"),
        ("rs", "rust"),
        ("sql", "sql"),
        ("ts", "c"),
        ("js", "c"),
    ]:
        tab = page.locator(f"[data-example={key}]")
        tab.click()
        assert tab.get_attribute("aria-pressed") == "true"
        assert code.get_attribute("data-comments") == label
        assert (
            f'data-language="{code.get_attribute("data-language")}"'
            in snippet.text_content()
        )
        assert f'data-comments="{label}"' in snippet.text_content()
        assert code.evaluate("el=>el.scrollWidth <= el.clientWidth + 1"), (width, key)
    assert initial == code.input_value()
    for key in ("go", "json", "c", "cpp", "mysql"):
        page.locator("#more").select_option(key)
        assert code.get_attribute("data-language") == key
        assert code.get_attribute("data-comments") == ("sql" if key == "mysql" else "c")
        assert code.evaluate("el=>el.scrollWidth<=el.clientWidth+1"), (width, key)
        page.wait_for_function(
            "document.querySelector('.tintline-layer').textContent===document.querySelector('#code').value"
        )
        assert layer.is_visible()
        if key == "cpp":
            assert "&lt;&lt;" in snippet.text_content()
        if key == "mysql":
            assert layer.locator("[data-tintline]").all_text_contents() == [
                "# Recent orders",
                "`order`",
                "'Lina\\'s Bakery'",
            ]
    page.locator("[data-example=js]").click()
    assert page.locator("#more").input_value() == ""
    assert code.input_value() == initial
    changed = 'return "<b>pasted</b>";\n// café'
    code.fill(changed)
    if width == 1440:
        link = page.get_by_role("link", name="Open the offline editor in a new tab")
        with page.expect_popup() as opened:
            link.press("Enter")
        editor = opened.value
        try:
            editor.wait_for_function(
                "window.Tintline?.attach(document.querySelector('#source')).active"
            )
            assert editor.url == url + "downloads/TintlineMono-live.html"
            assert editor.evaluate("window.opener === null")
            assert "pasted" not in editor.evaluate(
                "Tintline.sourceText(document.querySelector('#source'))"
            )
        finally:
            editor.close()
        assert code.input_value() == changed
    page.locator("[data-example=py]").click()
    page.locator("[data-example=js]").click()
    assert code.input_value() == changed
    if width > 800:
        check_snippets(page)
    page.locator("#reset-code").click()
    assert code.input_value() == initial
    page.locator("#reset-code").click()
    assert code.input_value() == changed
    page.locator("#copy-code").click()
    assert page.evaluate("window.copied") == changed
    assert "pasted" not in snippet.text_content()
    page.evaluate("window.denyCopy = true")
    page.locator("#copy-code").click()
    assert code.evaluate(
        "el=>document.activeElement===el && !el.selectionStart && el.selectionEnd===el.value.length"
    )
    page.evaluate("window.denyCopy = false")
    page.locator("#palette").select_option("auto")
    assert 'data-palette="auto"' in snippet.text_content()
    for scheme, theme in [("dark", "ink"), ("light", "paper")]:
        page.emulate_media(color_scheme=scheme)
        page.wait_for_function(
            f'document.querySelector("#playground").dataset.theme === "{theme}"'
        )
    tiles = page.locator(".palettes")
    tiles.get_by_role("button", name="Clay palette").click()
    assert page.locator("#palette").input_value() == "clay"
    assert code.get_attribute("data-palette") == "clay"
    page.locator("#palette").select_option("lagoon")
    assert code.get_attribute("data-palette") == "lagoon"
    pressed = tiles.locator('[aria-pressed="true"]')
    assert pressed.evaluate_all("e=>e.map(b=>b.value)") == ["lagoon"]
    page.locator("#weight").select_option("700")
    expect_weights("Variable")
    assert code.evaluate("el=>getComputedStyle(el).fontWeight") == "700"
    # The copied HTML still names the static Bold, not the variable font.
    assert "font-weight: 700" in snippet.text_content()
    assert "data-variable" not in snippet.text_content()
    page.locator("#weight").select_option("200")
    expect_weights("Variable")
    assert code.evaluate("el=>getComputedStyle(el).fontWeight") == "200"
    assert code.evaluate("el=>getComputedStyle(el).fontFamily.includes('Mono VF')")
    check_spacing()
    page.locator("#size").press("End")
    assert code.evaluate("el=>getComputedStyle(el).fontSize") == "32px"
    page.locator("#highlight").uncheck()
    assert multiline.is_disabled() and layer.is_hidden()
    assert code.get_attribute("data-highlight") == "off"
    assert code.input_value() == changed
    # One native insertion can dispatch an input event for every paragraph.
    reads = code.evaluate("""el => {
        const saved = Object.getOwnPropertyDescriptor(el, "value")
        let reads = 0
        Object.defineProperty(el, "value", {...saved, get() {
            reads++
            return saved.get.call(el)
        }})
        try {
            el.value = 'row\\n'.repeat(10000) + 'last'
            for (let i = 0; i < 256; i++) el.dispatchEvent(new Event('input'))
            return reads
        } finally {
            Object.defineProperty(el, "value", saved)
        }
    }""")
    assert reads == 0, f"Read the whole input {reads} times during a single event burst"
    code.evaluate("""el => {
        el.scrollTop = el.scrollHeight
    }""")
    page.wait_for_function(
        "document.querySelector('#lines').textContent.includes('10001')"
    )
    assert code.evaluate("""el => {
        const lines = document.querySelector('#lines')
        return lines.scrollWidth <= lines.clientWidth + 1 &&
          lines.textContent.split('\\n').length < 30 &&
          Math.abs(lines.getBoundingClientRect().bottom - el.getBoundingClientRect().bottom) < 2
    }"""), (browser.version, width)
    check_slashes(page)
    check_moving_mark(page)
    check_specimen(page)
    displayed = []
    for key in ["accents", "cyrillic", "symbols", "boxes", "latin"]:
        button = page.locator(f"#sets [data-set={key}]")
        button.click()
        assert button.get_attribute("aria-pressed") == "true"
        alphabet = page.locator(".alphabet")
        assert alphabet.get_attribute("data-set") == key
        displayed.extend(
            alphabet.locator("button").evaluate_all("bs=>bs.map(b=>b.value)")
        )
        assert alphabet.evaluate("el=>el.scrollWidth <= el.clientWidth + 1"), (
            width,
            key,
        )
    with TTFont(ROOT / "fonts/TintlineMono-Regular.ttf") as font:
        visible = {
            chr(n) for n in font.getBestCmap() if n != 32 and chr(n).isprintable()
        }
    assert sorted(displayed) == sorted(visible)
    alphabet.locator('[value="A"]').click()
    alphabet.locator('[value="B"]').hover()
    assert page.locator("#specimen").text_content() == "A"
    page.locator("#copy-glyph").click()
    assert page.evaluate("window.copied") == "A"
    alphabet.locator('[value="A"]').press("ArrowRight")
    assert page.locator("#codepoint").text_content() == "U+0042"
    assert page.locator("#entity").text_content() == "&#x42;"
    assert alphabet.locator('[tabindex="0"]').count() == 1
    page.locator("#proof-weight").press("End")
    assert (
        page.locator(".specimen").evaluate("el=>getComputedStyle(el).fontWeight")
        == "900"
    )
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.locator("#copy-snippet").click()
    copied = page.evaluate("window.copied")
    assert copied == snippet.text_content()
    for setting in (
        "data-variable",
        'data-palette="lagoon"',
        'data-highlight="off"',
        "font-weight: 200",
        "font-size: 32px",
    ):
        assert setting in copied
    expect_weights("Variable")
    page.evaluate("window.denyCopy = true")
    page.locator("#sets [data-set=accents]").click()
    accent = page.locator(".alphabet button").filter(has_text="◌").first
    accent.click()
    page.locator("#copy-glyph").click()
    assert page.evaluate("getSelection().toString()") == accent.get_attribute("value")
    page.locator("#copy-snippet").click()
    assert page.evaluate("getSelection().toString()") == copied
    if width > 800:
        with page.expect_download() as event:
            page.locator(".masthead [download]").click()
        assert (
            event.value.path().read_bytes()
            == (ROOT / "downloads/TintlineMono.zip").read_bytes()
        )
    assert not errors, errors
    page.close()


def main(names):
    with website() as url, sync_playwright() as pw:
        for engine in (getattr(pw, name) for name in names):
            browser = engine.launch()
            try:
                check_strict(browser, url)
                check_no_script(browser, url)
                check_calm(browser, url)
                check_one_font(browser, url)
                check_motion(browser, url)
                check_touch(browser, ROOT / "index.html", playground=True)
                check_history(browser, ROOT)
                for width in (1440, 768, 390, 320):
                    check(
                        browser,
                        width,
                        url if width > 800 else (ROOT / "index.html").as_uri(),
                    )
                    print(f"{engine.name} {width}px passed", flush=True)
            finally:
                browser.close()


if __name__ == "__main__":
    main(sys.argv[1:] or ("chromium", "firefox", "webkit"))
