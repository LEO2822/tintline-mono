# Tintline Mono 0.4.0 coverage

**The web release passed the checks below.** Desktop application support depends on the app's color font and contextual alternates settings.
The [test report](../BENCHMARKS.md) gives the hardware, browser versions, accuracy and timings.

## What ran

| Environment | Result |
| --- | --- |
| macOS, Chromium, Firefox and WebKit | Fonts, playground, live editing, Precision and exported pages passed in all three test engines. |
| Android 17, Pixel 10 emulator, Chrome | Both editors kept JavaScript comments and strings colored while editing. Precision loaded its font and passed the six built-in parser checks. |
| Physical OnePlus, Chrome | Screenshots from the earlier build show font colors, six passing checks, a correct Preview and an opened HTML export. The new typing mode still needs a hardware test. |
| macOS Core Text | Glyphs and positions matched HarfBuzz on 1,620 runs. Regular, Bold and ten variable weights covered 135 cases each. |
| Windows, iPhone and iPad | No hardware run. WebKit on macOS does not establish mobile Safari support. |
| Assistive technology | Inspected Android control labels and keyboard behavior in automated browser tests. No real screen reader or physical input method session. |

### Android typing check

The first OnePlus test showed the bug. The same line appeared as code inside a comment and a multiline string.
Tapping Preview fixed both colors. The new editors also apply the helper while typing.

The [Live screenshot](android-live-typing.png) and [Precision screenshot](android-precision-typing.png) show the same line in three places on the emulator.
Both fields had focus in Edit. No switch to Preview was needed.

| Where `return "blue";` appears | Expected in Ink | Observed |
| --- | --- | --- |
| Multiline comment | All gray | Both passed |
| Function body | Pink keyword and green string | Both passed |
| Unfinished multiline string | All green | Both passed |

After the closing backtick, Precision completed Preview and enabled Save HTML.
The emulator received automated input. A physical keyboard app could behave differently during suggestions, selection or word composition.
These screenshots predate the final changes to background work and status text.

### Additional Android checks

Chrome opened a loopback-only copy of the 25 files in the site ZIP. The test used the Ink palette and a virtual device.
It did not use a physical phone, public URL or sync service.

- In SQL, the preview kept a multiline comment gray. It colored `CREATE MATERIALIZED VIEW` and `FOR UPDATE` pink.
  The values `1.e-3` and `.5` were blue. The dot in `t.id` stayed neutral. All six lines survived returning to Edit.
- In MySQL, `a--b` stayed code. An escaped quote and `#2` stayed inside a string.
  Backtick names stayed plain. A separate `#` comment and a spaced `--` comment turned gray.
- An earlier Precision pass used a template string containing Japanese text, an expression, a regular expression and an accented comment.
  After editing and switching views, all six lines remained intact. We repeated the built-in checks with the final download.
- The earlier OnePlus export opened from the phone's downloads. The latest build's download path passed desktop automation.

## Automatic release checks

`bun run release` builds inside a temporary folder, runs the checks and installs the results locally. It never publishes.

- 137 Python tests and 335 JavaScript tests passed. The text scanners also agreed on 10,000 generated inputs.
- [30,000 completed random edits](../checks/edits.js) matched fresh scans, including cases with interrupted work and non-ASCII text.
- [106,839 generated draft edits](../checks/draft_edits.js) across all six Precision modes produced valid color ranges.
  The renderer rejected no offsets, and the drafts left the previous parse unchanged. This test does not score the chosen colors.
