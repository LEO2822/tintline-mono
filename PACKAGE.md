# Tintline Mono

A self-hosted font that colors code in a text box or code block. Your text stays editable and copyable. The font works without JavaScript.

Open the [font example](example.html) or the [multiline editor](live.html) inside the installed package. Both work offline.

## Use on a website

Install the local package from the folder containing the archive.

```sh
bun add ./tintline-mono-0.4.0.tgz
```

Import the stylesheet in your site's CSS.

```css
@import "tintline-mono/tintline.css";
```

Add the class to your code.

```html
<pre class="tintline" data-palette="auto">return "hello";</pre>
```

[Keep the font files separate](INSTALL.md#keep-font-downloads-separate) so browsers load only the files they need.

## Keep colors across lines

The font alone can lose track of strings and comments at line breaks. Use one of these options for multiline code.

- [Published examples](INSTALL.md#keep-multiline-examples-in-color) can use `tintline-mono/render` at build time.
- [Editable code](INSTALL.md#edit-across-lines) can use `tintline-mono/live` with `tintline-mono/tintline-live.css`. Add `data-multiline="on"` for phone keyboards.
- [Large files](INSTALL.md#work-with-large-files) can use `tintline-mono/editor` with the same stylesheet.

These helpers handle common syntax in nine languages. They can miss ambiguous code. Keep a parser for syntax validation.

See the [installation guide](INSTALL.md) for desktop fonts, palettes, touch screens and limits. Keep the [font license](OFL.txt) with the files when sharing them.
