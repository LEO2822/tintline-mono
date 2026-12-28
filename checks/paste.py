"""Time a trusted paste, undo and redo in an isolated Chromium headless shell."""

import json
import os
from argparse import ArgumentParser
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from checks.benchmark import identity
from checks.live import HTML, setup
from tintline.base import ROOT

FAST_HTML = (
    HTML.replace("tintline-live.js", "tintline-editor.js")
    .replace(
        "textarea{", "pre,textarea{white-space:pre;overflow:auto;overflow-wrap:normal;"
    )
    .replace("<form>", "")
    .replace("</form>", "")
    .replace('name="source"', 'id="source" data-fast-paste')
)


def headless_shell():
    # Restrict clipboard tests to the dedicated shell with an in-memory clipboard.
    root = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH", ROOT / ".work/browsers"))
    binaries = [
        path
        for path in root.glob("chromium_headless_shell-*/*/*")
        if path.is_file() and path.stem in {"chrome-headless-shell", "headless_shell"}
    ]
    if len(binaries) != 1:
        raise RuntimeError(
            f"Expected one Playwright chromium-headless-shell installation in {root}. "
            "Set PLAYWRIGHT_BROWSERS_PATH to a dedicated browser directory."
        )
    return str(binaries[0])


def paste(browser, url, mode, lines):
    page = browser.new_page(permissions=["clipboard-write", "clipboard-read"])
    errors = []
    page.on("pageerror", errors.append)
    try:
        setup(page, url)
        page.set_default_timeout(30000)
        page.wait_for_function("ctrl.active")
        fast = mode == "fast"
        if fast:
            assert page.evaluate("field.contentEditable === 'plaintext-only'")
        get = "Tintline.sourceText(field)" if fast else "field.value"
        original = page.evaluate(get)
        text = (
            "/*\nreturn 42;\n*/\n" + "let x = n / 2 + 1;\n" * (lines - 4) + "return x;"
        )
        page.evaluate(
            """async ([mode, text]) => {
            const live = !["plain", "font_only"].includes(mode)
            if (!live) ctrl.destroy()
            if (mode === "plain") field.className = ""
            field.focus()
            if (mode === "fast") getSelection().selectAllChildren(field)
            else field.select()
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
                    if (live) {
                        const ready = () => {
                            if (!ctrl.active || !ink().textContent.endsWith('return x;'))
                                return requestAnimationFrame(ready)
                            ink().offsetHeight
                            window.colored = performance.now()
                        }
                        ready()
                    }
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
        assert page.evaluate(get) == text
        if fast:
            assert page.evaluate(
                "getSelection().isCollapsed && field.contains(getSelection().anchorNode)"
            )
        else:
            assert page.evaluate(
                "field.selectionStart===field.textLength && field.selectionEnd===field.textLength"
            )
        colored = None
        if mode not in {"plain", "font_only"}:
            page.wait_for_function("window.colored")
            colored = round(page.evaluate("colored-pasted"), 2)
        page.keyboard.press("ControlOrMeta+z")
        assert page.evaluate(get) == original
        page.keyboard.press("ControlOrMeta+Shift+z")
        assert page.evaluate(get) == text
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.press("ControlOrMeta+c")
        assert page.evaluate("navigator.clipboard.readText()") == text
        assert not errors, errors
        return {
            "mode": mode,
            "lines": lines,
            "characters": len(text),
            "paste_to_input_ms": round(insert, 2),
            "paste_to_frame_layout_ms": round(layout, 2),
            "paste_to_overlay_ms": colored,
        }
    finally:
        page.close()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=3)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("Use a positive sample count.")
    with TemporaryDirectory(dir=ROOT) as path, sync_playwright() as pw:
        fixture = Path(path) / "paste.html"
        fixture.write_text(HTML)
        large = Path(path) / "fast.html"
        large.write_text(FAST_HTML)
        incremental = Path(path) / "incremental.html"
        incremental.write_text(HTML.replace("tintline-live.js", "tintline-editor.js"))
        browser = pw.chromium.launch(executable_path=headless_shell())
        try:
            files = {"fast": large, "incremental": incremental}
            modes = ["plain", "font_only", "multiline", "incremental", "fast"]
            trials = []
            for _ in range(args.samples):
                for lines in (1000, 10000, 25000):
                    for mode in modes:
                        trials.append(
                            paste(
                                browser, files.get(mode, fixture).as_uri(), mode, lines
                            )
                        )
                modes.reverse()
            result = {
                "chromium_headless_shell": browser.version,
                "live_script": identity(ROOT / "tintline-live.js"),
                "editor_script": identity(ROOT / "tintline-editor.js"),
                "samples_per_case": args.samples,
                "median": summarize(trials),
                "measurements": trials,
            }
        finally:
            browser.close()
    print(json.dumps(result, indent=2))


def summarize(trials):
    cases = {}
    summary = []
    for trial in trials:
        cases.setdefault((trial["mode"], trial["lines"]), []).append(trial)
    for group in cases.values():
        row = group[0].copy()
        for key, value in row.items():
            if key.endswith("_ms") and value is not None:
                row[key] = round(median(t[key] for t in group), 2)
        summary.append(row)
    return summary


if __name__ == "__main__":
    main()
