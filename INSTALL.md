# Tintline Mono

Tintline Mono is a monospaced font that colors code as you type. Open `example.html` for the font alone. Open `live.html` for editable multiline examples. Both work offline.

To check a download on macOS, save `SHA256SUMS` next to the ZIP.

1. Run `shasum -a 256 --ignore-missing -c SHA256SUMS` in that folder.
2. Confirm that the output includes `TintlineMono.zip: OK`. The list also covers optional downloads.
3. Extract the ZIP and run `shasum -a 256 -c FILES.sha256` inside the extracted folder.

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
bun add ./tintline-mono-0.4.0.tgz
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
| `data-comments="python"` | `ss01` | Use Python keywords and common types. Recognize `#` comments and `//` division. |
| `data-comments="c"` | `ss02` | Treat `//` and `/*` as comments. Keep `#`, `--` and uppercase SQL identifiers as code. |
| `data-comments="rust"` | `ss02` and `ss05` | Use C comments. Distinguish lifetimes and loop labels from character literals. |
| `data-comments="sql"` | `ss03` | Use SQL keywords in any case, `--` and `/*` comments, and standard SQL quotes without backslash escapes. |
| `data-comments="doc"` | `ss02` and `ss08` | Color a leading `* `, a blank `*` line or a closing `*/` in a documentation block. Ignore leading spaces. |
| `data-comments="continue"` | `ss04` | Start this line inside a block comment until the first `*/`. |

For the last setting, mark each continuation line separately in preformatted text. It works even if the app shapes lines independently.

```html
<pre class="tintline">/* start
<span class="tintline" data-comments="continue">still a comment</span>
<span class="tintline" data-comments="continue">*/ return 42;</span></pre>
```

The font can recognize a closing `*/` and lines like ` * Read this` or `   * @param size`. It looks for an odd number of leading spaces, a star and another clue such as two words. This works best with two or four spaces per indent. A tab can reset the count. A bullet or a line like ` * @taxrate` can still look like a comment. The Python and SQL settings disable the guess for spaced stars.

Choose `data-comments="doc"` for short lines, even indentation or no leading spaces. You can combine it with `data-language="javascript"`, `typescript`, `c`, `cpp`, `go` or `rust`. This setting can mistake a line like `* rate` for a comment. Use it only for code with starred comments.

### Select language keywords

Set `data-language` on the code block or text box. The font can filter keywords even when JavaScript is disabled. For example, `string` is a type in TypeScript and can stay a plain name in JavaScript.

```html
<pre class="tintline" data-language="typescript" data-palette="paper">const name: string = "Ada";</pre>
```

| Language | OpenType features |
| --- | --- |
| `javascript` | `ss02` and `ss09` |
| `typescript` | `ss02` and `ss10` |
| `c` | `ss02` and `ss11` |
| `cpp` | `ss02` and `ss12` |
| `go` | `ss02` and `ss13` |
| `rust` | `ss02` and `ss05` |
| `python` | `ss01` |
| `sql` | `ss03` |
| `json` | `ss02` |

The word lists cover common keywords, built-in types and values. They cannot check declarations, scope or valid syntax. Leave `data-language` off for mixed code.

### Edit across lines

Keep both `tintline-live` files beside `tintline.css`. The optional helper runs offline and keeps the browser's text box on phones and desktops.

```html
<link rel="stylesheet" href="tintline.css">
<link rel="stylesheet" href="tintline-live.css">
<script src="tintline-live.js" defer></script>
<div class="tintline-live">
  <textarea class="tintline" data-palette="ink" data-comments="c"
    data-language="javascript" data-multiline="on" wrap="off" spellcheck="false"
    autocapitalize="off" autocorrect="off" writingsuggestions="false"
    aria-label="Source" rows="6" style="font-size:16px; line-height:24px">/* A comment
return 42;
*/ return 42;</textarea>
</div>
```

Keep the wrapper around the text box. Choose a palette and a fixed whole-pixel line height. Keep scrolling inside the field. Use plain text and escape `&`, `<` and `>` when inserting source into HTML.

| `data-language` | `data-comments` for font-only use |
| --- | --- |
| `javascript`, `typescript`, `c`, `cpp`, `go`, `json` | `c` |
| `python`, `rust`, `sql` | Same as the language |
| `mysql` | `sql` |

Use `sql` for standard quotes and PostgreSQL dollar quotes. Choose `mysql` for default MySQL backslash escapes, backtick identifiers and `#` comments. In `mysql`, `a--b` stays code.

The live helper and both HTML exporters understand this distinction. The font alone uses the same SQL rules for both. The helper does not read server settings such as `ANSI_QUOTES` or `NO_BACKSLASH_ESCAPES`. It colors the contents of executable comments as comments.

The script finds existing fields when it loads. For a field added later, call `Tintline.attach(field)`. Calling it again returns the same controller.

```js
const editor = Tintline.attach(field);
field.value = nextSource;
// When removing the editor
editor.destroy();
```

