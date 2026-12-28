# Tintline Mono 0.3.0 test report

**The web preview passed its local release checks.** See [device coverage](reports/devices.md) before deploying.

- For short code, use the 45,856-byte Regular font. No script is required.
- For published multiline code, [generate the HTML once](INSTALL.md#keep-multiline-examples-in-color). This needs no browser script either.
- For editing, the optional helper adds under 5 KB compressed. The larger editor adds under 7 KB.
- At 25,000 lines the fast editor took a median 120 ms to reach layout in desktop Chromium. Other browsers keep the standard text box.

Tests ran on an Apple M4 Max, macOS 27.3 arm64, on 29 December 2026 local time. The release fonts come from revision `9f4607a`.
These numbers describe the tested files, settings and machine.

## Downloads

| File | Web bytes | Desktop bytes | Mapped characters | Glyphs | Substitution lookups |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tintline Regular | 45,856 | 272,572 | 913 | 5,819 | 74 |
| Tintline Variable | 78,076 | 377,948 | 913 | 5,819 | 74 |
| Geist Mono Highlight | 857,216 | 6,601,704 | 892 | 49,563 | 3,603 |

The Regular web font is 94.7% smaller and the variable web font is 90.9% smaller than [Geist Mono Highlight](https://geist-mono-highlight.vercel.app/). The fonts offer different controls.
Tintline varies weight. The reference varies theme and depth. Both used their defaults. [File hashes](reports/shaping.json) identify the comparison builds.
Anti Slop marks prose phrases, so this code test excludes it.

Bold costs 46,180 bytes on the web. The Latin and ASCII cuts cost 25,992 and 17,960 bytes.
Use a subset only when it covers the input. Missing characters can interrupt a color.

| Web option | Script bytes | Extra style bytes | Total added bytes |
| --- | ---: | ---: | ---: |
| Font only | 0 | 0 | 0 |
| Live text box | 4,475 | 504 | 4,979 |
| Large editor | 6,467 | 504 | 6,971 |

These are separate gzip level 9 sizes, beyond the 894-byte base stylesheet and one web font. Load one helper at most.
The self-contained editor is 91,934 bytes including the font.

## Large pastes

The [clipboard test](checks/paste.py) copies and pastes through Chromium's isolated keyboard and clipboard. It checks the resulting text, undo and redo.
Each cell shows the median milliseconds across three trials. The first five columns after line count measure paste to first frame with layout.
The last column measures paste to the editor's multiline layer. Times are independent, so do not add them.

| Lines | Plain text box | Font only | Small helper | Large helper in text box | Fast editor | Fast editor colors |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 15.7 | 15.9 | 17.8 | 18.0 | 18.2 | 18.2 |
| 10,000 | 331.1 | 374.4 | 387.1 | 381.4 | 50.9 | 99.1 |
| 25,000 | 2,006.6 | 2,128.9 | 2,145.8 | 2,122.6 | 120.1 | 215.9 |

With 25,000 lines, the plain text box took 2.01 seconds. The [optional faster field](INSTALL.md#opt-in-to-faster-pastes) uses Chromium's plain-text editable element.
It keeps native undo. Fields in forms and other browsers keep the ordinary text box.
[All 45 measurements](reports/paste.json) use the headless Chromium shell. No physical clipboard or screen timing was measured.

## Typing

The [test](checks/live_benchmark.py) types `a`, Backspace, Enter and Backspace inside a multiline comment. It checks the displayed text and final value.
Each cell gives typical and slower times in milliseconds, measured from keydown to layout on the next frame.
These are the median and 95th percentile of 32 key presses after warm-up. A dash means the faster field was unavailable.

| Engine | Starting lines | Font only | Small helper | Large helper | Fast editor |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chromium | 10,000 | 15.75 / 17.4 | 22.4 / 24.5 | 20.95 / 23 | 17.2 / 18.8 |
| Firefox | 10,000 | 2 / 3 | 15 / 17 | 2 / 3 | - |
| WebKit | 10,000 | 24.5 / 28 | 30 / 35 | 24 / 29 | - |
| Chromium | 24,999 | 16.1 / 19.2 | 24.6 / 25.9 | 21.4 / 22.8 | 17.45 / 19.3 |
| Firefox | 24,999 | 3 / 3 | 23 / 24 | 6.5 / 12 | - |
| WebKit | 24,999 | 56 / 66 | 66 / 76 | 55.5 / 66 | - |

The table uses middle edits. Enter adds one line. The [smaller cases](reports/live.json) use longer rows than the [largest cases](reports/large.json).
Timer precision and frame scheduling differ by engine. WebKit can still lag on large inputs.

In the [scanner test](reports/incremental.json), one middle edit rescanned at most 2,049 of 374,957 text units.
The median fell from 8.407 to 0.278 ms across 41 trials. This includes rebuilding line positions and excludes browser work.
Edits that change an open quote or comment may require more work.

## Font speed

[HarfBuzz](checks/benchmark.py) converts text to positioned glyphs. The table shows median milliseconds per pass across 41 warmed batches.
The mixed case shapes 42 lines separately, with 1,374 characters across eight languages. Each other input has 2,000 characters on one line.

| Font | Mixed code | Long code | Quoted string | One identifier |
| --- | ---: | ---: | ---: | ---: |
| Regular, colors off | 0.037 | 0.025 | 0.023 | 0.023 |
| Regular | 0.296 | 0.335 | 0.212 | 0.333 |
| Variable | 0.293 | 0.343 | 0.210 | 0.323 |
| Geist Mono Highlight | 35.030 | 50.736 | 9.998 | 9.577 |

Regular took about 1/118 of the reference time on that mixed sample. Plain text remained faster.
[Raw data](reports/shaping.json) covers Python 3.15.3, uharfbuzz 0.57.0 and HarfBuzz 15.0.0. The test excludes downloads, painting and editing.

The [browser test](checks/layout.py) loads WOFF2, verifies actual colors, changes the line prefixes and forces layout.
The 42 lines now contain 1,626 characters. Each result is a median in milliseconds over [41 batches](reports/layout.json).

| Test browser | Regular | Variable | Geist Mono Highlight |
| --- | ---: | ---: | ---: |
| Chromium 161.0.8219.4 | 0.365 | 0.365 | 40.500 |
| Firefox 162.0.1 | 0.375 | 0.531 | 36.000 |
| WebKit 27.2 | 0.080 | 0.109 | 2.500 |

## Color accuracy

The [scorer](checks/accuracy.py) compares actual font colors with Pygments 2.21.0, a separate code highlighter that reads the whole file.
The font gets separate runs at tabs and line breaks. The scorer ignores whitespace and call colors. It groups types and literal values with keywords.
A long comment counts more than a short one.

**Precision** measures how often a color matches the reference. **Recall** measures how much of the reference text received that color.
Each cell shows precision / recall in percent, rounded to one decimal place.

### Independent sample

The [second sample](reports/reserve.txt) contains 240 files and 1,154,872 non-space characters. Its files share no normalized content hash with the first sample.
It covers JavaScript, TypeScript, Python, Rust, C, C++, Go, SQL and JSON.

| Color | Geist Mono Highlight | Tintline default | Language selected | Language plus helper |
| --- | ---: | ---: | ---: | ---: |
| Strings | 96.4 / 75.5 | 96.3 / 79.4 | 96.3 / 79.4 | 98.8 / 99.9 |
| Comments | 94.3 / 93.1 | 98.6 / 92.1 | 99.0 / 93.0 | 100.0 / 100.0 |
| Numbers | 85.2 / 84.7 | 90.0 / 98.7 | 90.0 / 99.0 | 97.9 / 99.1 |
| Keywords | 67.7 / 74.0 | 81.5 / 87.1 | 89.6 / 88.8 | 90.5 / 89.1 |

With the helper, all 149,843 comment characters matched. With default settings, Tintline missed more comments than the reference font.
TypeScript keyword recall with the helper was 71.5%. A property like `z.string` can be a method even when the reference calls it a keyword.
Rust names like `Some` and C++ include paths also receive different labels. These results measure agreement, not valid syntax.

The [selection script](checks/holdout.py) uses seven verified archives. It selects up to 48 complete ASCII files per language by content hash.
Files contain 128 to 65,536 bytes. Both samples use the same projects. The second includes only two C++ files, six JSON files and seven SQL files.
The first uses PostgreSQL. The second uses MySQL. Neither sample measures international text coverage.

### Other checks

- The [first 352 files](reports/nine-languages.txt) contain 1,360,094 non-space characters. The helper found 192,029 of 192,072 comment characters, with no extras. One disabled C++ branch accounts for the misses.
- On the same files with the 0.3.0 helper, keyword recall rose from [88.6% in 0.2.0](reports/nine-languages-0.2.0.txt) to 93.8%. C keyword recall rose from 81.8% to 99.6%.
- The browser and Python scanners agreed on ranges for all 592 files. The [older six-language test](reports/holdout.txt) overlaps the first sample.
- The [24 examples](reports/comparison.txt) and [their multiline versions](reports/examples.txt) exercise short code. The [library](reports/library.txt) and [project](reports/accuracy.txt) reports include larger Python files.
- In the [leading star test](reports/continuations.txt), default settings found 145,324 of 201,660 comment stars. Documentation mode found 201,656 but miscolored 48 of 52 arithmetic controls. Use it only for documentation.

## Reproduce

Follow the [build instructions](README.md#build-from-source). The [verification commands](README.md#verify-changes) run without comparison fonts.
For the full comparison, keep local copies of the two reference fonts in `.work/`. The sizes and hashes must match the [timing report](reports/shaping.json).
Use the source archive URLs in [uv.lock](uv.lock) for Pygments, Brotli, cffi, Playwright, Ruff and uharfbuzz.
Put these archives and [the two additional files](checks/holdout.py) in `.work/qa-sources/`. The tests read their contents without running the archived code.

```sh
bun run release
uv run --locked -m checks.benchmark --variable --samples 41 --reference .work/GeistMonoHighlight.ttf
uv run --locked -m checks.layout --samples 41 --reference .work/GeistMonoHighlight.woff2
uv run --locked -m checks.live_benchmark --division
uv run --locked -m checks.live_benchmark --large
uv run --locked -m checks.paste --samples 3
bun checks/incremental.js
uv run --locked -m checks.holdout .work/qa-sources --all --reference .work/GeistMonoHighlight.ttf
uv run --locked -m checks.holdout .work/qa-sources --reserve --reference .work/GeistMonoHighlight.ttf
uv run --locked -m checks.holdout .work/qa-sources --reference .work/GeistMonoHighlight.ttf
uv run --locked -m checks.examples .work/qa-sources/pygments-2.21.0.tar.gz
uv run --locked -m checks.comparison .work/GeistMonoHighlight.ttf --archive .work/qa-sources/pygments-2.21.0.tar.gz
uv run --locked -m checks.continuations .work/browsers .work/uv-cache/archive-v0 .venv --reference .work/GeistMonoHighlight.ttf
git show 8e3a5e7:fonts/TintlineMono-Regular.ttf > .work/regular-020.ttf
uv run --locked -m checks.holdout .work/qa-sources --all --font .work/regular-020.ttf
```

The star test depends on locally installed sources. The [device report](reports/devices.md) covers the font checks and untested environments.
