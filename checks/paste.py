"""Time a trusted paste, undo and redo in an isolated Chromium headless shell."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from checks.live import HTML, setup
from tintline.base import ROOT


def headless_shell():
    # Restrict clipboard tests to the dedicated shell with an in-memory clipboard.
    root = Path(os.environ["PLAYWRIGHT_BROWSERS_PATH"])
    binaries = [
        path
        for path in root.glob("chromium_headless_shell-*/*/*")
        if path.is_file() and path.stem in {"chrome-headless-shell", "headless_shell"}
    ]
    if len(binaries) != 1:
        raise RuntimeError(
            "Expected one Playwright chromium-headless-shell installation"
        )
    return str(binaries[0])


def paste(browser, url, mode, lines):
    page = browser.new_page(permissions=["clipboard-write", "clipboard-read"])
    errors = []
    page.on("pageerror", errors.append)
    try:
        setup(page, url)
        page.wait_for_function("ctrl.active")
        field = page.locator("textarea")
        original = field.input_value()
        text = (
            "/*\nreturn 42;\n*/\n" + "let x = n / 2 + 1;\n" * (lines - 4) + "return x;"
        )
        page.evaluate(
            """async ([mode, text]) => {
            if (mode !== "multiline") ctrl.destroy()
            if (mode === "plain") field.className = ""
            field.focus()
            field.select()
            await navigator.clipboard.writeText(text)
            await new Promise(requestAnimationFrame)
            field.addEventListener("paste", event => {
                if (event.isTrusted) window.pasted = performance.now()
            }, {once: true})
            field.addEventListener("input", event => {
                window.type = event.inputType
                window.inserted = performance.now()
                requestAnimationFrame(() => {
                    field.scrollHeight
                    if (ctrl.active) ink().offsetHeight
                    window.laidOut = performance.now()
                })
            }, {once: true})
        }""",
            [mode, text],
        )
        page.keyboard.press("ControlOrMeta+v")
        page.wait_for_function("window.laidOut && window.pasted")
        kind, insert, layout = page.evaluate(
            "[window.type, inserted-pasted, laidOut-pasted]"
        )
        assert kind == "insertFromPaste", kind
        assert field.input_value() == text
        assert page.evaluate(
            "field.selectionStart===field.textLength && field.selectionEnd===field.textLength"
        )
        if mode == "multiline":
            page.wait_for_function(
                "ctrl.active && ink().textContent.endsWith('return x;')"
            )
        page.keyboard.press("ControlOrMeta+z")
        assert field.input_value() == original
        page.keyboard.press("ControlOrMeta+Shift+z")
        assert field.input_value() == text
        assert not errors, errors
        return {
            "mode": mode,
            "lines": lines,
            "characters": len(text),
            "paste_to_input_ms": round(insert, 2),
            "paste_to_frame_layout_ms": round(layout, 2),
        }
    finally:
        page.close()


def main():
    with TemporaryDirectory(dir=ROOT) as path, sync_playwright() as pw:
        fixture = Path(path) / "paste.html"
        fixture.write_text(HTML)
        browser = pw.chromium.launch(executable_path=headless_shell())
        try:
            result = {
                "chromium_headless_shell": browser.version,
                "measurements": [
                    paste(browser, fixture.as_uri(), mode, lines)
                    for lines in (1000, 10000, 25000)
                    for mode in ("plain", "font_only", "multiline")
                ],
            }
        finally:
            browser.close()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
