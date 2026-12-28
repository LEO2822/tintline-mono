"""Measure a complete replacement and synchronous layout of a code block."""

import argparse
import base64
import json
import math
import statistics
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

from checks.benchmark import FONT, MIXED, identity

LAYOUT = r"""async ({source, lines, samples}) => {
    const bytes = Uint8Array.from(atob(source), c => c.charCodeAt(0));
    const face = await new FontFace("Trial", bytes).load();
    document.fonts.add(face);
    const el = document.createElement('pre');
    el.style.cssText = 'font: 16px/24px Trial, monospace; width: max-content';
    document.body.append(el);
    await document.fonts.ready;
    let serial = 0;
    let width;
    function measure(repeats) {
        // Give every row a changing five-digit number to vary the input.
        const blocks = Array.from({length: repeats}, () => {
            const first = serial++;
            return lines.map((line, n) => String(first + n).padStart(5, '0') + ' ' + line).join('\n');
        });
        const start = performance.now();
        for (const text of blocks) {
            el.textContent = text;
            width = el.getBoundingClientRect().width;
        }
        return (performance.now() - start) / repeats;
    }
    measure(4);
    const repeats = Math.min(100, Math.max(1, Math.round(16 / Math.max(measure(4), .1))));
    const times = Array.from({length: samples}, () => measure(repeats));
    if (face.status !== 'loaded' || width <= 0 || el.offsetHeight !== lines.length * 24) {
        throw new Error("Font or text layout failed");
    }
    return {times, repeats};
}"""


def measure(browser, path, samples):
    page = browser.new_page()
    try:
        data = page.evaluate(
            LAYOUT,
            {
                "source": base64.b64encode(path.read_bytes()).decode("ascii"),
                "lines": MIXED,
                "samples": samples,
            },
        )
        # Outside the timed loop, reject comparisons against monochrome fallback.
        screenshot = page.screenshot(clip={"x": 0, "y": 0, "width": 900, "height": 250})
        pixels = Image.open(BytesIO(screenshot)).convert("RGB")
        colors = pixels.getcolors(pixels.width * pixels.height)
        if sum(n for n, rgb in colors if max(rgb) - min(rgb) > 20) < 100:
            raise RuntimeError(
                f"{path.name} did not render in color on {browser.version}"
            )
    finally:
        page.close()
    times = sorted(data["times"])
    return {
        **identity(path),
        "repeats_per_sample": data["repeats"],
        "median_ms": round(statistics.median(times), 3),
        "p95_ms": round(times[math.ceil(samples * 0.95) - 1], 3),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, help="Optional local reference WOFF2")
    parser.add_argument("--samples", type=int, default=21)
    args = parser.parse_args()
    if args.samples < 5:
        parser.error("Use at least five samples.")
    paths = {
        "regular": FONT.with_suffix(".woff2"),
        "variable": FONT.with_name("TintlineMono-Variable.woff2"),
    }
    if args.reference:
        paths["reference"] = args.reference
    results = {
        "samples": args.samples,
        "lines": len(MIXED),
        "characters": sum(len(line) + 6 for line in MIXED),
    }
    with sync_playwright() as pw:
        for engine in (pw.chromium, pw.firefox, pw.webkit):
            browser = engine.launch()
            try:
                results[engine.name] = {
                    "version": browser.version,
                    **{
                        key: measure(browser, path, args.samples)
                        for key, path in paths.items()
                    },
                }
            finally:
                browser.close()
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
