# Tintline Mono 0.4.0 test report

**Use the font alone for short snippets. Use [Precision](INSTALL.md#parse-difficult-code) for complicated examples in its six supported modes.**

- Regular costs 47,952 bytes on the web. It requires no script.
- For multiline editing, the optional small helper adds 4,952 compressed bytes. The large helper adds 6,998.
- For a finished page, run the [parser during the build](INSTALL.md#use-the-parser-in-a-site-build). Readers download no parser.
- See [device coverage](reports/devices.md) for what ran on Android, macOS and desktop browsers.

Measurements used an Apple M4 Max on macOS 27.3 arm64 on 29 December 2026 local time.
The typing tests, paste tests and download sizes use the files in `e671f3a`. The earlier font and parser timings used `62a40e6`.
The font files and parser module are unchanged. The syntax comparison also passed on the new build.

## Difficult syntax

We compared three ways to color the same files. A disagreement means a non-space character had a different label from the reference tool.
The labels are comment, string, number or other. Strings include regular expressions. The test cannot judge keywords, type names, calls or palette choices.

| Method | Different color | Missing color | Total disagreements |
| --- | ---: | ---: | ---: |
| Font with language selected | 34,239 | 207,977 | 242,216 |
| Language plus multiline helper | 10,336 | 1,088 | 11,424 |
| Precision | 82 | 114 | 196 |

Precision had **98.3% fewer disagreements** than the helper on this sample. Compared with the selected font alone, it had 99.92% fewer.
These percentages measure the reduction in disagreements. They do not predict accuracy on a new project.

- [Three samples](reports/precision.txt) supplied 1,141 files with 1,139 distinct texts. The counts keep both repeated entries.
- CPython rejected ten Python files. They are unscored. Precision also rejected them. It parsed all 1,131 scored files.
- The test counted 4,997,997 non-space characters. The reference tools marked 1,826,236 as comments, strings or numbers.
- The earlier samples informed fixes. The last [404 files](reports/field.txt) came from eight additional projects. All scores are repeatable checks on known inputs.

| Modes | Scored files | Reference | Precision disagreements |
| --- | ---: | --- | ---: |
| JavaScript, TypeScript, JSX and TSX | 759 | Babel 7.29.21 | 0 |
| Python | 182 | CPython 3.15.3 syntax tree and tokenizer | 64 |
| Rust | 190 | Pygments 2.21.0 | 132 |

Python differences came from `!r` in formatted strings. Precision groups it with the string. CPython tokenizes it separately.
Rust differences were 114 dots at tuple fields, 15 characters in number suffixes and three string prefix characters.
For `pair.0`, Precision colors the digit and keeps the dot neutral. The Rust reference is a lexer, a tool that identifies tokens without compiling the program.

The [comparison](checks/parser_corpus.py) checks the distributed module. Babel chooses between JavaScript and JSX for ambiguous `.js` files.
The ordinary helper and the font use the closest language profile for JSX and TSX.
The [209 annotated examples](tests/precision.jsonl) also exercise type, keyword, call and value colors.
Tests cover unfinished input, nested templates, Windows line endings, Unicode, invalid ranges and HTML escaping.

### Parser speed

The [timing test](checks/parser_benchmark.js) loads the distributed module in Bun 1.5.0, parses generated code and converts the result to HTML.
Each row shows [41 warmed trials](reports/parser.json) in milliseconds. The first three columns show medians.
The last column shows the 95th percentile for the longest input. Sizes count UTF-16 units, the units used for JavaScript string offsets.

| Mode | 906 to 966 | 8,046 to 8,191 | 65,410 to 65,527 | Long input, 95th percentile |
| --- | ---: | ---: | ---: | ---: |
| JavaScript | 0.184 | 1.080 | 7.677 | 8.367 |
| TypeScript | 0.203 | 1.350 | 9.781 | 10.068 |
| JSX | 0.174 | 1.117 | 8.833 | 9.361 |
| TSX | 0.172 | 1.301 | 9.847 | 10.437 |
| Python | 0.157 | 0.991 | 7.203 | 7.575 |
| Rust | 0.131 | 0.933 | 7.393 | 7.691 |

This excludes loading, worker startup, browser layout and painting. Phone performance can differ.
The optional parser accepts up to 65,536 units and 10,000 colored spans.
Excessive nesting, timeouts and unsupported syntax can also trigger a fallback. See the [limits](INSTALL.md#use-the-parser-in-a-site-build).

## Downloads

| File | Web bytes | Desktop bytes | Mapped characters | Glyphs | Substitution lookups |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tintline Regular | 47,952 | 274,380 | 913 | 5,896 | 111 |
| Tintline Variable | 81,256 | 379,976 | 913 | 5,896 | 111 |
| Geist Mono Highlight | 857,216 | 6,601,704 | 892 | 49,563 | 3,603 |

The Regular web font is 94.4% smaller and the variable web font is 90.5% smaller than [Geist Mono Highlight](https://geist-mono-highlight.vercel.app/).
Tintline varies weight. The reference varies theme and depth. Both used their defaults. [File hashes](reports/shaping.json) identify the builds.
Anti Slop marks prose phrases, so this code test excludes it.

Bold costs 48,928 bytes on the web. The Latin and ASCII cuts cost 27,376 and 19,940 bytes.
The ASCII size budget rose from 18,000 to 20,000 bytes to preserve the same syntax rules. Missing characters can interrupt a color.
The new rules raised Regular from 45,856 bytes in 0.3.0 to 47,952. Its median mixed shaping time rose from 0.296 to 0.308 ms.

| Web option | Script bytes | Extra style bytes | Total added bytes |
| --- | ---: | ---: | ---: |
| Font only | 0 | 0 | 0 |
| Live text box | 4,479 | 473 | 4,952 |
| Large editor | 6,525 | 473 | 6,998 |
| Precision during a site build | 0 | 711 | 711 |

These are separate gzip level 6 sizes, beyond one web font and the 921-byte base stylesheet. Choose one editing helper at most.
Build-time output includes extra HTML spans. The optional parser module costs 99,365 bytes with gzip if delivered to the browser.
The standalone live editor is 94,877 bytes. The standalone Precision editor is 228,570 bytes. Each includes Regular and works offline.

## Typing at phone width

The [test](checks/mobile_benchmark.py) used offline Chromium 161.0.8219.4 on the Mac at 390 by 850 CSS pixels with touch enabled.
It verified paste, undo, redo and copy using an isolated clipboard. It then typed inside a multiline comment.
Each row covers 64 keystrokes after warm-up. The test checked the text after every four keys.

| Editor | Lines | Input, p95 | First frame layout, p95 | Draft result, p95 |
| --- | ---: | ---: | ---: | ---: |
| Precision, colors off | 43 | 1.0 ms | 16.7 ms | N/A |
| Precision, native colors | 43 | 0.9 ms | 17.0 ms | 19.2 ms |
| Precision, separate layer | 43 | 1.6 ms | 16.6 ms | 17.2 ms |
| Live | 43 | 0.8 ms | 18.2 ms | N/A |
| Precision, colors off | 403 | 1.9 ms | 16.9 ms | N/A |
| Precision, native colors | 403 | 0.9 ms | 17.6 ms | 24.0 ms |
| Precision, separate layer | 403 | 4.1 ms | 16.3 ms | 19.1 ms |
| Live | 403 | 1.4 ms | 18.0 ms | N/A |

The 95th percentile (p95) describes the slower end of each set. Input measures `beforeinput` to the last `input` handler.
Frame layout measures keydown to the first animation frame after reading the field height.
Draft time measures keydown to the background reply. All 256 Precision drafts covered exactly the comment.
Live uses a different helper with no background replies. The timings overlap and exclude physical display latency.
The [raw results](reports/mobile.json) include medians and file hashes. They cannot predict phone speed or battery life.

## Large pastes

The [clipboard test](checks/paste.py) copies and pastes through Chromium's isolated keyboard and clipboard. It checks the resulting text, undo and redo.
Each cell shows the median milliseconds across three trials. The first five columns after line count measure paste to first frame with layout.
The last column measures paste to the editor's multiline layer. Times are independent, so do not add them.

| Lines | Plain text box | Font only | Small helper | Large helper in text box | Fast editor | Fast editor colors |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 15.2 | 15 | 18.1 | 18.1 | 18.2 | 18.2 |
| 10,000 | 375.2 | 419.4 | 446.1 | 629.3 | 85.1 | 148.2 |
| 25,000 | 2,239.7 | 2,561.9 | 2,221.3 | 2,363.4 | 180.1 | 298.8 |

With 25,000 lines, the plain text box took 2.24 seconds. The [optional faster field](INSTALL.md#opt-in-to-faster-pastes) uses Chromium's plain-text editable element.
It keeps native undo. Fields in forms and other browsers keep the ordinary text box.
[All 45 measurements](reports/paste.json) use the headless Chromium shell. No physical clipboard or screen timing was measured.

## Typing

The [test](checks/live_benchmark.py) types `a`, Backspace, Enter and Backspace inside a multiline comment. It checks the displayed text and final value.
Each cell gives typical and slower times in milliseconds, measured from keydown to layout on the next frame.
These are the median and 95th percentile of 32 key presses after warm-up. A dash means the faster field was unavailable.

| Engine | Starting lines | Font only | Small helper | Large helper | Fast editor |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chromium | 10,000 | 15.4 / 16.2 | 22 / 23.5 | 20.3 / 21.6 | 17.1 / 17.7 |
| Firefox | 10,000 | 9 / 13 | 22 / 27 | 6 / 8 | - |
| WebKit | 10,000 | 53 / 62 | 44 / 85 | 46 / 74 | - |
| Chromium | 24,999 | 20 / 49.9 | 42.3 / 83.3 | 21.55 / 41.8 | 27 / 41.2 |
| Firefox | 24,999 | 11 / 15 | 74 / 133 | 10.5 / 17 | - |
| WebKit | 24,999 | 134.5 / 208 | 72 / 89 | 60 / 73 | - |

The table uses middle edits. Enter adds one line. The [smaller cases](reports/live.json) use longer rows than the [largest cases](reports/large.json).
Use the [large helper](INSTALL.md#edit-across-lines) for long desktop files. It had a lower median than the small helper at 24,999 lines in all three engines.
WebKit can still lag at this size. Each editor uses a different test page. CPU load, timer precision and frame scheduling affect the results.
For example, the same font-only WebKit test took a median 54 ms in the earlier run and 134.5 ms in this run.

In the [scanner test](reports/incremental.json), one middle edit rescanned at most 2,049 of 374,957 text units.
The median fell from 8.294 to 0.295 ms across 41 trials. This includes rebuilding line positions and excludes browser work.
Edits that change an open quote or comment may require more work.

## Font speed

[HarfBuzz](checks/benchmark.py) converts text to positioned glyphs. The table shows median milliseconds per pass across 41 warmed batches.
The mixed case shapes 42 lines separately, with 1,374 characters across eight languages. Each other input has 2,000 characters on one line.

| Font | Mixed code | Long code | Quoted string | One identifier |
| --- | ---: | ---: | ---: | ---: |
| Regular, colors off | 0.037 | 0.024 | 0.023 | 0.022 |
| Regular | 0.308 | 0.341 | 0.207 | 0.334 |
| Variable | 0.308 | 0.350 | 0.209 | 0.338 |
| Geist Mono Highlight | 34.724 | 50.460 | 9.902 | 9.582 |

Regular took about 1/113 of the reference time on that mixed sample. Plain text remained faster.
[Raw data](reports/shaping.json) covers Python 3.15.3, uharfbuzz 0.57.0 and HarfBuzz 15.0.0. The test excludes downloads, painting and editing.

The [browser test](checks/layout.py) loads WOFF2, verifies actual colors, changes the line prefixes and forces layout.
The 42 lines now contain 1,626 characters. Each result is a median in milliseconds over [41 batches](reports/layout.json).

| Test browser | Regular | Variable | Geist Mono Highlight |
| --- | ---: | ---: | ---: |
| Chromium 161.0.8219.4 | 0.374 | 0.377 | 39.900 |
| Firefox 162.0.1 | 0.375 | 0.571 | 35.000 |
| WebKit 27.2 | 0.078 | 0.109 | 2.500 |

## Nine-language color checks

The [scorer](checks/accuracy.py) compares actual font colors with Pygments 2.21.0, a separate code highlighter that reads the whole file.
The font gets separate runs at tabs and line breaks. The scorer ignores whitespace and call colors. It groups types and literal values with keywords.
A long comment counts more than a short one.

**Precision** measures how often a color matches the reference. **Recall** measures how much of the reference text received that color.
Each cell shows precision / recall in percent, rounded to one decimal place.

### Second sample

The [second sample](reports/reserve.txt) contains 240 files and 1,154,872 non-space characters. Its files share no normalized content hash with the first sample.
It covers JavaScript, TypeScript, Python, Rust, C, C++, Go, SQL and JSON.

| Color | Geist Mono Highlight | Tintline default | Language selected | Language plus helper |
| --- | ---: | ---: | ---: | ---: |
| Strings | 96.4 / 75.5 | 96.3 / 79.4 | 96.3 / 79.5 | 98.8 / 99.9 |
| Comments | 94.3 / 93.1 | 98.6 / 92.1 | 99.1 / 93.0 | 100.0 / 100.0 |
| Numbers | 85.2 / 84.7 | 90.0 / 98.7 | 90.0 / 99.0 | 97.9 / 99.1 |
| Keywords | 67.7 / 74.0 | 81.5 / 87.1 | 89.5 / 88.8 | 90.5 / 89.1 |

With the helper, all 149,843 comment characters matched. With default settings, Tintline missed more comments than the reference font.
TypeScript keyword recall with the helper was 71.5%. A property like `z.string` can be a method even when the reference calls it a keyword.
Rust names like `Some` and C++ include paths also receive different labels. The score records agreement. It cannot validate code.

The [selection script](checks/holdout.py) uses seven verified archives. It selects up to 48 complete ASCII files per language by content hash.
Files contain 128 to 65,536 bytes. Both samples use the same projects. The second includes only two C++ files, six JSON files and seven SQL files.
The first uses a PostgreSQL reference. The second uses MySQL. The [label audit](reports/labels.txt) also switches the helper to its explicit MySQL setting. Neither sample measures international text coverage.

### Eight more projects

The [third sample](reports/field.txt) has 528 complete ASCII files, with 2,131,117 non-space characters.
The small helper found 599,117 of 599,203 comment characters, with no extras. Rounding to 100.0% hides the 86 misses.
The [label audit](reports/labels.txt) shows both the raw scores and a subset. The subset sets aside ambiguous labels before comparing predictions.
These include built-in names, constants, preprocessor text, lexer errors, property names tagged as keywords and dots tagged as numbers.

| Color | Geist Mono Highlight | Tintline default | Language selected | Language plus helper |
| --- | ---: | ---: | ---: | ---: |
| Strings | 94.4 / 71.1 | 96.5 / 71.3 | 96.5 / 72.3 | 98.6 / 99.9 |
| Comments | 96.5 / 84.8 | 98.6 / 83.3 | 99.8 / 83.3 | 100.0 / 100.0 |
| Numbers | 77.4 / 76.8 | 77.7 / 94.5 | 77.5 / 95.2 | 94.6 / 95.2 |
| Keywords | 58.1 / 71.5 | 71.9 / 86.9 | 80.8 / 91.2 | 84.1 / 91.1 |

The PostgreSQL reference marked 195 standalone dots as numbers in this sample, including the dot in `users.id`.
The helper matched 262 of 463 characters labeled as numbers. Of the 201 disagreements, 195 were those dots and six were inside dollar-quoted code.
Tintline treats that code as a quoted string. It keeps the dot in a qualified name neutral. The [regression test](tests/test_accuracy.py) separates lone dots from decimals.
The full sample retains all labels. In the subset, keyword precision and recall were 98.9% and 91.2%.

### Other checks

- The [first 352 files](reports/nine-languages.txt) contain 1,360,094 non-space characters. The helper found 192,029 of 192,072 comment characters, with no extras. One disabled C++ branch accounts for the misses.
- On the same files with the 0.4.0 helper, keyword recall rose from [88.6% in 0.2.0](reports/nine-languages-0.2.0.txt) to 93.8%. C keyword recall rose from 81.8% to 99.6%.
- The browser and Python scanners agreed on ranges in all 1,120 files across the three samples. The [older six-language test](reports/holdout.txt) overlaps the first sample.
- The [24 examples](reports/comparison.txt) and [their multiline versions](reports/examples.txt) exercise short code. The [library](reports/library.txt) and [project](reports/accuracy.txt) reports include larger Python files.
- In the [leading star test](reports/continuations.txt), default settings found 145,324 of 201,660 comment stars. Documentation mode found 201,656 but miscolored 48 of 52 arithmetic controls. Use it only for documentation.

## Reproduce

Follow the [build instructions](README.md#build-from-source). The [verification commands](README.md#verify-changes) run without comparison fonts.
For the full comparison, keep the reference TTF and WOFF2 files in `.work/`. The sizes and hashes must match the [timing report](reports/shaping.json).
Use the source archive URLs in [uv.lock](uv.lock) for Pygments, Brotli, cffi, Playwright, Ruff and uharfbuzz.
Put these archives and [the two additional files](checks/holdout.py) in `.work/qa-sources/`. The tests read the archives without running their code.

For the parser and third sample, supply the [four project archives](checks/parser_corpus.py) and the [eight additional archives](checks/field.py).
Use the GitHub tag archive at `https://codeload.github.com/ORG/REPO/tar.gz/refs/tags/TAG`. Save it as `REPO-VERSION.tar.gz`, dropping a leading `v` from the saved version.
The four tags are `preactjs/preact@10.26.4`, `reduxjs/react-redux@v9.2.0`, `solidjs/solid@v1.9.5` and `immerjs/immer@v10.1.1`.
The `PACKAGES` table in [the sample script](checks/field.py) lists the other eight tags. The scripts reject archives that fail their checksum.
Use Python 3.15.3 for the exact comparison, since Python versions can disagree on which files are valid.

```sh
bun run release
uv run --locked -m checks.benchmark --variable --samples 41 --reference .work/GeistMonoHighlight.ttf
uv run --locked -m checks.layout --samples 41 --reference .work/GeistMonoHighlight.woff2
uv run --locked -m checks.live_benchmark --division
uv run --locked -m checks.live_benchmark --large
uv run --locked -m checks.mobile_benchmark --cycles 16
uv run --locked -m checks.paste --samples 3
bun checks/incremental.js
bun checks/parser_benchmark.js
uv run --locked -m checks.precision_report .work/qa-sources --check
uv run --locked -m checks.field .work/qa-sources --reference .work/GeistMonoHighlight.ttf
uv run --locked -m checks.labels .work/qa-sources
uv run --locked -m checks.holdout .work/qa-sources --all --reference .work/GeistMonoHighlight.ttf
uv run --locked -m checks.holdout .work/qa-sources --reserve --reference .work/GeistMonoHighlight.ttf
uv run --locked -m checks.holdout .work/qa-sources --reference .work/GeistMonoHighlight.ttf
uv run --locked -m checks.examples .work/qa-sources/pygments-2.21.0.tar.gz
uv run --locked -m checks.comparison .work/GeistMonoHighlight.ttf --archive .work/qa-sources/pygments-2.21.0.tar.gz
uv run --locked -m checks.continuations .work/browsers .work/uv-cache/archive-v0 .venv --reference .work/GeistMonoHighlight.ttf
git show db76731:fonts/TintlineMono-Regular.ttf > .work/regular-020.ttf
uv run --locked -m checks.holdout .work/qa-sources --all --font .work/regular-020.ttf
```

The parser comparison checks sample identities and scores. Run it without `--check` to see every count.
The star test depends on locally installed sources. The [device report](reports/devices.md) covers the font checks and untested environments.
