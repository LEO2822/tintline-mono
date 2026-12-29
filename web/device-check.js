import { createRunner } from "./precision-runner.js";

// Each check targets a token that is easy to misread with line-by-line rules.
const cases = [
  ["javascript", "const match = /[/*]/i;", "string", "/[/*]/i"],
  ["typescript", "get<number>(1);", "call", "get"],
  ["jsx", "const a = <p>// {2}</p>", "number", "2"],
  ["tsx", 'const a = <Row<T> tag="a" />;', "string", '"a"'],
  ["python", 's = f"""text\n{value + 3}"""', "number", "3"],
  ["rust", "/* /* inner */\nend */ let x = 4;", "keyword", "let"],
];

export function enableCheck(load) {
  const button = document.getElementById("check");
  const report = document.getElementById("report");
  let runner;
  function finish(message) {
    runner?.close();
    runner = undefined;
    report.textContent = message;
    button.disabled = false;
  }

  button.addEventListener("click", async () => {
    button.disabled = true;
    report.textContent = "Checking this browser…";
    let font;
    let index = 0;
    const current = createRunner(load, ({ html }) => {
      if (!html) return finish(`${font} The parser stopped on ${cases[index][0]}.`);
      const [language, source, role, token] = cases[index];
      const template = document.createElement("template");
      template.innerHTML = html;
      const code = template.content.querySelector("code");
      if (
        code?.textContent !== source ||
        code.querySelector(`[data-token="${role}"]`)?.textContent !== token
      )
        return finish(`${font} Check failed for ${language}.`);
      if (++index === cases.length) return finish(`${font} All ${index} parser examples passed.`);
      current.run(cases[index][1], cases[index][0]);
    });
    runner = current;
    try {
      const faces = await document.fonts.load('24px "Tintline Mono"', "return 42;");
      font = faces.length ? "Font loaded." : "Font unavailable.";
    } catch {
      font = "Font unavailable.";
    }
    if (current === runner) current.run(cases[0][1], cases[0][0]);
  });
  window.addEventListener("pagehide", () => {
    if (runner) finish("");
  });
}
