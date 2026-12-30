"""Exercise the two offline typing paths on narrow and changing viewports."""

from io import BytesIO

from PIL import Image, ImageChops

from checks.touch import SAMPLE, check_rows

NO_RANGES = "HTMLTextAreaElement.prototype.createValueRange = undefined"
BROKEN_RANGES = """HTMLTextAreaElement.prototype.createValueRange = () => {
  throw Error('This browser has a partial implementation')
}"""
TRACK = """() => {
  window.jobs = []
  const send = Worker.prototype.postMessage
  Worker.prototype.postMessage = function(msg) {
    jobs.push(msg.mode)
    if (msg.mode==='draft') window.lastDraft=msg.source
    return send.apply(this, arguments)
  }
}"""


def wait_for_final_comment(field, units):
    assert field.evaluate(
        """async(e,units)=>{
      const m=document.getElementById('mirror')
      const start=e.textLength-units
      for(let i=0;i<100;i++){
        const ranges=CSS.highlights?.get('tl-comment')
        if (ranges && [...ranges].some(r=>r.startOffset===start && r.endOffset===e.textLength))
          return true
        if (!m.hidden && m.textContent===e.value && m.lastElementChild?.dataset.token==='comment' &&
            m.lastElementChild.textContent===e.value.slice(start)) return true
        await new Promise(requestAnimationFrame)
      }
      return false
    }""",
        units,
    )


