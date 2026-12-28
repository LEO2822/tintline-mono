"""Cross-engine checks for native fallback, interrupted draws and editor lifetimes."""


def check_writes(page):
    page.wait_for_function("ctrl.active")
    for focus in [True, False]:
        page.evaluate("field.focus()" if focus else "field.blur()")
        page.evaluate(r"field.value='/*\nchanged\n*/'")
        page.wait_for_function("ctrl.active && ink().textContent===field.value")
        page.evaluate("field.setRangeText('new',3,10)")
        page.wait_for_function("ctrl.active && ink().textContent===field.value")
        assert page.evaluate(r"field.value==='/*\nnew\n*/'")
        page.evaluate("field.value=''")
        page.wait_for_function(
            "!ctrl.active && getComputedStyle(field).color==='rgb(238, 237, 241)'"
        )
        page.evaluate("field.form.reset()")
        page.wait_for_function("ctrl.active && ink().textContent===field.defaultValue")
    assert page.evaluate(r"""()=>{
      const read=key=>Object.getOwnPropertyDescriptor(field,key)
      ctrl.destroy()
      if(read("value")||read("setRangeText"))return false
      const native=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,"value")
      let writes=0
      const set=function(value){writes++;native.set.call(this,value)}
      const range=field.setRangeText
      Object.defineProperty(field,"value",{...native,set})
      field.setRangeText=range
      ctrl=Tintline.attach(field)
      field.value="/*\ntracked\n*/"
      if(!ctrl.refresh()||writes!==1||ink().textContent!==field.value)return false
      ctrl.destroy()
      if(read("value").set!==set||read("setRangeText").value!==range)return false
      ctrl=Tintline.attach(field)
      field.setRangeText=range
      Object.defineProperty(field,"value",native)
      ctrl.destroy()
      if(read("value").set!==native.set||read("setRangeText").value!==range)return false
      delete field.value
      delete field.setRangeText
      field.form.reset()
      ctrl=Tintline.attach(field)
      const copy=field.cloneNode(true)
      Object.defineProperty(copy,"value",{...native,configurable:false})
      field.after(copy)
      const incompatible=Tintline.attach(copy)
      const fallback=!incompatible.refresh()&&getComputedStyle(copy).color!=="rgba(0, 0, 0, 0)"
      incompatible.destroy()
      copy.remove()
      return fallback&&ctrl.refresh()
    }""")


def check_failures(page):
    page.wait_for_function("ctrl.active")
    result = page.evaluate(r"""()=>{
      const failures=[]
      const original=field.value
      function expect(label,change,undo){
        change()
        if(ctrl.refresh()||getComputedStyle(field).color==="rgba(0, 0, 0, 0)")failures.push(label)
        undo()
        if(!ctrl.refresh()||ink().textContent!==original)failures.push("restore "+label)
      }
      for(const [key,value] of Object.entries({
        lineHeight:"normal", transform:"translateX(1px)",textIndent:"12px",direction:"rtl",
        textAlign:"center",textShadow:"0 0 red",fontFamily:"monospace",textTransform:"uppercase",
        zoom:"1.2",opacity:".4",visibility:"hidden",color:"red"
      }))expect(key,()=>{field.style[key]=value},()=>{field.style[key]=""})
      for(const [key,value] of Object.entries({
        wrap:"soft","data-multiline":"off","data-language":"constructor","data-highlight":"off",
        disabled:"",class:"other"
      })){
        const saved=field.getAttribute(key)
        expect(key,()=>field.setAttribute(key,value),()=>saved===null?field.removeAttribute(key):field.setAttribute(key,saved))
      }
      for (const element of [ink(),ink().parentElement]) {
        for(const [property,value] of Object.entries({display:"none",opacity:"0",visibility:"hidden"}))
          expect("layer "+property,()=>{element.style[property]=value},()=>{element.style[property]=""})
      }
      for(const value of ["","let a = 0;", "/*\nאב\n*/", "/*\n\u2028\n*/", "/*"+"z".repeat(8192)]){
        expect("text "+value.slice(0,12),()=>{field.value=value},()=>{field.value=original})
      }
      const native=ink().replaceChildren
      field.value=original+"!"
      ink().replaceChildren=()=>{throw new Error("draw failed")}
      try{ctrl.refresh();failures.push("did not exercise failure")}catch(e){
        if(e.message!=="draw failed"||ctrl.active||getComputedStyle(field).color!=="rgb(238, 237, 241)")failures.push("draw failure")
      }finally{ink().replaceChildren=native}
      field.value=original
      if(!ctrl.refresh()||ink().textContent!==original)failures.push("retry")
      const layer=ink().parentNode
      layer.remove()
      if(getComputedStyle(field).color!=="rgb(238, 237, 241)")failures.push("detached")
      ctrl.refresh()
      return failures
    }""")
    assert not result, result
    for option in [{"media": "print"}, {"media": "screen", "forced_colors": "active"}]:
        page.emulate_media(**option)
        if page.evaluate(
            "matchMedia('print').matches || matchMedia('(forced-colors: active)').matches"
        ):
            assert page.evaluate("""()=>{
              const native = getComputedStyle(field).color!=="rgba(0, 0, 0, 0)"
              return native && getComputedStyle(ink().parentNode).display==="none" && !ctrl.refresh()
            }""")
    page.emulate_media(media="screen", forced_colors="none")
    page.wait_for_function("ctrl.refresh()")


def check_limits(page):
    assert page.evaluate(r"""()=>{
      const saved = field.value
      for(const value of [
        "/*" + "x".repeat(1024 * 1024),
        "/*\n"+"row\n".repeat(24999)+"*/",
        ('"é" '.repeat(900)+'\n').repeat(85)
      ]){
        field.value = value
        if(ctrl.refresh() || field.value!==value || getComputedStyle(field).color==="rgba(0, 0, 0, 0)")return false
        field.value = saved
        if(!ctrl.refresh() || ink().textContent!==saved)return false
      }
      return true
    }""")


def check_edits(page):
    assert page.evaluate(r"""()=>{
      let seed=91
      const pick=n=>(seed=(Math.imul(seed,1664525)+1013904223)>>>0)%n
      const pieces=['a','"', ' ', '/*','*/',"'","`",'${','}', '#','//',"\t","é","🦀","<b>",'return']
      for(const lang of ["javascript","typescript","go","rust","cpp","python","c","sql","json"]){
        field.dataset.language=lang
        field.value='/*\ninitial\n*/'
        for(let i=0;i<80;i++){
          const at=pick(field.textLength+1)
          field.setRangeText(pieces[pick(pieces.length)],at,Math.min(field.textLength,at+pick(3)))
          const value=field.value
          const start=field.selectionStart
          const end=field.selectionEnd
          if(ctrl.refresh()&&ink().textContent!==value)return false
          if(field.selectionStart!==start||field.selectionEnd!==end||field.value!==value)return false
        }
      }
      field.dataset.language="javascript"
      field.form.reset()
      return ctrl.refresh()
    }""")


def check_lifetime(page):
    assert page.evaluate("""()=>{
      for(let i=0;i<50;i++){
        const old = Tintline.attach(field)
        old.refresh()
        old.destroy()
        ctrl=Tintline.attach(field)
        old.destroy()
        if(!ctrl.refresh() || ctrl!==Tintline.attach(field))return false
      }
      return document.querySelectorAll('.tintline-layer').length===1
    }""")
    page.evaluate("field.remove()")
    page.wait_for_function("!ctrl.active")
    page.evaluate("ctrl.destroy()")
    assert not page.locator(".tintline-layer").count()
