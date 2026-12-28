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
from tintline.base import ROOT

INIT = r"""async ([rows, live]) => {
    // Repeated lines keep content and caret distance equal across engines.
    const line = 'const x = read(42); // sample\n';
    const head = line.repeat(rows / 2 - 2) + '/* comment\n';
    const text = head + 'return 42;\n*/\n' + line.repeat(rows / 2 - 2) + 'return x;';
    const frame = () => new Promise(requestAnimationFrame);
    if (!live) ctrl.destroy();
    field.focus();
    await frame();
    const start = performance.now();
    field.value = text;
    field.setSelectionRange(head.length + 2, head.length + 2);
    field.scrollTop = field.scrollHeight / 2;
    if (live) ctrl.refresh();
    field.offsetHeight;
    const initial = performance.now()-start;
    await frame();
    await frame();
    if (ctrl.active !== live || field.value !== text || text.split('\n').length !== rows)
        throw Error('Unexpected initial state');
    let keyTime, startTime;
    window.timings = [];
    window.matchesOriginal = () => field.value === text;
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
                if (live && (!ctrl.active || !field.value.includes(ink().textContent)))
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


def run(browser, url, rows, live, cycles):
    page = browser.new_page(offline=True, viewport={"width": 600, "height": 300})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        setup(page, url)
        page.wait_for_function("ctrl.active")
        length, initial = page.evaluate(INIT, [rows, live])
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
            "characters": length,
            "mode": "multiline" if live else "font_only",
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
    args = parser.parse_args()
    if args.cycles < 1:
        parser.error("Use a positive cycle count.")
    result = {
        "inputs": ["a", "Backspace", "Enter", "Backspace"],
        "samples_per_case": 4 * args.cycles,
        "live_script": identity(ROOT / "tintline-live.js"),
        "live_style": identity(ROOT / "tintline-live.css"),
        "base_style": identity(ROOT / "tintline.css"),
        "regular_font": identity(ROOT / "fonts/TintlineMono-Regular.woff2"),
        "browsers": {},
    }
    with TemporaryDirectory(dir=ROOT) as path, sync_playwright() as pw:
        fixture = Path(path) / "edit.html"
        fixture.write_text(HTML)
        for engine in (pw.chromium, pw.firefox, pw.webkit):
            browser = engine.launch()
            try:
                result["browsers"][engine.name] = {
                    "version": browser.version,
                    "measurements": [
                        run(browser, fixture.as_uri(), rows, live, args.cycles)
                        for rows in (1000, 10000)
                        for live in (False, True)
                    ],
                }
            finally:
                browser.close()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