def check_size_transitions(page, state, *, paste):
    field = page.locator("#source")
    for size in (16_384, 16_385, 65_536, 65_537, 16_384):
        # Include one character that occupies two JavaScript string offsets.
        body = ("const answer = 42;\n" * (size // 19 + 1))[: size - 8]
        source = f"/*\n🌏\n{body}*/"
        if paste:
            field.evaluate(
                """async(e,text)=>{
              e.focus()
              e.select()
              await navigator.clipboard.writeText(text)
              window.pasteType=null
              e.addEventListener('input',ev=>{
                if(ev.isTrusted) window.pasteType=ev.inputType
              },{once:true})
            }""",
                source,
            )
            page.keyboard.press("ControlOrMeta+v")
            assert page.evaluate("window.pasteType") == "insertFromPaste"
        else:
            # Simulating thousands of individual paragraph insertions measures
            # the test driver. Exercise the same size transitions in one event.
            field.evaluate(
                """(e,text)=>{
                e.value=text
                e.dispatchEvent(new Event('input'))
            }""",
                source,
            )
        assert field.evaluate("e=>e.textLength") == size
        assert field.input_value() == source
        if size == 16_384:
            wait_for_final_comment(field, size)
        else:
            if size <= 65_536:
                page.locator("#status", has_text="Live color paused").wait_for()
            assert field.evaluate("""e=>!CSS.highlights?.size &&
                document.getElementById('mirror').hidden &&
                getComputedStyle(e).color!=='rgba(0, 0, 0, 0)'""")
        look = field.evaluate("e=>[e.dataset.highlight,e.dataset.palette]")
        page.tap("#preview")
        # Rebuilding or restyling thousands of hidden lines blocks the next tap.
        assert field.evaluate("e=>e.clientHeight>200 && e.scrollHeight>9000")
        assert field.evaluate("e=>[e.dataset.highlight,e.dataset.palette]") == look
        if size <= 65_536:
            state(page)
            assert page.locator("#result code").text_content() == source
            assert page.locator("#save").is_enabled()
        else:
            state(page, "size")
            assert page.locator("#save").is_disabled()
        page.tap("#edit")
        assert field.input_value() == source


def check_hidden_pane(page, state, wait):
    """The covered pane keeps its layout but nobody can reach it."""
    field = page.locator("#source")
    result = page.locator("#result")
    field.fill(SAMPLE)
    wait(page)
    status = page.locator("#status")
    top = status.evaluate("e=>e.getBoundingClientRect().top+scrollY")
    for view, shown, covered in (
        ("preview", "output", "input"),
        ("edit", "input", "output"),
    ):
        page.tap("#" + view)
        if view == "preview":
            state(page)
        assert page.locator("#" + shown).is_visible()
        assert page.locator("#" + covered).is_hidden()
        assert page.get_by_role("textbox").count() == (view == "edit")
        assert page.get_by_role("region", name="Preview").count() == (view == "preview")
        # The page below must not jump between the two views.
        now = status.evaluate("e=>e.getBoundingClientRect().top+scrollY")
        assert abs(now - top) < 1
        assert page.evaluate(
            """([shown,covered])=>{
          const pane=document.getElementById(covered)
          const box=pane.getBoundingClientRect()
          for(const e of pane.querySelectorAll('textarea,input,[tabindex]')){
            e.focus()
            if(document.activeElement===e) return false
          }
          return box.height>200 && [.05,.5,.95].every(y=>{
            const at=document.elementFromPoint(box.left+box.width/2,box.top+box.height*y)
            return at?.closest('#'+shown)
          })
        }""",
            [shown, covered],
        )
        page.locator("#" + view).focus()
        for _ in range(4):
            page.keyboard.press("Tab")
            assert not page.evaluate(
                "id=>document.getElementById(id).contains(document.activeElement)",
                covered,
            )
    # Printing from Edit still prints only the code.
    page.emulate_media(media="print")
    assert result.is_visible() and field.is_hidden()
    assert result.text_content() == SAMPLE
    page.emulate_media(media="screen")
    # A palette chosen in Preview reaches the field when it returns.
    page.tap("#preview")
    page.select_option("#palette", "paper")
    page.tap("#edit")
    wait(page)
    check_rows(field, 1)
    page.select_option("#palette", "ink")
    # Leaving the narrow layout from Preview shows both panes in plain colors.
    page.tap("#preview")
    size = page.viewport_size
    page.set_viewport_size({"width": 1050, "height": 700})
    page.locator('#source[data-highlight="off"]').wait_for()
    assert field.is_visible() and result.is_visible()
    assert field.get_attribute("data-palette") is None
    page.set_viewport_size(size)
    page.tap("#edit")
    wait(page)


def check_scroll_edits(page, state, wait):
    field = page.locator("#source")
    field.fill(SAMPLE)
    wait(page)
    field.evaluate(r"""async e=>{
      for(let i=0;i<70;i++){
        const end=e.textLength
        e.setRangeText('\n// line '+i,end,end,'end')
        e.dispatchEvent(new Event('input'))
        e.dispatchEvent(new Event('touchmove'))
        e.scrollTop=(i%7)*100
        if(i%6===0) await new Promise(requestAnimationFrame)
      }
      e.blur()
      e.setSelectionRange(0,0)
      e.scrollTop=0
    }""")
    expected = SAMPLE + "".join(f"\n// line {i}" for i in range(70))
    assert field.input_value() == expected
    wait_for_final_comment(field, len("// line 69"))
    check_rows(field)
    page.tap("#preview")
    state(page)
    assert page.locator("#result code").text_content() == expected
    page.tap("#edit")
    assert field.input_value() == expected


def check_composition(page, wait):
    field = page.locator("#source")
    field.fill("/*\n")
    page.evaluate(TRACK)
    if page.context.browser.browser_type.name == "chromium":
        driver = page.context.new_cdp_session(page)
        try:
            for word in ("n", "にほん", "日本語"):
                driver.send(
                    "Input.imeSetComposition",
                    {
                        "text": word,
                        "selectionStart": len(word),
                        "selectionEnd": len(word),
                    },
                )
                page.wait_for_timeout(225)
                wait(page, "comment")
                assert field.input_value() == "/*\n" + word
                assert field.evaluate("""e => e === document.activeElement &&
                    e.selectionStart === e.textLength && e.selectionEnd === e.textLength""")
                assert page.evaluate("""() => {
                  const field = document.getElementById('source')
                  const ranges = CSS.highlights?.get('tl-comment')
                  if (ranges) return [...ranges][0].endOffset === field.textLength
                  return document.querySelector('#mirror [data-token=comment]')?.textContent === field.value
                }""")
                assert page.evaluate("jobs.length>0 && jobs.every(j=>j==='draft')")
            driver.send("Input.insertText", {"text": "日本語"})
        finally:
            driver.detach()
    else:
        # Firefox's automation insert commits a whole word before it returns.
        # Keep composition explicitly open to check the intermediate state.
        field.evaluate("""e=>{
          e.dispatchEvent(new Event('compositionstart'))
          e.setRangeText("日本語",e.textLength,e.textLength,"end")
          e.dispatchEvent(new InputEvent("input",{isComposing:true}))
        }""")
        page.wait_for_timeout(245)
        wait(page, "comment")
        assert field.input_value() == "/*\n日本語"
        assert page.evaluate("jobs.length>0 && jobs.every(j=>j==='draft')")
        field.evaluate("e=>e.dispatchEvent(new Event('compositionend'))")
    page.wait_for_timeout(275)
    assert page.evaluate("jobs.filter(j=>j==='check').length") == 1
    if page.context.browser.browser_type.name == "chromium":
        field.press("ControlOrMeta+z")
        assert field.input_value() == "/*\n"


def check_suspension(page, wait):
    field = page.locator("#source")
    field.fill("let n = 2;\n" * 550)
    page.locator("#status", has_text="Live color paused").wait_for()
    field.fill("/* a\nb */ let one = 1;")
    wait(page, "comment")
    assert "paused" not in page.locator("#status").text_content()
    page.wait_for_timeout(380)
    assert page.evaluate("""async ()=>{
      const frame=window.requestAnimationFrame
      const count=jobs.length
      let work=0
      try {
        window.requestAnimationFrame=(fn)=>{ work++; return frame(fn) }
        await new Promise(r=>setTimeout(r,350))
        return !work && count===jobs.length
      } finally { window.requestAnimationFrame=frame }
    }""")
    # Send only the latest value when many edits arrive in one frame.
    assert field.evaluate("""async e=>{
      jobs.length=0
      for(let i=0;i<100;i++){
        e.value='const n='+i+';'
        e.dispatchEvent(new Event('input'))
      }
      await new Promise(requestAnimationFrame)
      return jobs.length===1 && jobs[0]==='draft' && lastDraft===e.value
    }""")
    wait(page, "number")
    assert field.input_value() == "const n=99;"
    page.evaluate("""()=>{
      window.ended=0
      const stop=Worker.prototype.terminate
      Worker.prototype.terminate=function(){ended++; return stop.call(this)}
      window.visibility=(hidden)=>{
        Object.defineProperty(document,"hidden",{value:hidden,configurable:true})
        document.dispatchEvent(new Event("visibilitychange"))
      }
      jobs.length=0
      const field=document.getElementById("source")
      field.value="/* to cancel */"
      field.dispatchEvent(new Event("input"))
      visibility(true)
    }""")
    page.wait_for_timeout(260)
    assert page.evaluate("""!jobs.length && ended===1 && !CSS.highlights?.size &&
        document.getElementById('mirror').hidden""")
    page.evaluate("visibility(false)")
    wait(page, "comment")
    assert field.input_value() == "/* to cancel */"
    # A restored but hidden page can start in Preview before it becomes visible.
    page.evaluate("""()=>{
      visibility(true)
      jobs.length=0
      document.getElementById('preview').click()
    }""")
    page.wait_for_timeout(300)
    assert page.evaluate("jobs.length===0")
    page.evaluate("visibility(false)")
    page.locator("#status[data-state=ready]").wait_for()
    page.tap("#edit")
    assert field.input_value() == "/* to cancel */"


def check_wrap(page, wait):
    # Emulate the iOS defaults in WebKit. Compare the positions of the actual
    # glyphs, since equal total heights can hide a one-character shift.
    style = page.add_style_tag(
        content="""
      :where(textarea) { line-break:after-white-space; -webkit-nbsp-mode:space }
      #mirror span { color:var(--tintline-ink) !important }
      #input.plain #mirror { display:none }
      #input.plain textarea { color:var(--tintline-ink) !important }
    """
    )
    field = page.locator("#source")
    try:
        assert field.evaluate("""e=>{
          const m=document.getElementById('mirror')
          return ['line-break','-webkit-nbsp-mode','text-size-adjust'].every(
            k=>getComputedStyle(e).getPropertyValue(k)===getComputedStyle(m).getPropertyValue(k))
        }""")
        chars = field.evaluate("""e=>{
          const s=getComputedStyle(e), c=document.createElement("canvas").getContext("2d")
          c.font=s.fontSize+' '+s.fontFamily
          return Math.floor((e.clientWidth-2*parseFloat(s.paddingLeft))/c.measureText('m').width)
        }""")
        source = (
            "/*\n"
            + "x" * chars
            + " a 1\n"
            + "b" * (chars - 1)
            + "\u00a0c 2\n"
            + "d" * (chars - 2)
            + " abc\n*/"
        )
        field.fill(source)
        field.blur()
        wait(page, "comment")
        assert page.locator("#mirror").is_visible()
        painted = Image.open(BytesIO(field.screenshot())).convert("RGB")
        field.evaluate("e=>e.parentElement.classList.add('plain')")
        plain = Image.open(BytesIO(field.screenshot())).convert("RGB")
        assert ImageChops.difference(painted, plain).getbbox() is None
    finally:
        field.evaluate("e=>e.parentElement.classList.remove('plain')")
        style.evaluate("e=>e.remove()")


def check_layer(page, wait):
    field = page.locator("#source")
    layer = page.locator("#mirror")
    assert layer.get_attribute("aria-hidden") == "true"
    assert layer.evaluate("e=>e.inert && getComputedStyle(e).pointerEvents==='none'")
    assert page.get_by_role("textbox").count() == 1
    check_wrap(page, wait)
    field.fill(SAMPLE)
    wait(page)
    assert layer.is_visible()
    check_rows(field)
    page.select_option("#palette", "paper")
    check_rows(field, 1)
    source = "/* <img src=x> & </pre>\n" + "x\t🌱👩🏽‍🏫 漢字\n" * 100 + "*/\n"
    field.fill(source)
    field.blur()
    wait(page, "comment")
    assert not page.locator("img").count()
    assert layer.text_content() == field.input_value() == source
    page.evaluate(
        "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
    )
    assert field.evaluate("""e=>{
      e.dispatchEvent(new Event("touchmove"))
      e.scrollTop=550
      return document.getElementById('mirror').hidden && getComputedStyle(e).color!=='rgba(0, 0, 0, 0)'
    }""")
    wait(page, "comment")
    for width in (320, 500, 768, 390):
        page.set_viewport_size({"width": width, "height": 735})
        page.evaluate(
            "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
        )
        assert field.evaluate("""e=>{
          const m=document.getElementById('mirror')
          return !m.hidden && e.scrollTop>100 && Math.abs(m.scrollTop-e.scrollTop)<=1 &&
            Math.abs(m.scrollHeight-e.scrollHeight)<=1 && e.clientWidth===m.clientWidth &&
            Math.abs(e.getBoundingClientRect().top-m.getBoundingClientRect().top)<1
        }"""), width
    for text in ("// العربية", "/* \u202e comments */", "a" * 16385):
        field.fill(text)
        page.wait_for_timeout(250)
        assert field.input_value() == text
        assert layer.is_hidden()
        assert field.evaluate("e=>getComputedStyle(e).color!=='rgba(0, 0, 0, 0)'")
    field.fill(SAMPLE)
    wait(page)
    page.emulate_media(forced_colors="active")
    layer.wait_for(state="hidden")
    assert field.input_value() == SAMPLE
    page.emulate_media(forced_colors="none")
    wait(page)
    check_rows(field, 1)

    source = "let n;\n" + "".join(f"let v{i} = {i};\n" for i in range(300))
    field.fill(source)
    wait(page, "number")
    field.evaluate("""e=>{
      const m=document.getElementById('mirror')
      window.lastNumber = m.children[m.children.length-2]
      window.updates=0
      new MutationObserver(r=>{updates+=r.length}).observe(m,
          {childList:true,subtree:true,attributes:true,characterData:true})
      e.setSelectionRange(5,5)
    }""")
    page.keyboard.insert_text(" = 42")
    page.locator('#mirror [data-token="number"]').first.wait_for(state="attached")
    page.wait_for_timeout(320)
    assert (
        layer.text_content()
        == field.input_value()
        == source.replace("let n;", "let n = 42;")
    )
    assert layer.evaluate("""e=>!e.hidden && lastNumber===e.children[e.children.length-2] &&
      e.querySelector('[data-token="number"]').textContent==='42' && updates<20""")
    field.evaluate("e=>e.setSelectionRange(5,10)")
    field.press("Backspace")
    page.wait_for_timeout(300)
    assert layer.text_content() == field.input_value() == source
    assert layer.evaluate("""e=>!e.hidden && lastNumber===e.children[e.children.length-2] &&
      e.querySelector('[data-token="number"]').textContent==='0' && updates<40""")


def check_touch_input(browser, errors, start, state, wait):
    variants = [NO_RANGES]
    if browser.browser_type.name == "chromium":
        variants.extend([None, BROKEN_RANGES])
    for init in variants:
        page = start(browser, errors, mobile=True, init=init)
        try:
            state(page)
            field = page.locator("#source")
            page.set_viewport_size({"width": 1000, "height": 800})
            field.focus()
            page.set_viewport_size({"width": 1000, "height": 400})
            wait(page, "keyword")
            assert field.is_visible() and field.evaluate(
                "e=>e===document.activeElement"
            )
            assert page.locator("#edit").get_attribute("aria-pressed") == "true"
            page.set_viewport_size({"width": 1000, "height": 800})
            page.locator('#source[data-highlight="off"]').wait_for()
            page.set_viewport_size({"width": 1000, "height": 400})
            wait(page, "keyword")
            assert field.evaluate("e=>e===document.activeElement")
            page.set_viewport_size({"width": 390, "height": 850})
            check_scroll_edits(page, state, wait)
            if init:
                check_layer(page, wait)
            check_composition(page, wait)
            check_suspension(page, wait)
            # Some keyboards send no compositionend when a pane is hidden.
            field.fill("let x = 1;")
            field.evaluate("""e=>{
              e.dispatchEvent(new Event('compositionstart'))
              document.getElementById('preview').click()
            }""")
            state(page)
            assert page.locator("#result code").text_content() == "let x = 1;"
        finally:
            page.close()
