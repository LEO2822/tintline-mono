import { expect, test } from "bun:test";
import { renderCode, renderTokens } from "../web/render.js";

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
    expect(() => renderTokens("x", [[0, 1, bad]])).toThrow();
    expect(() => renderTokens("x", [], bad)).toThrow();
  }
});

test("supplied colors never create markup or change the program", () => {
  const text = '🦀\r\nlet x = "</code><script> &";\u202e';
  const html = renderTokens(text, [
    [0, 2, "comment"],
    [4, 7, "keyword"],
    [12, text.length - 2, "string"],
  ]);
  expect(html).toBe(
    '<pre class="tintline" data-highlight="tokens" data-palette="ink"><code><span data-token="comment">🦀</span>\n<span data-token="keyword">let</span> x = <span data-token="string">"&lt;/code&gt;&lt;script&gt; &amp;"</span>;\u202e</code></pre>',
  );
  expect(renderTokens("\r<&\n", [])).toContain("<code>\n&lt;&amp;\n</code>");
  expect(renderTokens("", [])).toContain("<code></code>");
});

test("reject invalid ranges, overlaps and broken characters", () => {
  for (const pair of [
    [-1, 1],
    [3, 2],
    [1, 1],
    [0, 20],
    [0.5, 2],
    ["0", 2],
    [NaN, 2],
    [0, 1],
    [1, 2],
    [2, 3],
    [3, 4],
  ]) {
    expect(() => renderTokens("🦀\r\nx", [[...pair, "call"]])).toThrow(RangeError);
  }
  const head = [0, 2, "type"];
  const tail = [2, 4, "number"];
  for (const tokens of [
    [tail, head],
    [head, head],
    [head, [1, 4, "value"]],
  ])
    expect(() => renderTokens("u128", tokens)).toThrow(RangeError);
  for (const invalid of [null, "text", [null], [[0, 1]], [[0, 1, "type", 2]]])
    expect(() => renderTokens("x", invalid)).toThrow(TypeError);
  expect(renderTokens("u128", [head, tail])).toContain('>u1</span><span data-token="number">28');
  for (const bad of ["\0", "\ud800", "\udfff"]) {
    expect(() => renderTokens(bad, [])).toThrow(RangeError);
    expect(() => renderCode(bad, "javascript")).toThrow(RangeError);
  }
});
