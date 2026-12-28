# Tintline Mono

Tintline Mono colors code as you type. It works in a plain text box or a code block. The browser needs one font file and no highlighting script. Text remains editable, searchable and copyable.

[Playground](index.html) · [Font-only demo](downloads/TintlineMono-demo.html) · [Offline editor](downloads/TintlineMono-live.html) · [Download the family](downloads/TintlineMono.zip) · [Installation guide](INSTALL.md)

This is a public preview, version 0.2.0. It adapts the upright [Geist Mono](source/README.md) outlines. The family adds its own drawings, color palettes and OpenType rules. The work grew out of [Better Stack’s video](https://youtu.be/S16NiG5y6sw) about [Geist Mono Highlight](https://geist-mono-highlight.vercel.app/).

The full Regular web font is 51.9 KB. The variable web font is 83.8 KB. See the [performance and compatibility report](BENCHMARKS.md) for measurements and limits.

| What you need | What to load |
| --- | --- |
| Everyday code | One font and `tintline.css` |
| Starred documentation comments | The font recognizes common lines like ` * Read this`. Add `data-comments="doc"` for short lines or other indentation. |
| Published multiline code | [Generate HTML once](INSTALL.md#keep-multiline-examples-in-color) in JavaScript or Python. No browser script. |
| Editable multiline code | [Add the local editor helper](INSTALL.md#edit-across-lines) for desktop text boxes. |
| Touch screens | Edit normally, then choose [Preview](INSTALL.md#preview-on-touch-screens) to read multiline colors. |

## Use it

1. Extract the ZIP. Keep `fonts/`, `tintline.css` and `OFL.txt` together.
2. Open `example.html` or add this fragment to a page beside the stylesheet.

```html
<link rel="stylesheet" href="./tintline.css">
<pre class="tintline" data-palette="auto">return "return"; // return early</pre>
```

For a bundled website, import `tintline-mono/tintline.css` from the installed package. [Keep fonts separate](INSTALL.md#keep-font-downloads-separate) so browsers can fetch them on demand. Add `data-variable` for continuous weight control. For short ASCII-only snippets, use `data-subset="ascii"` to load the smallest font.

On the desktop, install the Regular and Bold TTF files or the Variable TTF. Select **Tintline Mono** or **Tintline Mono VF**. Enable contextual alternates if the app provides that option.

To share a portable code example, run the following from the font folder. The resulting HTML includes one embedded font, the stylesheet and the license.

```sh
uv run codeblock.py --standalone --language python --palette auto example.py > sample.html
```

## What ships

| Files | Use |
| --- | --- |
| Regular and Bold | Static weights 400 and 700 for browsers and desktop apps |
| Variable | A continuous 100 to 900 weight axis with nine named styles |
| ASCII and Latin | Small Regular web files for known character sets |
| Stylesheet | Six palettes, automatic light and dark mode, language hints and a plain-text switch |
| Optional HTML exporters | Build-time hints for multiline examples in nine languages |
| Optional live helper | Repaint the visible rows of a native text area when a token crosses lines |

The full faces cover 889 Unicode characters. They include Latin, Cyrillic, combining marks, box drawing and symbols. The advance is 600 units per 1,000-unit em, with zero-width marks. A slashed zero, a flagged one and distinct `I`, `l`, `i` and `j` help separate similar forms.

## How it works

```text
text -> strings and comments -> whole words -> numbers and calls
     -> nearby code context -> colored glyphs -> screen
```

The font uses OpenType contextual alternates (`calt`). A substituted letter can carry the current quote or comment state to its next neighbor. Subsequent rules recognize whole tokens and check nearby code before coloring ambiguous words.

Each color glyph points to the original outline and a palette entry. A monochrome fallback keeps the same letter and width. The font has no embedded executable code. The separate helper can track comments and strings across lines in the playground.

The rules see only the text that an app sends to the font at once. Line breaks, tabs, script changes and fallback fonts can interrupt a string or comment. Regular expressions, interpolation, plain English and ambiguous names can receive the wrong colors. Some apps disable font features or override the colors.

Use [`data-language`](INSTALL.md#select-language-keywords) to choose the vocabulary for a single language. For static pages, [the optional exporter](INSTALL.md#keep-multiline-examples-in-color) handles more of these boundaries. Use a language parser for exact syntax.

## Build from source

Use Python 3.12 or later, uv and Bun. The source font and dependency locks are included. No font download is needed.

```sh
uv sync --locked
bun install --frozen-lockfile --ignore-scripts
bun run release
```

The release command rebuilds the fonts, checks formatting and lint, runs the tests and packs the local package. It also verifies the archives and tests an offline installation using Bun 1.5. For a font-only build, run `uv run --locked build.py`.

| Output | Purpose |
| --- | --- |
| `downloads/TintlineMono.zip` | Fonts, stylesheets, license, guide, no-script demo, optional helper and Python exporter |
| `downloads/TintlineMono-demo.html` | Shareable, editable offline demo with the full Regular font |
| `downloads/TintlineMono-live.html` | One-file editor with multiline colors on desktop and a preview on touch screens |
| `downloads/SHA256SUMS` | Checksum for the download |
| `dist/TintlineMono-site.zip` | Static website with a playground and local download links |
| `dist/tintline-mono-0.2.0.tgz` | Local package with editor and static rendering modules plus TypeScript declarations |
| `dist/SHA256SUMS` | Checksums for the verified package and site ZIP |

To host the site, extract only the site ZIP into a static hosting directory. Serve the WOFF2 files as `font/woff2`. The site uses relative paths and needs no server-side code. The release command does not publish anything.

## Verify changes

```sh
bun run check
bun run test
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.work/browsers"
uv run --locked playwright install --only-shell chromium firefox webkit
bun run test:web
uv run --locked -m checks.benchmark
uv run --locked -m checks.layout
uv run --locked -m checks.live_benchmark
uv run --locked -m checks.accuracy --project --blocks
uv run --locked -m checks.accuracy --library
```

On macOS, run `uv run --locked -m checks.coretext` with a Core Text enabled `hb-shape` on the path. Browser tests use local files and a temporary loopback server, which closes when the tests finish.

The [test report](BENCHMARKS.md#reproduce) has the commands for comparing local fonts and testing additional source files. These checks keep the comparison fonts and sample code out of the release.

## License and credits

Use, study, modify and redistribute the family under the [SIL Open Font License 1.1](OFL.txt). Personal and commercial use are welcome. Include the license when sharing the fonts. Do not sell the fonts by themselves.

The [original source and license](source/README.md) are included for reproducibility. The reference highlighting font and video are outside the distribution.
