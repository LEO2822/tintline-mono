# Tintline Mono 0.1.0 test report

The full Regular web font is 51,228 bytes. The variable web font is 84,076 bytes. A controlled ASCII example can use 17,216 bytes. For arbitrary editable text, choose Regular or Variable.

These local measurements cover the fonts in revision `ffedf1b` on 28 December 2026. The machine used an Apple M4 Max with macOS 27.3 on arm64. Timing depends on the device, browser, text and settings.

## Download and layout

| Font | WOFF2 bytes | TTF bytes | Mapped characters | Glyphs | Substitution lookups |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tintline Mono Regular | 51,228 | 270,760 | 889 | 5,743 | 46 |
| Tintline Mono Variable | 84,076 | 373,556 | 889 | 5,743 | 46 |
| Geist Mono Highlight | 857,216 | 6,601,704 | 892 | 49,563 | 3,603 |

The [reference demo](https://geist-mono-highlight.vercel.app/) supplied the comparison files. [Raw shaping measurements](reports/shaping.json) include their checksums. No reference font is distributed here.

The feature sets differ. Tintline uses hand-written context rules and a weight axis on the variable file. The reference exposes theme and depth axes. Both used their default highlighting and default axis values. File sizes and timing do not measure equivalent language accuracy.

The code sample contains 42 lines and 1,374 characters across eight languages. Every line is shaped independently. Each table entry below is the median time in milliseconds per complete pass.

| Font | Mixed sample | Long code | Quoted string | Identifier |
| --- | ---: | ---: | ---: | ---: |
| Tintline Regular, colors off | 0.037 | 0.024 | 0.022 | 0.023 |
| Tintline Regular | 0.244 | 0.315 | 0.251 | 0.283 |
| Tintline Variable | 0.241 | 0.321 | 0.256 | 0.283 |
| Geist Mono Highlight | 34.546 | 49.969 | 9.768 | 9.403 |

The three stress inputs each contain 2,000 characters on one line. The mixed sample had 95th percentile times of 0.255 ms for Regular and 0.245 ms for Variable. The reference measured 36.418 ms.

The test used Python 3.15.3, uharfbuzz 0.57.0 and HarfBuzz 15.0.0. It loaded the TTF once, ran four warm-ups, then measured 41 batches. Each pass creates text buffers, guesses text properties and shapes glyphs. It excludes loading, rendering pixels and editor input.

## Browser results

This second test replaced the full text of a preformatted block and forced a layout. Each row had a changing five-digit prefix and a space, for 1,626 characters per pass. The font was loaded from WOFF2 before timing. A separate pixel check confirmed actual color output.

| Browser engine | Regular | Variable | Reference |
| --- | ---: | ---: | ---: |
| Chromium 161 | 0.306 ms | 0.308 ms | 39.900 ms |
| Firefox 162 | 0.312 ms | 0.469 ms | 35.000 ms |
| WebKit 27.2 | 0.078 ms | 0.094 ms | 2.500 ms |

These are medians of 41 batch averages. [Raw layout measurements](reports/layout.json) include exact versions, batch sizes and 95th percentiles. Caches and timer precision differ across engines. The results exclude downloads, painting and keystroke latency. A large paste can take longer even with system fonts.

## Where the colors match

The [small sample](checks/corpus.txt) includes JavaScript, TypeScript, Python, Rust, SQL, C, Go and JSON. With language settings, all 97 string characters and 70 comment characters matched the independent lexers. Keyword precision was 96.70% and recall was 93.61%.

The larger check adds the font generator, exporter, release code, playground script and package manifest. It includes 43,780 non-space characters, with many multiline strings containing code. This is a development sample. It cannot establish accuracy on arbitrary projects.

Each cell shows **precision / recall**. Precision is the share of assigned colors that matched the lexer. Recall is the share of the lexer's characters the font found.

| Group | Font alone | Language setting | Setting and HTML exporter |
| --- | ---: | ---: | ---: |
| Strings | 94.18% / 71.40% | 94.18% / 71.40% | 95.41% / 99.60% |
| Comments | 97.59% / 100% | 99.13% / 100% | 100% / 100% |
| Numbers | 95.46% / 99.46% | 95.46% / 99.46% | 99.64% / 99.46% |
| Keywords, types and values | 59.41% / 98.84% | 68.96% / 98.84% | 83.56% / 98.84% |

The [accuracy check](checks/accuracy.py) reads the shaped glyphs and compares them with Pygments 2.21.0. It splits at tabs and line breaks. It measures character agreement and does not score calls separately. It groups types and literal values with keywords. Pygments can classify those names differently. See the [counts and commands](reports/accuracy.txt).

Line resets explain much of the difference for strings. A font cannot inspect text that the app sends separately. For published code, the exporter can mark a whole string or comment before the browser lays it out.

Two of the [38 prose checks](checks/prose.txt) still trigger keyword or value colors. Parentheses can suggest code, and `true` can mean a literal. Keep the font scoped to code and use `data-highlight="off"` for prose.

## Compatibility and release checks

* The unit suite covers all eight fonts, the word list, more than 10,000 delimiter combinations, long input, character positions, palette contrast and packaging.
* Core Text and HarfBuzz agreed on glyphs and drawn positions in 330 runs across both static styles and three variable weights.
* All three browser engines rendered the exported colors with page scripts disabled. The tests also cover plain print output, forced colors, theme changes, the offline demo and both subsets.
* The playground passed at 320, 390, 768 and 1,440 CSS pixels. Tests include 10,001 rows, clipboard denial, draft recovery and the HTTP download.
* The three desktop files passed OpenType Sanitizer. FontBakery's offline universal checks had 240 passes, 108 skips, 12 warnings and zero errors or failures. No network checks were run.
* The remaining warnings concern zero-width marks in a fixed-width font, omitted glyph names, manual caron checks, contour counts in static outlines and a linear variable axis. The accented forms were checked visually across the nine named weights.
* No physical Windows, Android or iOS device was tested. Desktop editors and PDF tools may apply their own colors or omit color layers. Check the intended application before a broad deployment.

## Reproduce

Follow the [build instructions](README.md#build-from-source). The timing commands run without a comparison file. To reproduce the reference columns, supply matching local files via `--reference`. The first command takes a TTF. The second takes a WOFF2.

```sh
uv run --locked -m checks.benchmark --variable --samples 41
uv run --locked -m checks.layout --samples 41
uv run --locked -m checks.accuracy --project --auto
uv run --locked -m checks.accuracy --project
uv run --locked -m checks.accuracy --project --blocks
uv run --locked -m checks.coretext
uv run --no-project --with fontbakery==1.1.0 fontbakery check-universal --skip-network fonts/TintlineMono-Regular.ttf fonts/TintlineMono-Bold.ttf
uv run --no-project --with fontbakery==1.1.0 fontbakery check-universal --skip-network fonts/TintlineMono-Variable.ttf
```