Typing, pasting, undo, scrolling, form resets, `field.value = ...` and `field.setRangeText()` update on the next frame. The helper watches these two APIs on the attached field only. `destroy()` restores the previous behavior.

Use `editor.refresh()` for an immediate redraw, after a layout change or when a framework bypasses the field's setter. Call it inside the same animation frame if you update the value there. Otherwise the previous text can remain visible for one frame. Destroy and attach again if you change wrappers.

With a bundler, import both stylesheets and `{ attach }` from `tintline-mono/live`. If a framework manages the field, call `attach(field)` after it mounts and `destroy()` when it unmounts. Omit the classic script in that setup.

`editor.active` reports whether the extra layer is visible. Set `data-multiline="off"` to use only the font. Set `data-highlight="off"` for plain text.

The helper draws only visible lines and a few nearby rows. The original field handles selection, copying, form submission and undo. The extra layer stays hidden from assistive technology.

The helper steps aside for ordinary text, desktop input composition, right-to-left text, wrapping and unsupported layouts. Print and forced colors use plain text. Avoid transitions, transforms, text shadows, custom selection rules and color overrides on the field.

The live layer accepts up to 524,288 UTF-16 units, 25,000 rows and 8,192 units per line. It tracks at most 25,000 marked strings or comments. The visible rows can contain up to 65,536 units and 1,000 marked ranges. Above those limits the original field stays editable with font-only colors.

### Work with large files

Open `live.html` for the ready-made editor. It works offline. Copy your text before closing the page.

For large text boxes, replace `tintline-live.js` with `tintline-editor.js` in the example above. Keep both stylesheets. Load only one script per page. With a bundler, import `attach` from `tintline-mono/editor`.

The larger helper checks changed text first and reuses the rest when the syntax still matches. It finishes longer scans between frames. During a scan the original text stays visible. Large pastes can still take time in the browser's text box.

### Opt in to faster pastes

Use this option for a standalone editor. Keep the normal text box for forms, framework controls, placeholders, or code that reads `.value`.

```html
<link rel="stylesheet" href="tintline.css">
<link rel="stylesheet" href="tintline-live.css">
<script src="tintline-editor.js" defer></script>
<style>
  #source {
    display: block;
    box-sizing: border-box;
    width: 100%;
    height: 360px;
    overflow: auto;
    white-space: pre;
    overflow-wrap: normal;
    font-size: 16px;
    line-height: 24px;
    padding: 12px;
    margin: 0;
  }
</style>
<div class="tintline-live">
  <textarea id="source" class="tintline" data-fast-paste data-palette="ink"
    data-language="javascript" wrap="off" spellcheck="false"
    aria-label="Source">/* Paste code here */</textarea>
</div>
```

Use a fixed height. The faster field ignores `rows`. The automatic script can replace this text box with an editable plain-text `pre` before editing starts. It requires a fine pointer and a browser that identifies itself as Chromium through user agent client hints. Other browsers keep the original text box.

Read the field after the script loads. `sourceText` supports both kinds of field. It returns `null` for unsupported markup. Leave that markup intact.

```js
const field = document.getElementById("source");
const text = Tintline.sourceText(field);
```

For a manually created `pre`, set `contenteditable="plaintext-only"`, `role="textbox"` and `aria-multiline="true"`. Give it an accessible name. Call `sourceText(field)` before attaching. If it returns `null`, use a text box instead.

### Preview on touch screens

The offline editor and playground turn on multiline colors as you type. The phone keyboard controls composition, selection and undo. Turn off **Multiline** to compare. Tap **Preview** for a read-only view and **Edit** to return to your text.

On your site, add `data-multiline="on"` to the text box to enable live colors on touch-first devices. Without it, phones keep font-only colors. The helper pauses during swipes and resumes after scrolling stops. It uses font-only colors above 65,536 UTF-16 units on phones. Most characters count as one unit. Many emoji count as two.

On your own site, call `Tintline.preview` on demand. Give the target `pre` the same `tintline` class, language and palette as the text box.

```js
const preview = Tintline.preview(field.value, field.dataset.language);
target.replaceChildren(preview ?? field.value);
```

It returns a document fragment made from text and spans. It never interprets the code as HTML. It returns `null` above 65,536 UTF-16 units or 1,000 marked regions. The example falls back to the font alone. With a bundler, import `{ preview }` from `tintline-mono/live`.

### Keep multiline examples in color

For published code, generate HTML once. The page needs only the base stylesheet and font. With the JavaScript package, use this during the build.

```js
import { renderCode } from "tintline-mono/render";
const html = renderCode(source, "javascript", "auto");
```

### Parse difficult code

For a single example, open the separate `TintlineMono-precision.html` download in a browser. It keeps the text on your device.