- The [playground](../checks/playground.py) passed at widths of 320, 390, 768 and 1,440 CSS pixels in all three engines.
- The [font checks](../checks/web_fonts.py) cover scripts disabled, missing fonts, print, forced colors, palettes and subsets.
- [Live checks](../checks/live.py) cover selection, scrolling, form reset, composition events, teardown and failed drawing.
- [Large editor checks](../checks/large.py) include isolated clipboard, drag, cut, undo, composition and oversized input cases. Faster paste tests use Chromium only.
- [Precision checks](../checks/precision.py) cover export, palette colors, failed workers, recovery after reload and touch layouts at five widths from 320 to 768 CSS pixels.
- [Phone editing tests](../checks/precision_touch.py) cover Japanese composition, rotation, selection, wrapping, scrolling, broken browser support and a hidden tab.
  Chromium received composition updates through its input API. Firefox and WebKit received simulated composition events.
- A multiline comment containing an emoji exercised lengths of 16,384, 16,385, 65,536 and 65,537 UTF-16 units, then returned to 16,384.
  Chromium used its isolated clipboard. Firefox and WebKit received one input event per value. The checks cover the text, colors and Save availability.
- A separate test combined 70 edits with simulated touch scrolling. It checked the final comment, the three sample colors and the complete preview.
- In all three engines, 100 changes within one frame sent only the latest draft.
  After settling, the editor requested no new frames or jobs during a 350 ms check. Simulated tab hiding stopped the worker.
- The [phone layout benchmark](mobile.json) ran separately on the Mac. It verified paste, undo, redo, copy and 512 keystrokes across eight cases.
- [Parser limits](../tests/parser_limits.test.js) exercise all six modes near 65,536 units. Inputs must finish with valid ranges or an explicit fallback.
- The [distribution checks](../checks/distribution.py) compare archive contents and install the package offline in a temporary consumer project.

A separate clean copy of the release inputs at `7a54905` built offline with Python 3.12.16, Bun 1.5.0 and local dependency caches.
It passed the unit tests and the package installation check. All 21 outputs matched the Python 3.15.3 build byte for byte.
We checked all six download hashes, both distribution hashes, all 18 font ZIP files and all 25 site ZIP files.

### Idle behavior

A separate check opened both offline editors in all three engines at 390 by 850 CSS pixels.
It also tested Chromium with native text ranges disabled. The tab stayed visible.
After inserting the sample, the test waited 750 ms and then observed each editor for three seconds.
None of the seven cases scheduled another animation frame, timer, repeating timer or worker message during that interval.
This measured requests from the page. It did not measure CPU energy, keyboard power or battery life.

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
- Quick colors can differ from the finished preview. The [typing limits](../INSTALL.md#parse-difficult-code) bound the work during editing.
- A physical phone still needs checks for the composition underline, wrapped caret placement, screen reader speech and battery use.
- At 24,999 lines, middle edits with the large helper took a median 60 ms in WebKit. The font alone took 134.5 ms in this run.
- The live layer falls back to the font beyond [its limits](../INSTALL.md#edit-across-lines). A plain browser text box can still stall during huge pastes.
- WebKit's simulated `keyboard.insert_text` took about 54 seconds for 10,000 lines. A 100,000-line run stalled and was stopped.
  This automation sent multiple paragraph events. It does not measure a physical paste.
- A site, browser extension or desktop editor can override font features, selection styles or colors.

## Before claiming support on another device

Use a disposable sample. Record the operating system, app version, input method and observed result.

In the [Precision editor](../downloads/TintlineMono-precision.html), choose **Check this browser**, then **Run checks**. Save and reopen a sample with the device offline.

1. Open the [portable editor](../downloads/TintlineMono-live.html) and edit the three sample lines with Multiline on. Compare with the table above.
2. Paste tabs, emoji and multiline comments. Copy a partial selection and compare the result in a plain text editor.
3. Enter text using a local input method. Check composition, selection, cut, undo and redo.
4. Try a large file. Confirm the original text stays editable above the live layer limits.
5. Enable the device screen reader. Verify each control has a name and the text is spoken once.
6. Test light, dark and high contrast settings. Check the caret, selection and focus indicators at 200% zoom.
7. On desktop, install a single font family. Check regular and bold, then repeat in a second editor.
