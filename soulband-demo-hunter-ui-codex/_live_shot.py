"""临时：对正在运行的 8765 实例截图，只读，不点击任何按钮。"""
import json
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent / "screenshots"
BASE = "http://127.0.0.1:8765"
with urllib.request.urlopen(BASE + "/api/state", timeout=10) as r:
    state = json.load(r)
print("mode =", state.get("mode"), "| identity =", (state.get("identity") or {}).get("member_id"))
errors = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 1080})
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE)
    page.wait_for_timeout(2500)
    page.screenshot(path=str(OUT / "live-now.png"), full_page=True)
    print("brand =", page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--brand').trim()"))
    print("bg =", page.evaluate("getComputedStyle(document.body).backgroundColor"))
    print("eyebrow count =", page.locator(".eyebrow").count())
    print("signal-trigger count =", page.locator(".signal-trigger").count())
    print("h1 =", page.locator("h1").first.inner_text() if page.locator("h1").count() else "(none)")
    print("errors =", errors)
    browser.close()
