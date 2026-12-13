import json
from playwright.sync_api import sync_playwright
from PIL import Image
import io

BASE = "http://127.0.0.1:8765"
OUT = {}

def analyse(png):
    img = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = img.size
    px = img.load()
    # background is white (255,255,255) inside the select
    def is_ink(p):
        r, g, b = p
        return (r < 200 and g < 200 and b < 200)
    cols = []
    for x in range(w):
        n = sum(1 for y in range(h) if is_ink(px[x, y]))
        if n:
            cols.append((x, n))
    runs = []
    prev = None
    start = None
    for x, n in cols:
        if prev is None or x != prev + 1:
            if start is not None:
                runs.append((start, prev))
            start = x
        prev = x
    if start is not None:
        runs.append((start, prev))
    return {"size": [w, h], "ink_runs": runs, "ink_cols": len(cols)}

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=3)
    page = ctx.new_page()
    page.goto(BASE, wait_until="networkidle")
    page.wait_for_selector(".member-card", timeout=15000)
    sels = page.locator(".device-control select")
    OUT["count"] = sels.count()
    for i in range(sels.count()):
        s = sels.nth(i)
        info = s.evaluate("""el => ({
            aria: el.getAttribute('aria-label'),
            value: el.value,
            text: el.options[el.selectedIndex].textContent,
            w: Math.round(el.getBoundingClientRect().width),
            h: Math.round(el.getBoundingClientRect().height),
            clientW: el.clientWidth,
            scrollW: el.scrollWidth,
        })""")
        info["pixels"] = analyse(s.screenshot())
        OUT[f"sel{i}"] = info
    # also measure the label row geometry
    OUT["row"] = page.evaluate("""() => {
        const row = document.querySelector('.device-row');
        const r = row.getBoundingClientRect();
        return { w: Math.round(r.width), h: Math.round(r.height), kids: [...row.children].map(c => {
            const cr = c.getBoundingClientRect();
            return { cls: c.className, w: Math.round(cr.width), h: Math.round(cr.height), x: Math.round(cr.x), y: Math.round(cr.y) };
        }) };
    }""")
    ctx.close()
    b.close()

print(json.dumps(OUT, ensure_ascii=False, indent=1))