1. Choose the language. On a phone, tap **Edit** and leave **Live color** on.
2. Type or paste code. A comment starting with `/*` in JavaScript stays gray across lines in the Ink palette.
3. Tap **Preview** on a phone. Wait for **Ready to save**.
4. Pick a palette and select **Save HTML**.

```text
Type -> quick colors -> pause for a deeper check -> Preview -> Save HTML
```

The phone keyboard controls the text, selection and undo. A local helper colors unfinished code.
After a 180 ms pause, it checks the structure again. This check waits for the keyboard to finish composing a word.
Preview checks the whole example before enabling Save. No internet connection or extra installation is required.

The editor shows one pane at a time up to 48rem wide, or up to 32rem high with a coarse pointer.
On larger screens, the source and preview appear side by side. The source stays plain.

On supported phones the browser colors the text directly. Older browsers can show a read-only color layer over the text box.
That layer pauses during swipes, with right-to-left text or if the two layers no longer align.
Turn off **Live color** to type in plain text. The editor also respects forced system colors.

Live color handles up to 16,384 UTF-16 units and 1,000 colored ranges. Preview allows 65,536 units and 10,000 ranges.
Most characters use one unit. Many emoji use two. Large or incomplete examples may show simpler colors.

The saved page includes the text, colors, font and license. It works offline with scripts disabled. Copy your edits before reloading or closing. The editor has no draft storage.

To test a phone, open **Check this browser** and choose **Run checks**. This tests the font load and six built-in examples. Compare the colors of `return` and `42` in the sample to check the font alone.

If the parser stops, you can still edit and copy your code. A basic preview uses the font's own rules and may give simpler colors. Try a shorter section or check the language. Choose JSX or TSX for components, even in a `.js` file.

### Use the parser in a site build

Download `tintline-precision.mjs` separately from the site. It runs locally during a site build. Include `tintline.css` and `tintline-tokens.css` on the published page. Readers only need the HTML, CSS and font.

```js
import { parseCode, renderTokens } from "./tintline-precision.mjs";

function codeBlock(source, language) {
  let tokens;
  try {
    tokens = parseCode(source, language);
  } catch (error) {
    if (!(error instanceof SyntaxError || error instanceof RangeError)) throw error;
    tokens = []; // Keep incomplete or overly complex examples plain.
  }
  return renderTokens(source, tokens, "auto");
}
```

Choose `javascript`, `typescript`, `jsx`, `tsx`, `python` or `rust`. Use `typescript` for angle-bracket casts. Use `tsx` for typed components.

For TypeScript projects, put `tintline-precision.d.mts` beside `tintline-precision.mjs`. Import from the `.mjs` file as shown above. The type file adds no browser code.

The parser understands nested expressions and multiline strings. It does not check types or resolve names. A successful parse cannot guarantee every color.

Pass valid Unicode text. The renderer rejects NUL and lone UTF-16 surrogates because HTML cannot preserve them. Both renderers normalize line endings to LF.

It accepts up to 65,536 UTF-16 units and 10,000 colored ranges. The default time budget is 300 ms. Deep nesting, including repeated brackets inside strings, can trigger an earlier stop. For interactive use, run the parser in a worker with a timeout.

The parser module bundles Lezer. Keep the license notices in the file if you redistribute it.

### Use an existing parser

If your tools already identify words and strings, pass their colors to `renderTokens`. Load `tintline.css` and `tintline-tokens.css` on the page.

```js
import { renderTokens } from "tintline-mono/render";

const html = renderTokens("let value = 12", [
  [0, 3, "keyword"],
  [12, 14, "number"],
], "auto");
```

Each entry holds the start, the end and a role. Count UTF-16 units in the original text, as in JavaScript's `slice`. The end is excluded.

The seven roles are `keyword`, `string`, `comment`, `number`, `call`, `type` and `value`. Unmarked text keeps the normal text color.

Supply ordered ranges that do not overlap. The renderer rejects invalid roles, split characters, split CRLF pairs, NUL and lone surrogates. It escapes HTML and converts line endings to LF.

### Export with Python

The optional `codeblock.py` tool prepares static HTML before you publish. It needs Python 3.12 or later and no external packages.

```sh
uv run codeblock.py --language python --palette ink example.py -o example-fragment.html
```

Include the fragment in a page with `tintline.css`. The tool escapes HTML and marks strings and comments that contain tabs, line breaks or non-ASCII characters. The font handles the remaining text. There is no client script.

To share a single file, run this from the extracted font folder.

```sh
uv run codeblock.py --standalone --language python --palette auto example.py -o example-offline.html
```

The resulting page needs no installation or network. It includes the stylesheet, the license and one font. ASCII text gets the ASCII cut. Latin-1 text gets the Latin cut. Other input gets Regular. Characters outside the family still need a local fallback font.

The exporters and live helper recognize Python triple quotes, JavaScript templates, common regular expressions, Rust and C++ raw strings, and PostgreSQL dollar quotes. Rust and PostgreSQL comments can nest. A dollar-quoted function body keeps the outer string color.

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
