import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8765"
OUT = {}

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    for label, w, h, mobile in (("desktop", 1440, 900, False), ("phone", 390, 844, True)):
        ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector(".member-card", timeout=15000)
        rows = []
        for sel in page.locator(".device-control select").all():
            info = sel.evaluate("""el => {
                const cs = getComputedStyle(el);
                const r = el.getBoundingClientRect();
                const opt = el.options[el.selectedIndex];
                return {
                    aria: el.getAttribute('aria-label'),
                    value: el.value,
                    optText: opt ? opt.textContent : '',
                    box: [Math.round(r.width*10)/10, Math.round(r.height*10)/10],
                    clientW: el.clientWidth,
                    scrollW: el.scrollWidth,
                    offsetW: el.offsetWidth,
                    fontSize: cs.fontSize,
                    padding: cs.padding,
                    border: cs.borderTopWidth + ' ' + cs.borderTopColor,
                    radius: cs.borderRadius,
                    bg: cs.backgroundColor,
                    color: cs.color,
                    appearance: cs.appearance,
                    overflow: cs.overflow,
                    lineHeight: cs.lineHeight,
                    parentW: Math.round(el.parentElement.getBoundingClientRect().width*10)/10,
                    parentOverflow: getComputedStyle(el.parentElement).overflow,
                    cardW: Math.round(el.closest('.member-card').getBoundingClientRect().width*10)/10,
                    rowW: Math.round(el.closest('.device-row').getBoundingClientRect().width*10)/10,
                    rowH: Math.round(el.closest('.device-row').getBoundingClientRect().height*10)/10,
                };
            }""")
            rows.append(info)
        OUT[label] = {"selects": rows, "errors": errors}
        if label == "desktop":
            first = page.locator(".device-control select").first
            first.scroll_into_view_if_needed()
            first.click()
            page.wait_for_timeout(400)
            page.screenshot(path="screenshots/dbg-select-open.png")
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)
            page.screenshot(path="screenshots/dbg-select-closed.png")
        ctx.close()
    b.close()

print(json.dumps(OUT, ensure_ascii=False, indent=1))
