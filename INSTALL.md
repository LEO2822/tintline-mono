# Tintline Mono

Tintline Mono is a monospaced font that colors code as you type. Open `example.html` to try it offline.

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

The stylesheet requests a weight only when used. To use a smaller cut, replace the Regular URL in the stylesheet. Choose a single cut per block. Mixing fonts can interrupt a string or comment. Avoid tools that remove layout or color tables.

Add `data-variable` to use the variable font. Set any CSS weight from 100 to 900, including intermediate values.

```html
<pre class="tintline" data-palette="clay" data-variable style="font-weight: 545">return 42;</pre>
```

### Choose colors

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
| `data-comments="python"` | `ss01` | Treat `#` as a comment and `//` as division. |
| `data-comments="c"` | `ss02` | Treat `//` and `/*` as comments. Keep `#` and `--` as code. |
| `data-comments="rust"` | `ss02` and `ss05` | Use C comments. Distinguish lifetimes and loop labels from character literals. |
| `data-comments="sql"` | `ss03` | Treat `--` and `/*` as comments. Use standard SQL quoting without backslash escapes. |
| `data-comments="continue"` | `ss04` | Start this line inside a block comment until the first `*/`. |

For the last setting, mark each continuation line separately in preformatted text. It works even if the app shapes lines independently.

```html
<pre class="tintline">/* start
<span class="tintline" data-comments="continue">still a comment</span>
<span class="tintline" data-comments="continue">*/ return 42;</span></pre>
```

## On the desktop

1. Install the Regular and Bold TTF files, or install the Variable TTF for continuous weight control.
2. Select **Tintline Mono** or **Tintline Mono Variable** in your app.
3. Enable contextual alternates (`calt`) if your app offers that setting.

Apps need OpenType color layers and contextual alternates to show the colors. Other apps can display the same outlines in one color. Editors often apply their own syntax colors or split the text. Test a plain text field first.

## Limits

This is a visual aid. It cannot validate code. The font reads only a continuous run of text. A new line, tab, style, script change or missing character can reset the context. Use spaces and avoid soft wrapping when preserving context matters.

The rules can miss nested comments, interpolation, regular expressions, unusual escapes, language-specific names and words with no visible code context. Ordinary words can get colors in prose. Apply the font to code. Use a parser when you need exact language semantics.

## License

The SIL Open Font License 1.1 permits personal and commercial use. Include `OFL.txt` when sharing the fonts. You may bundle them with products. You may not sell the fonts by themselves. Tintline Mono adapts the upright Geist Mono outlines. It includes its own drawings and highlighting rules.
