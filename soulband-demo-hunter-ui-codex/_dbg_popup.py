import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8765"
OUT = {}

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE, wait_until="networkidle")
    page.wait_for_selector(".member-card", timeout=15000)

    sel = page.locator(".device-control select").first
    sel.scroll_into_view_if_needed()

    OUT["open_pseudo_supported"] = page.evaluate("() => { try { document.querySelector('select').matches(':open'); return true; } catch (e) { return String(e); } }")
    OUT["color_scheme"] = page.evaluate("() => ({ root: getComputedStyle(document.documentElement).colorScheme, body: getComputedStyle(document.body).colorScheme, sel: getComputedStyle(document.querySelector('.device-control select')).colorScheme })")
    OUT["prefers_dark"] = page.evaluate("() => matchMedia('(prefers-color-scheme: dark)').matches")
    OUT["option_styles"] = page.evaluate("""() => {
        const o = document.querySelector('.device-control select option');
        const cs = getComputedStyle(o);
        return { bg: cs.backgroundColor, color: cs.color, fontSize: cs.fontSize, fontFamily: cs.fontFamily, padding: cs.padding };
    }""")
    OUT["select_internal"] = page.evaluate("""() => {
        const s = document.querySelector('.device-control select');
        const r = s.getBoundingClientRect();
        return { w: r.width, h: r.height, textW: null, opts: [...s.options].map(o => o.textContent) };
    }""")
    # measure natural text width of each option at 12px
    OUT["text_widths"] = page.evaluate("""() => {
        const s = document.querySelector('.device-control select');
        const cs = getComputedStyle(s);
        const c = document.createElement('canvas').getContext('2d');
        c.font = cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
        return [...s.options].map(o => ({ t: o.textContent, w: Math.round(c.measureText(o.textContent).width * 10) / 10 }));
    }""")

    # mark the node, open the picker with a real mouse click on the arrow
    page.evaluate("() => { window.__s = document.querySelector('.device-control select'); window.__s.__mark = 1; }")
    box = sel.bounding_box()
    OUT["box"] = box
    page.mouse.move(box["x"] + box["width"] - 6, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.up()
    page.wait_for_timeout(300)
    OUT["after_open"] = page.evaluate("""() => ({
        active: document.activeElement ? document.activeElement.tagName : null,
        activeIsSelect: document.activeElement === window.__s,
        isOpen: (() => { try { return window.__s.matches(':open'); } catch (e) { return 'n/a'; } })(),
        markStill: window.__s.__mark === 1,
    })""")

    page.screenshot(path="screenshots/dbg-popup-open.png")

    # wait past one poll cycle (3s) without choosing anything
    page.wait_for_timeout(3600)
    OUT["after_poll"] = page.evaluate("""() => ({
        sameNode: document.querySelector('.device-control select') === window.__s,
        markStill: window.__s.__mark === 1,
        active: document.activeElement ? document.activeElement.tagName : null,
        isOpen: (() => { try { return window.__s.matches(':open'); } catch (e) { return 'n/a'; } })(),
        connected: window.__s.isConnected,
    })""")
    page.screenshot(path="screenshots/dbg-popup-after-poll.png")

    OUT["errors"] = errors
    ctx.close()
    b.close()

print(json.dumps(OUT, ensure_ascii=False, indent=1))
