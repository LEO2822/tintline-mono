"""Time the offline editors at phone width. This runs on a host CPU, not a phone."""

import json
from argparse import ArgumentParser

from playwright.sync_api import sync_playwright

from checks.benchmark import identity
from checks.live_benchmark import stats
from checks.paste import headless_shell
from checks.precision import state, wait_for_colors
from checks.precision_touch import NO_RANGES
from tintline.base import ROOT

FILES = {
    name: ROOT / f"downloads/TintlineMono-{name}.html" for name in ["precision", "live"]
}
KEYS = ["a", "Backspace", "Enter", "Backspace"]
SETUP = r"""(e, mode) => {
  const active = () => mode === "off" ||
    (mode === "live" ? Tintline.attach(e).active :
     mode === "ranges" ? CSS.highlights.get("tl-comment")?.size :
     !document.getElementById("mirror").hidden)
  if (!active()) throw Error("Unexpected editing mode")
  let press, input, index=-1
  window.times=[]
  window.drafts=[]
  const send=Worker.prototype.postMessage
  Worker.prototype.postMessage=function(job){
    if(job.mode==="draft"){
      const start=press, i=index
      this.addEventListener("message",({data})=>{
        const elapsed=performance.now()-start
        if(i!==index || job.source!==e.value) return
        const comment=data.tokens?.find(t=>t[2]==="comment")
        if(!active() || !data.draft || !comment ||
           comment[0]!==job.source.indexOf("/*") || comment[1]!==job.source.indexOf("*/")+2)
          throw Error("Incorrect draft comment")
        drafts[i]=elapsed
      },{once:true})
    }
    return send.apply(this,arguments)
  }
  const at=e.value.indexOf("middle")+3
  e.focus()
  e.setSelectionRange(at,at)
  e.scrollTop=(e.scrollHeight-e.clientHeight)/2
  e.addEventListener("keydown",()=>{press=performance.now()})
  e.addEventListener("beforeinput",()=>{input=performance.now();index++})
  e.addEventListener("input",()=>{
    const key=press, start=input, handled=performance.now()
    window.done=new Promise((resolve,reject)=>requestAnimationFrame(()=>{
      const height=e.scrollHeight
      const laidOut=performance.now()
      requestAnimationFrame(()=>{
        if (!height || !active() || !(key<=start && start<=handled))
          return reject(Error("Missing input or color"))
        times.push([handled-start,laidOut-key])
        resolve()
      })
    }))
  })
}"""


def run(browser, mode, lines, cycles):
    editor = "live" if mode == "live" else "precision"
    permissions = ["clipboard-write", "clipboard-read"]
    page = browser.new_page(
        offline=True,
        has_touch=True,
        viewport={"width": 390, "height": 850},
        permissions=permissions,
    )
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(6000)
    try:
        if mode == "layer":
            page.add_init_script(NO_RANGES)
        page.goto(FILES[editor].as_uri())
        page.evaluate("document.fonts.ready")
        if editor == "precision":
            state(page)
            page.tap("#edit")
            if mode == "off":
                page.locator("#live").uncheck()
        field = page.locator("#source")
        old = field.input_value()
        half = "let n = 42;\n" * ((lines - 3) // 2)
        source = half + "/* note\nmiddle\n*/\n" + half.rstrip("\n")
        assert len(source.splitlines()) == lines
        field.evaluate(
            """async(e,text)=>{
          e.focus()
          e.select()
          await navigator.clipboard.writeText(text)
          e.addEventListener("paste",ev=>{
            if(ev.isTrusted)window.pasted=performance.now()
          }, {once:true})
          e.addEventListener("input",ev=>{
            if(ev.inputType!=="insertFromPaste")throw Error("Paste expected")
            window.elapsed=new Promise(resolve=>requestAnimationFrame(()=>{
              e.scrollHeight
              resolve(performance.now()-pasted)
            }))
          }, {once:true})
        }""",
            source,
        )
        page.keyboard.press("ControlOrMeta+v")
        paste = page.evaluate("window.elapsed")
        assert field.input_value() == source
        page.keyboard.press("ControlOrMeta+z")
        assert field.input_value() == old
        page.keyboard.press("ControlOrMeta+Shift+z")
        assert field.input_value() == source
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.press("ControlOrMeta+c")
        assert page.evaluate("navigator.clipboard.readText()") == source
        if mode in ("ranges", "layer"):
            wait_for_colors(page, "comment")
        page.wait_for_timeout(325)
        field.evaluate(SETUP, mode)
        for _ in range(cycles + 1):
            for key in KEYS:
                page.keyboard.press(key)
                page.evaluate("window.done")
            assert field.input_value() == source
        samples = page.evaluate("window.times")[len(KEYS) :]
        replies = [
            v for v in page.evaluate("window.drafts")[len(KEYS) :] if v is not None
        ]
        assert len(samples) == len(KEYS) * cycles
        assert bool(replies) == (mode in ("ranges", "layer"))
        assert not errors, errors
        return {
            "mode": mode,
            "lines": lines,
            "characters": len(source),
            "one_paste_to_layout_ms": round(paste, 2),
            "beforeinput_to_input": stats([r[0] for r in samples]),
            "completed_drafts": len(replies),
            "keydown_to_draft_result": stats(replies) if replies else None,
            "keydown_to_frame_layout": stats([r[1] for r in samples]),
        }
    finally:
        page.close()


def main():
    args = ArgumentParser(description=__doc__)
    args.add_argument("--cycles", type=int, default=12)
    cycles = args.parse_args().cycles
    if cycles < 1:
        args.error("Use at least one cycle.")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=headless_shell())
        try:
            output = {
                "chromium_headless_shell": browser.version,
                "viewport": [390, 850],
                "keys": KEYS,
                "samples_per_case": cycles * len(KEYS),
                "files": {name: identity(path) for name, path in FILES.items()},
                "measurements": [
                    run(browser, mode, lines, cycles)
                    for lines in (43, 403)
                    for mode in ("off", "ranges", "layer", "live")
                ],
            }
        finally:
            browser.close()
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
