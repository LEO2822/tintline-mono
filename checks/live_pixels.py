"""Verify the pixels on screen, including selection and scrolled text."""

from io import BytesIO

from PIL import Image, ImageChops

from checks.web_fonts import contains
from tintline.color import PALETTES, Role


def frame(page, *, caret="hide"):
    # WebKit updates a selection on the next composited frame.
    page.evaluate(
        "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
    )
    shot = page.screenshot(
        clip={"x": 14, "y": 10, "width": 510, "height": 220}, caret=caret
    )
    return Image.open(BytesIO(shot)).convert("RGB")


def check_palettes(page):
    for palette, _, colors in PALETTES:
        assert page.evaluate(
            """name => {
          field.dataset.palette=name
          field.blur()
          if (field.isContentEditable) getSelection().removeAllRanges()
          else field.setSelectionRange(0,0)
          return ctrl.refresh()
        }""",
            palette.lower(),
        ), palette
        original = frame(page)
        page.evaluate("""()=>{
          field.focus()
          if (field.isContentEditable) getSelection().selectAllChildren(field)
          else field.select()
        }""")
        selection = frame(page)
        for row, role in [(1, Role.COMMENT), (2, Role.KEYWORD), (4, Role.STRING)]:
            for image in [original, selection]:
                region = image.crop((0, 32 * row, 160, 32 * row + 32))
                assert contains(region, colors.split()[role]), (palette, row, role)
        assert original.getpixel((78, 48)) != selection.getpixel((78, 48)), palette
        # Clip only the painted copy without triggering the hidden-layer fallback.
        page.evaluate("ink().style.clipPath='inset(100%)'")
        under = frame(page)
        assert page.evaluate("ctrl.active")
        assert len(under.crop((0, 32, 110, 64)).getcolors(65536)) <= 3, (
            palette,
            "ghost",
        )
        page.evaluate("ink().style.clipPath=''")
    page.evaluate("field.blur(); field.dataset.palette='ink'; ctrl.refresh()")


def row_boxes(image):
    bg = Image.new("RGB", image.size, "#17191d")
    ink = (
        ImageChops.difference(image, bg)
        .convert("L")
        .point(lambda p: 255 if p > 75 else 0)
    )
    return [ink.crop((0, 32 * i, ink.width, 32 * (i + 1))).getbbox() for i in range(6)]


def check_alignment(page):
    # A blurred field has no visible caret. Hiding it during capture changes
    # the field's style and can stall Chromium on the 10,000-line sample.
    page.evaluate("field.blur()")
    for weight, size, rows in [
        (400, 16, 10000),
        (700, 20, 120),
        (545, 22, 42),
        (400, 12, 230),
    ]:
        stats = page.evaluate(
            r"""async ([weight,size,rows])=>{
          field.toggleAttribute("data-variable",weight===545)
          field.style.fontWeight=String(weight)
          field.style.fontSize=size+"px"
          field.value="/*\n"+("\tMWxyz абв e\u0301 🦀"+" ".repeat(30)+"xy\n").repeat(rows)+"*/"
          field.scrollTop=32*Math.floor(rows*.71)
          field.scrollLeft=weight===700?110:0
          field.getBoundingClientRect()
          await document.fonts.ready
          return [ctrl.refresh(),ink().textContent.length,field.scrollTop,field.scrollLeft]
        }""",
            [weight, size, rows],
        )
        assert stats[0] and 0 < stats[1] < 1100, (weight, stats)
        if weight == 700:
            assert stats[3] > 0
        active = row_boxes(frame(page, caret="initial"))
        page.evaluate("field.dataset.multiline='off'; ctrl.refresh()")
        native = row_boxes(frame(page, caret="initial"))
        for a, b in zip(active, native, strict=True):
            assert (
                a and b and max(abs(x - y) for x, y in zip(a, b, strict=True)) <= 1
            ), (weight, a, b)
        page.evaluate("delete field.dataset.multiline")
    page.evaluate("""()=>{
      field.style.cssText=''
      field.removeAttribute('data-variable')
      field.form.reset()
      field.scrollTop=field.scrollLeft=0
      ctrl.refresh()
    }""")
