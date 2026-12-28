# Tintline Mono

Tintline Mono is a monospaced font that colors code as you type. Open `example.html` to try it offline.

To check the download, save `SHA256SUMS` next to the ZIP. Run `shasum -a 256 -c SHA256SUMS` in that folder. After extraction, run `shasum -a 256 -c FILES.sha256` inside the extracted folder.

## On the web

1. Keep `fonts/`, `tintline.css` and `OFL.txt` together.
2. Link the stylesheet from your HTML.
3. Apply the `tintline` class to a code block or a text box.

```html
<link rel="stylesheet" href="./tintline.css">
<pre class="tintline" data-palette="ink">return "return"; // return early</pre>
<textarea class="tintline" data-palette="paper" spellcheck="false" wrap="off"></textarea>
```

For a bundled site, import `tintline-mono/tintline.css` from the installed package. Keep the font paths relative to the CSS file. Serve WOFF2 files as `font/woff2`.

### Keep font downloads separate

Some bundlers embed every font inside the stylesheet. With Bun 1.5, use the `copy` loader to keep separate, cacheable files.

```sh
bun add ./tintline-mono-0.1.0.tgz
```

Add the following line to `page.css`.

```css
@import "tintline-mono/tintline.css";
```

Build the stylesheet and keep the generated web fonts beside it.

```sh
bun build page.css --outdir web --minify --loader .woff2:copy
```

The ZIP already contains a standalone stylesheet. You can link it directly without a package manager.

### Pick a file

| File | Best for |
| --- | --- |
| TintlineMono-Regular.woff2 | Default web font with the full character set |
| TintlineMono-Bold.woff2 | Bold text at weight 700 |
| TintlineMono-Variable.woff2 | One file for every weight from 100 to 900 |
| TintlineMono-Latin.woff2 | Smaller Regular with Latin-1, selected marks and punctuation |
| TintlineMono-ASCII.woff2 | Printable ASCII only, for tightly controlled samples |
| TintlineMono-Regular.ttf and TintlineMono-Bold.ttf | Desktop installation |
| TintlineMono-Variable.ttf | Desktop apps with variable weight controls |

The stylesheet requests only the faces you use. For a smaller Regular file, add `data-subset="ascii"` or `data-subset="latin"`. Choose a single cut per block. A missing character can switch fonts and interrupt a string or comment. Use the full font for arbitrary input.

```html
<pre class="tintline" data-subset="ascii" data-palette="auto">const n = 42;</pre>
```

Add `data-variable` to use the full variable font. This takes priority over `data-subset`. Set any CSS weight from 100 to 900, including intermediate values.

```html
<pre class="tintline" data-palette="clay" data-variable style="font-weight: 545">return 42;</pre>
```

### Choose colors

Set `data-palette="auto"` to follow the device theme. The stylesheet switches between Paper and Ink without a script.

The default palette is Duplex. It targets pure white or pure black. Set `data-palette` to `paper`, `ink`, `clay`, `lagoon` or `signal` for a matching background. Use `data-highlight="off"` for plain text or code that already has colors. Print and forced-color modes use plain text.

Palette slots 0 through 6 control keywords, strings, comments, numbers, calls, types and literal values, in that order. For a custom theme, use CSS.

```css
@font-palette-values --my-theme {
  font-family: "Tintline Mono";
  base-palette: 1;
  override-colors: 0 #942054, 1 #14644a;
}
pre.tintline { font-palette: --my-theme; background: white; color: #18181a; }
```

### Resolve ambiguous comments

The default rules need no language setting. For a known language, set one of these optional attributes on the same element.

| Attribute | OpenType setting | Effect |
| --- | --- | --- |
| `data-comments="python"` | `ss01` | Treat `#` as a comment and `//` as division. Keep uppercase SQL words as identifiers. |
| `data-comments="c"` | `ss02` | Treat `//` and `/*` as comments. Keep `#`, `--` and uppercase SQL identifiers as code. |
| `data-comments="rust"` | `ss02` and `ss05` | Use C comments. Distinguish lifetimes and loop labels from character literals. |
| `data-comments="sql"` | `ss03` | Recognize keywords in any case. Use `--` and `/*` comments and standard SQL quoting without backslash escapes. |
| `data-comments="continue"` | `ss04` | Start this line inside a block comment until the first `*/`. |

For the last setting, mark each continuation line separately in preformatted text. It works even if the app shapes lines independently.

```html
<pre class="tintline">/* start
<span class="tintline" data-comments="continue">still a comment</span>
<span class="tintline" data-comments="continue">*/ return 42;</span></pre>
```

### Keep multiline examples in color

The optional `codeblock.py` tool prepares static HTML before you publish. It needs Python 3.12 or later and no external packages.

```sh
uv run codeblock.py --language python --palette ink example.py > example-fragment.html
```

Include the fragment in a page with `tintline.css`. The tool escapes HTML and marks strings and comments that contain tabs, line breaks or non-ASCII characters. The font handles the remaining text. There is no client script.

To share a single file, run this from the extracted font folder.

```sh
uv run codeblock.py --standalone --language python --palette auto example.py > example-offline.html
```

The resulting page needs no installation or network. It includes the stylesheet, the license and one font. ASCII text gets the ASCII cut. Latin-1 text gets the Latin cut. Other input gets Regular. Characters outside the family still need a local fallback font.

Use `--language` with `python`, `javascript`, `typescript`, `rust`, `go`, `sql`, `c`, `cpp` or `json`. The scanner handles common comments, Python triple quotes, JavaScript template strings, Rust and C++ raw strings, and PostgreSQL dollar quotes. It also marks nested Rust and SQL comments. Complex interpolation, custom delimiters and regular expressions can confuse it. Use a parser if you need exact results.

You can also add the spans directly inside a `tintline` element.

```html
<pre class="tintline" data-palette="paper"><span data-tintline="comment">/* headline
   return here is a comment */</span>
return 42;</pre>
```

Use `data-tintline="string"` for uninterrupted string color. These hints work on static HTML. A native text box cannot contain spans.

## On the desktop

1. Install the Regular and Bold TTF files, or install the Variable TTF for continuous weight control.
2. Select **Tintline Mono** or **Tintline Mono VF** in your app.
3. Enable contextual alternates (`calt`) if your app offers that setting.

Apps need OpenType color layers and contextual alternates to show the colors. Other apps can display the same outlines in one color. Editors often apply their own syntax colors or split the text. Test a plain text field first.

## Limits

This is a visual aid. It cannot validate code. The font reads only a continuous run of text. A new line, tab, style, script change or missing character can reset the context. Use spaces and avoid soft wrapping when preserving context matters.

The rules can miss nested comments, interpolation, regular expressions, unusual escapes, language-specific names and words with no visible code context. Ordinary words can get colors in prose. Apply the font to code. Use a parser when you need exact language semantics.

## License

The SIL Open Font License 1.1 permits personal and commercial use. Include `OFL.txt` when sharing the fonts. You may bundle them with products. You may not sell the fonts by themselves. Tintline Mono adapts the upright Geist Mono outlines. It includes its own drawings and highlighting rules.
