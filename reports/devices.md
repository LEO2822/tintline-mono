# Tintline Mono 0.4.0 coverage

**The web release passed the checks below.** Desktop application support depends on the app's color font and contextual alternates settings.
The [test report](../BENCHMARKS.md) gives the hardware, browser versions, accuracy and timings.

## What ran

| Environment | Result |
| --- | --- |
| macOS, Chromium, Firefox and WebKit | Fonts, playground, live editing, Precision and exported pages passed in all three test engines. |
| Android 17, Pixel 10 emulator, Chrome | Verified the live editor in SQL and MySQL. Precision loaded its font and passed the six built-in parser checks. |
| macOS Core Text | Glyphs and positions matched HarfBuzz on 1,620 runs. Regular, Bold and ten variable weights covered 135 cases each. |
| Windows, iPhone, iPad and physical Android | No hardware run. WebKit on macOS does not establish mobile Safari support. |
| Assistive technology | Inspected Android control labels and keyboard behavior in automated browser tests. No real screen reader or physical input method session. |

### Android details

Chrome opened a loopback-only copy of the 25 files in the site ZIP. The test used the Ink palette and a virtual device.
It did not use a physical phone, public URL or sync service.

- In SQL, the preview kept a multiline comment gray. It colored `CREATE MATERIALIZED VIEW` and `FOR UPDATE` pink.
  The values `1.e-3` and `.5` were blue. The dot in `t.id` stayed neutral. All six lines survived returning to Edit.
- In MySQL, `a--b` stayed code. An escaped quote and `#2` stayed inside a string.
  Backtick names stayed plain. A separate `#` comment and a spaced `--` comment turned gray.
- An earlier Precision pass used a template string containing Japanese text, an expression, a regular expression and an accented comment.
  After editing and switching views, all six lines remained intact. We repeated the built-in checks with the final download.
- Desktop automation verified downloaded pages. Mobile saving, opening a local file from a phone's file manager and screen reader speech remain unverified.

## Automatic release checks

`bun run release` builds inside a temporary folder, runs the checks and installs the results locally. It never publishes.

- 126 Python tests and 330 JavaScript tests passed. The text scanners also agreed on 10,000 generated inputs.
- [30,000 completed random edits](../checks/edits.js) matched fresh scans, including cases with interrupted work and non-ASCII text.
- The [playground](../checks/playground.py) passed at widths of 320, 390, 768 and 1,440 CSS pixels in all three engines.
- The [font checks](../checks/web_fonts.py) cover scripts disabled, missing fonts, print, forced colors, palettes and subsets.
- [Live checks](../checks/live.py) cover selection, scrolling, form reset, composition events, teardown and failed drawing.
- [Large editor checks](../checks/large.py) include isolated clipboard, drag, cut, undo, composition and oversized input cases. Faster paste tests use Chromium only.
- [Precision checks](../checks/precision.py) cover export, palette colors, failed workers, recovery after reload and touch layouts at five widths from 320 to 768 CSS pixels.
- [Parser limits](../tests/parser_limits.test.js) exercise all six modes near 65,536 units. Inputs must finish with valid ranges or an explicit fallback.
- The [distribution checks](../checks/distribution.py) compare archive contents and install the package offline in a temporary consumer project.

A clean source archive of `618a6e6` built offline using Python 3.12.16, Bun 1.5.0, local dependency caches and installed test browsers.
All 21 outputs matched the Python 3.15.3 build byte for byte. Explicit compression settings keep the embedded parser stable across these Python versions.
We checked all six download hashes, the two distribution hashes and the 18 file hashes inside the font ZIP.

## Font review

All eight files passed OpenType Sanitizer 9.2.0. The three desktop fonts passed 240 offline FontBakery checks with 108 skips, 12 warnings and no failures.
The separate language shaping check passed on all three desktop fonts. It tests the character sets that meet its coverage threshold.
This test initially found detached Cyrillic stress marks and 22 missing auxiliary characters.
The full fonts now support 913 characters, including the complete Latin Extended-A block.
The Core Text test covered variable weight 545 and all nine weights from 100 to 900 in steps of 100.

| Warning | Assessment |
| --- | --- |
| Monospace metrics | The full font has 38 horizontal metrics entries. Zero-width marks precede the shared 600-unit advances. |
| Missing glyph names | The compact `post` table omits glyph names. Software that needs those names may be incompatible. |
| Accents and contour counts | Inspected `ď`, `ť` and the flagged symbols and letters at weights 400, 700 and 900. No visible defects in these samples. |
| Variable weight mapping | The axis uses a linear scale without an `avar` remapping table. |

Run the additional checks on macOS with a Core Text build of `hb-shape`.
The language check uses Python 3.13 with glyphsets 1.1.3, shaperglot 1.2.1 and gflanguages 0.7.12. It may download Unicode data.

```sh
uv run --locked -m checks.coretext
uv run --no-project --python 3.13 --with 'fontbakery[googlefontsalwayslatest]==1.1.0' fontbakery check-universal --skip-network fonts/TintlineMono-Regular.ttf fonts/TintlineMono-Bold.ttf
uv run --no-project --python 3.13 --with 'fontbakery[googlefontsalwayslatest]==1.1.0' fontbakery check-universal --skip-network fonts/TintlineMono-Variable.ttf
uv run --no-project --python 3.13 --with 'fontbakery[googlefontsalwayslatest]==1.1.0' fontbakery check-googlefonts -c googlefonts/glyphsets/shape_languages fonts/*.ttf
```

## Remaining risks

- The font can lose context at line, tab and fallback font boundaries. The helper covers many multiline cases. It cannot validate code.
- Precision supports six modes. Unsupported or unfinished code, deeply nested text or a timeout can lead to basic colors or a plain preview.
- The [comparison](precision.txt) covers comments, strings and numbers. It cannot prove every other color is correct.
- At 24,999 lines, middle edits with the large helper took a median 54 ms in WebKit. The font alone took 54 ms.
- The live layer falls back to the font beyond [its limits](../INSTALL.md#edit-across-lines). A plain browser text box can still stall during huge pastes.
- WebKit's simulated `keyboard.insert_text` took about 54 seconds for 10,000 lines. A 100,000-line run stalled and was stopped.
  This automation sent multiple paragraph events. It does not measure a physical paste.
- A site, browser extension or desktop editor can override font features, selection styles or colors.

## Before claiming support on another device

Use a disposable sample. Record the operating system, app version, input method and observed result.

In the [Precision editor](../downloads/TintlineMono-precision.html), choose **Check this browser**, then **Run checks**. Save and reopen a sample with the device offline.

1. Open the [portable editor](../downloads/TintlineMono-live.html) offline. Confirm readable text with color disabled and at 200% zoom.
2. Paste tabs, emoji and multiline comments. Copy a partial selection and compare the result in a plain text editor.
3. Enter text using a local input method. Check composition, selection, cut, undo and redo.
4. Try a large file. Confirm the original text stays editable above the live layer limits.
5. Enable the device screen reader. Verify each control has a name and the text is spoken once.
6. Test light, dark and high contrast settings. Confirm the caret, selected text and focus indicators stay visible.
7. On desktop, install a single font family. Check regular and bold, then repeat in a second editor.
