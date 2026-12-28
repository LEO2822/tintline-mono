"""Compare native and enhanced text fields while editing the same document offline."""

import json
from argparse import ArgumentParser
from math import ceil
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from checks.benchmark import identity
from checks.live import HTML, setup
from checks.paste import FAST_HTML, headless_shell
from tintline.base import ROOT

INIT = r"""async ([rows, mode, division, position]) => {
    const live = mode !== "font_only";
    const fast = mode === "fast";
    if (field.isContentEditable !== fast) throw Error("Unexpected editing surface");
    const read = fast ? () => Tintline.sourceText(field) : () => field.value;
    // Repeated lines keep content and caret distance equal across engines.
    const line = rows > 10000 ? 'let x = n / 2;\n'
        : division ? 'const x = read(42) / 2; // n!\n' : 'const x = read(42); // sample\n';
    const before = position === "start" ? 0 : Math.floor(rows / 2) - 2;
    const head = line.repeat(before) + '/* comment\n';
    const text = head + 'return 42;\n*/\n' + line.repeat(rows - before - 4) + 'return x;';
    const frame = () => new Promise(requestAnimationFrame);
    if (!live) ctrl.destroy();
    field.focus();
    await frame();
    const start = performance.now();
    const at = head.length + 2;
    if (fast) {
        field.textContent = text;
        getSelection().collapse(field.firstChild, at);
    } else {
        field.value = text;
        field.setSelectionRange(at, at);
    }
    field.scrollTop = position === "start" ? 0 : field.scrollHeight / 2;
    if (live) ctrl.refresh();
    field.offsetHeight;
    const initial = performance.now()-start;
    await frame();
    await frame();
    if (live) for (let i=0; i<90 && !ctrl.active; i++) await frame();
    if (ctrl.active !== live || read() !== text || text.split('\n').length !== rows)
        throw Error('Unexpected initial state');
    let keyTime, startTime;
    window.timings = [];
    window.matchesOriginal = () => read() === text;
    field.addEventListener('keydown', () => { keyTime = performance.now(); });
    field.addEventListener('beforeinput', () => { startTime = performance.now(); });
    field.addEventListener('input', () => {
        const key = keyTime;
        const t0 = startTime;
        const t1 = performance.now();
        keyTime = startTime = undefined;
        if (!(key <= t0 && t0 <= t1)) throw Error('Missing input event');
        requestAnimationFrame(() => {
            field.offsetHeight;
            if (live) ink().offsetHeight;
            const t2 = performance.now();
            requestAnimationFrame(() => {
                // A frame boundary is observable. Physical display time is not.
                const t3 = performance.now();
                if (live && (!ctrl.active || !read().includes(ink().textContent)))
                    throw Error('Lost the viewport after an edit');
                timings.push([t1 - t0, t2 - t0, t2 - key, t3 - key]);
            });
        });
    });
    return [text.length, initial];
}"""


def stats(times):
    return {
        "p50_ms": round(median(times), 2),
        "p95_ms": round(sorted(times)[ceil(len(times) * 0.95) - 1], 2),
    }


def run(browser, url, rows, mode, cycles, division=False, position="middle"):
    page = browser.new_page(offline=True, viewport={"width": 600, "height": 300})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        setup(page, url)
        page.wait_for_function("ctrl.active")
        length, initial = page.evaluate(INIT, [rows, mode, division, position])
        pattern = ["a", "Backspace", "Enter", "Backspace"]
        for i, key in enumerate(pattern * (cycles + 1), start=1):
            page.keyboard.press(key)
            page.wait_for_function("n => timings.length === n", arg=i, timeout=15000)
            if i % len(pattern) == 0 and not page.evaluate("matchesOriginal()"):
                raise ValueError("Text changed after a typing cycle")
        times = page.evaluate("timings")[len(pattern) :]
        if errors:
            raise ValueError(errors)
        return {
            "lines": rows,
            "position": position,
            "characters": length,
            "mode": mode,
            "initial_layout_ms": round(initial, 2),
            "beforeinput_to_input": stats([t[0] for t in times]),
            "beforeinput_to_frame_layout": stats([t[1] for t in times]),
            "keydown_to_frame_layout": stats([t[2] for t in times]),
            "keydown_to_following_frame": stats([t[3] for t in times]),
        }
    finally:
        page.close()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--cycles", type=int, default=8)
    parser.add_argument(
        "--large",
        action="store_true",
        help="Type at the start and middle of 24,999 lines. Enter reaches 25,000.",
    )
    parser.add_argument(
        "--division",
        action="store_true",
        help="Exercise expression tracking in all modes",
    )
    args = parser.parse_args()
    if args.cycles < 1:
        parser.error("Use a positive cycle count.")
    result = {
        "division": args.division or args.large,
        "inputs": ["a", "Backspace", "Enter", "Backspace"],
        "samples_per_case": 4 * args.cycles,
        "live_script": identity(ROOT / "tintline-live.js"),
        "editor_script": identity(ROOT / "tintline-editor.js"),
        "live_style": identity(ROOT / "tintline-live.css"),
        "base_style": identity(ROOT / "tintline.css"),
        "regular_font": identity(ROOT / "fonts/TintlineMono-Regular.woff2"),
        "browsers": {},
    }
    cases = (
        [(24999, "start"), (24999, "middle")]
        if args.large
        else [(1000, "middle"), (10000, "middle")]
    )
    with TemporaryDirectory(dir=ROOT) as path, sync_playwright() as pw:
        root = Path(path)
        for name, markup in [
            ("font_only", HTML),
            ("multiline", HTML),
            ("incremental", HTML.replace("tintline-live.js", "tintline-editor.js")),
            ("fast", FAST_HTML),
        ]:
            (root / f"{name}.html").write_text(markup)
        for engine in (pw.chromium, pw.firefox, pw.webkit):
            modes = ["font_only", "multiline", "incremental"]
            if engine.name == "chromium":
                modes.append("fast")
            browser = engine.launch(
                executable_path=headless_shell() if engine.name == "chromium" else None
            )
            try:
                result["browsers"][engine.name] = {
                    "version": browser.version,
                    "measurements": [
                        run(
                            browser,
                            (root / f"{mode}.html").as_uri(),
                            rows,
                            mode,
                            args.cycles,
                            args.division,
                            position,
                        )
                        for rows, position in cases
                        for mode in modes
                    ],
                }
            finally:
                browser.close()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
