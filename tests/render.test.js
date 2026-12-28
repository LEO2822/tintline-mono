import { expect, test } from "bun:test";
import { renderCode } from "../web/render.js";

test("static HTML keeps code as escaped text", () => {
  const html = renderCode(
    "/*\r\n</span><img onerror=oops>\r*/\nreturn a < b && b > c;",
    "javascript",
    "clay",
  );
  expect(html).toBe(
    '<pre class="tintline" data-comments="c" data-language="javascript" data-palette="clay"><code><span data-tintline="comment">/*\n&lt;/span&gt;&lt;img onerror=oops&gt;\n*/</span>\nreturn a &lt; b &amp;&amp; b &gt; c;</code></pre>',
  );
});
test("reject attribute injection and unexpected options", () => {
  for (const bad of [null, ["sql"], "constructor", "toString", 'ink" onload="x', ""]) {
    expect(() => renderCode("return", bad)).toThrow();
    expect(() => renderCode("return", "rust", bad)).toThrow();
  }
});
