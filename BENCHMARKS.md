# Tintline Mono 0.2.0 test report

- **Regular** costs 51,944 bytes on the web. Use this for a code block or text box.
- **Variable** costs 83,808 bytes for all weights. That is 90.2% smaller than the 857,216-byte highlighting demo.
- **Multiline editing** adds 4,906 bytes compressed. Static examples can use the exporter and ship no script.
- **The font alone can miss a line.** On 245 previously unused files it found 85.8% of comment text. Multiline hints found 99.97%.

These results cover the fonts from revision `ab38c81` on 29 December 2026, local time. The test machine was an Apple M4 Max running macOS 27.3 on arm64. This is a public preview. Results depend on the device, engine, content and settings.

## Downloads

| File | WOFF2 bytes | TTF bytes | Mapped characters | Glyphs | Substitution lookups |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tintline Regular | 51,944 | 270,696 | 889 | 5,669 | 71 |
| Tintline Variable | 83,808 | 373,344 | 889 | 5,669 | 71 |
| Geist Mono Highlight | 857,216 | 6,601,704 | 892 | 49,563 | 3,603 |

The [reference demo](https://geist-mono-highlight.vercel.app/) supplied the comparison files. The [raw measurements](reports/shaping.json) include file hashes. The reference files stay out of the release. Both fonts used default settings. Tintline varies weight. The demo has theme and depth axes. Its defaults were `THME=1` and `DPTH=0`. Anti Slop marks phrases in prose. This comparison covers code highlighting only.

The other WOFF2 sizes are 52,484 bytes for Bold, 25,956 for Latin and 17,956 for printable ASCII. Use the smaller fonts only for known character sets. Missing characters can reset colors. The ASCII file omits optional menu names for palettes and features.

With gzip level 9 the base CSS costs 894 bytes. The optional editor adds 4,350 bytes for JavaScript and 556 for CSS, compressed separately. No runtime packages or external services are required.

## Shaping speed

Shaping turns text into positioned glyphs. Each cell shows the median milliseconds per pass. Lower is faster.

| Font | Mixed code | Long code | Quoted string | One identifier |
| --- | ---: | ---: | ---: | ---: |
| Tintline Regular, colors off | 0.037 | 0.025 | 0.023 | 0.023 |
| Tintline Regular | 0.299 | 0.342 | 0.215 | 0.345 |
| Tintline Variable | 0.299 | 0.341 | 0.210 | 0.322 |
| Geist Mono Highlight | 36.692 | 51.547 | 10.207 | 9.764 |

On [42 lines of mixed code](checks/corpus.txt), Regular took about 1/123 of the demo's shaping time. The 95th percentile was 0.310 ms for Regular, 0.308 ms for Variable and 37.834 ms for the demo. The speedup varies with the input. Disabling colors still takes less time.

The mixed pass shapes 1,374 characters across eight languages, one line at a time. Each stress input has 2,000 characters on one line. The [benchmark](checks/benchmark.py) used Python 3.15.3, uharfbuzz 0.57.0 and HarfBuzz 15.0.0. It loads the TTF once and warms up before measuring 41 batches. Each pass includes buffer creation, text property detection and shaping. It excludes downloads, painting and typing.

## Browser layout

| Browser engine | Regular | Variable | Reference demo |
| --- | ---: | ---: | ---: |
| Chromium 161 | 0.372 ms | 0.375 ms | 41.900 ms |
| Firefox 162 | 0.406 ms | 0.571 ms | 38.000 ms |
| WebKit 27.2 | 0.080 ms | 0.109 ms | 3.000 ms |

The [layout test](checks/layout.py) loads WOFF2, replaces all 42 lines and forces layout. A changing five-digit prefix and space on each line give 1,626 characters per pass. A pixel check verifies color output. These are medians of 41 batch averages. [Raw timings](reports/layout.json) include browser versions, batch sizes and 95th percentiles. Timer precision and caching differ across engines.

## Typing

Each pair is the **median / 95th percentile** in milliseconds from keydown to the first animation frame after layout is forced. The final column is a separate measurement of the initial assignment and layout with the helper.

| Engine | Lines | Font alone | With helper | Initial layout |
| --- | ---: | ---: | ---: | ---: |
| Chromium | 1,000 | 15.95 / 16.8 | 15.85 / 17.3 | 12.1 |
| Chromium | 10,000 | 15.90 / 16.6 | 16.85 / 18 | 387 |
| Firefox | 1,000 | 2 / 2 | 1 / 2 | 4 |
| Firefox | 10,000 | 2 / 3 | 3 / 3 | 28 |
| WebKit | 1,000 | 15 / 16 | 16 / 17 | 2 |
| WebKit | 10,000 | 22 / 26 | 24 / 29 | 14 |

The [editing test](checks/live_benchmark.py) uses an offline text box, repeated lines and a caret inside a multiline comment. After a warm-up it records 32 edits per case. Each cycle types `a`, Backspace, Enter and Backspace. It checks the visible text and verifies that the original value returns. The large file holds 299,914 characters.

Frame timing includes scheduling. It does not measure physical display time. [Raw timings](reports/live.json) also include the following frame. Small differences can be noise. Large pastes can still stall. Chromium's first layout of 10,000 lines took 386.1 ms even without the helper. Assigning a value is different from pasting through the clipboard.

## Color accuracy

The [scorer](checks/accuracy.py) compares actual shaped glyphs with Pygments 2.21.0, which reads the whole file. It splits font input at tabs and line breaks. It ignores spaces, groups values and types with keywords, and leaves calls unscored. It counts **characters**, so a long comment weighs more than a short one.

Each cell shows **precision / recall** in percent. Precision asks how much of the colored text matched the reference. Recall asks how much of the reference text got the color. Values round to one decimal place. The linked counts show small differences that round to 100%.

### Fresh test after the font rules were fixed

| Group | Demo defaults | Tintline defaults | Language setting | Setting and multiline hints |
| --- | ---: | ---: | ---: | ---: |
| Strings | 85.7 / 86.3 | 88.0 / 89.5 | 87.9 / 89.6 | 90.9 / 99.9 |
| Comments | 93.9 / 86.4 | 99.0 / 85.8 | 99.8 / 85.7 | 100.0 / 100.0 |
| Numbers | 96.4 / 73.9 | 97.0 / 96.3 | 96.5 / 96.3 | 98.9 / 96.3 |
| Keywords | 57.9 / 82.8 | 78.3 / 90.1 | 85.5 / 91.7 | 86.7 / 91.7 |

The [245-file test](reports/holdout.txt) covers 1,039,295 non-space characters. It contains 48 files each for C, C++, Python and Rust, 19 JavaScript files and 34 JSON files. No file matched an earlier sample by normalized content hash. The [selection script](checks/holdout.py) checks the five locked archives and uses complete printable ASCII files with tabs and line breaks, 128 to 65,536 bytes each. It normalizes line endings, removes duplicates and takes the first 48 per language in content hash order. This sample excludes non-ASCII text and three supported languages.

- The default demo found 830 more comment characters. It colored 9,215 extra characters as comments. Tintline colored 1,436 extra.
- The helper matched 164,712 of 164,755 comment characters with zero extras. All 43 misses came from one C++ line inside `#if 0`. The reference treats disabled code as a comment.
- The helper matched 119,613 of 119,708 string characters. Of the 11,912 extra string characters, 10,774 were on C or C++ preprocessor lines. The scorer excludes preprocessor tokens. The font gives quoted filenames a string color.
- The two helper implementations agreed on every marked range. Accuracy here measures the exported hints with the font. It does not measure browser pixels on every file.

### Development samples

These files helped refine the rules. They are useful for spotting regressions.

| Sample | Result |
| --- | --- |
| [24 files, eight languages](reports/comparison.txt) | The demo found 29,511 of 42,548 comment characters. Tintline found 32,214. Extra comment characters fell from 760 to 6. |
| [Same files with hints](reports/examples.txt) | All 42,548 comment characters matched. The helper also found 91,836 of 91,846 string characters. |
| [Earlier font with the same helper](reports/examples-0.1.0.txt) | Compared with 0.1.0, extra keyword characters fell from 4,400 to 2,221. Correct matches rose from 14,847 to 15,428. |
| [360 Python files](reports/library.txt) | Across 3,346,824 non-space characters in fontTools 4.69.1, adding hints raised string recall from 51.54% to 99.87%. It found 398,569 of 398,572 comment characters. Keyword precision rose from 83.81% to 92.39%. |
| [This project](reports/accuracy.txt) | On 60,805 non-space characters, string recall rose from 65.72% with language settings to 99.65% with hints. |
| [38 prose samples](checks/prose.txt) | Two phrases still triggered colors, `true blue` and `(or three)`. Scope the font to code or use `data-highlight="off"`. |

The 24 Pygments examples contain 257,248 non-space characters. Three files account for most comment text. JSON dominates the string count. The reports include per-language results. Go, SQL and TypeScript have small samples. A PostgreSQL dollar-quoted function body keeps the outer string color, even when a reference lexer interprets the code inside it.

### Lines starting with a star

An isolated `*` could be part of a comment or multiplication. The [stress check](reports/continuations.txt) compared the leading star with its whole-file context. It scored 185,979 positions after a line break, tab or start of input. It also tested 52 hand-written non-comment cases. This check only scores the star.

| Setting | Found out of 185,173 comment stars | Mistakes on 806 other stars | Mistakes on 52 controls |
| --- | ---: | ---: | ---: |
| Demo defaults | 165,392 | 18 | 42 |
| Tintline defaults | 131,417 | 2 | 2 |
| Tintline `data-comments="doc"` | 185,169 | 22 | 48 |

The default needs clues such as odd indentation and two words. Use the explicit setting only for known documentation blocks. The 6,107 distinct local files included 5,286 C++ files, 778 JavaScript files, 37 C files and six TypeScript files. Many were headers with repeated license notices. There were 16,063 unique text and label pairs. This development sample is heavily weighted toward those repeated lines.

## Compatibility and release checks

- 81 Python and 60 Bun tests passed. They cover all eight fonts, word boundaries, overlapping delimiters, character positions, palette contrast, scanner agreement and packaging.
- Core Text and HarfBuzz agreed on glyphs and positions in 485 runs using both static weights and three variable weights.
- Chromium, Firefox and WebKit rendered the colors with page scripts disabled. Tests included print, forced colors, palette changes, failed font loads, the offline examples and both subsets.
- The playground passed at 320, 390, 768 and 1,440 CSS pixels. Tests covered 10,001 rows, clipboard denial, draft recovery and a byte-for-byte ZIP download.
- Each engine ran 720 seeded edits and 50 attach and destroy cycles. The suite checked alignment, scrolling, selection, undo, composition events, programmatic changes and touch preview.
- All eight files passed OpenType Sanitizer 9.2.0. Offline FontBakery checks on the three desktop fonts yielded 240 passes, 108 skips, 12 warnings and zero errors or failures.
- Warnings cover zero-width marks in a fixed-width font, omitted glyph names, carons requiring manual review, static contour counts and a linear variable axis. Accents were visually checked across nine named weights.
- The release checks compared every archive entry with its source, checked hashes and installed the package offline. A separate strict TypeScript consumer compiled against the packed declarations.

### What remains unverified

- Touch and composition tests use browser simulation. No physical Windows, Android or iOS device, screen reader or real input method was tested.
- A WebKit stress test took about 54 seconds to insert 10,000 short lines with `keyboard.insert_text`. A 100,000-line run stalled and was stopped. This API sent separate paragraph events. Even a plain text box took about 2.5 seconds at 2,048 lines. A physical clipboard paste was not measured.
- Desktop editors and PDF tools may override colors. Font-only context can end at a line break, tab or fallback font.
- Even with hints, unusual escapes, regular expressions, interpolation and ambiguous names can get the wrong color. Use a language parser for exact syntax.

## Reproduce

Follow the [build instructions](README.md#build-from-source) and [browser setup](README.md#verify-changes) first. Use the same locked packages. The timing commands also run without the reference flags. The shaping test reads the matching WOFF2 beside the TTF for size information.

```sh
bun run release
bun run test:web
uv run --locked -m checks.benchmark --variable --samples 41 --reference .work/GeistMonoHighlight.ttf
uv run --locked -m checks.layout --samples 41 --reference .work/GeistMonoHighlight.woff2
uv run --locked -m checks.live_benchmark
uv run --locked -m checks.accuracy --project --auto
uv run --locked -m checks.accuracy --project
uv run --locked -m checks.accuracy --project --blocks
uv run --locked -m checks.accuracy --library --auto
uv run --locked -m checks.accuracy --library
uv run --locked -m checks.accuracy --library --blocks
```

For the extra tests, supply local copies of the files named below. Use the `sdist` URLs in [uv.lock](uv.lock) for Pygments and the five archives listed in [the fresh test](reports/holdout.txt). The comparison checks the reference TTF hash and probes the palette mapping before scoring. No source archive is executed. The leading-star check accepts local source directories. Its counts depend on the installed sources.

```sh
uv run --locked -m checks.holdout .work/qa-sources --reference .work/GeistMonoHighlight.ttf
uv run --locked -m checks.examples .work/pygments-2.21.0.tar.gz
uv run --locked -m checks.comparison .work/GeistMonoHighlight.ttf --archive .work/pygments-2.21.0.tar.gz
uv run --locked -m checks.continuations .work/browsers .work/uv-cache/archive-v0 .venv --reference .work/GeistMonoHighlight.ttf
git show 501d157:fonts/TintlineMono-Regular.ttf > .work/Tintline-v0.1.0.ttf
uv run --locked -m checks.examples .work/pygments-2.21.0.tar.gz --font .work/Tintline-v0.1.0.ttf
```

The first command below requires macOS and a Core Text build of `hb-shape`.

```sh
uv run --locked -m checks.coretext
for file in fonts/*.ttf fonts/*.woff2
do
  uv run --no-project --with opentype-sanitizer==9.2.0 -m ots "$file"
done
uv run --no-project --with fontbakery==1.1.0 fontbakery check-universal --skip-network fonts/TintlineMono-Regular.ttf fonts/TintlineMono-Bold.ttf
uv run --no-project --with fontbakery==1.1.0 fontbakery check-universal --skip-network fonts/TintlineMono-Variable.ttf
```
