"""Four independent browser identities: explicit sends, scoped inboxes and clause editing."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request
import uuid
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def main():
    folder = ROOT / "tests/.data" / ("messages-ui-" + uuid.uuid4().hex); folder.mkdir(parents=True)
    shots = ROOT / "screenshots/messages"; shots.mkdir(parents=True, exist_ok=True)
    with socket.socket() as sock: sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]
    env = {**os.environ, "SOULBAND_DB": str(folder / "state.sqlite3"), "SOULBAND_CACHE_CONFIG": str(folder / "cache.json"), "SOULBAND_INITIAL_MODE": "demo"}
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(port)], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    base = f"http://127.0.0.1:{port}"; errors = []; checks = []
    def api(path, body=None, who="m1"):
        with urllib.request.urlopen(urllib.request.Request(base + "/api" + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Member-Id": who}), timeout=5) as r: return json.load(r)
    try:
        for _ in range(100):
            try: api("/health"); break
            except OSError: time.sleep(.1)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            sender = browser.new_page(viewport={"width": 1440, "height": 1100}); sender.on("pageerror", lambda e: errors.append(str(e)))
            recipients = []
            for who in ("m2", "m3", "m4"):
                code = api("/access/code", {"member_id": who})["code"]
                token = api("/access/redeem", {"code": code})["token"]
                context = browser.new_context(viewport={"width": 1100, "height": 900})
                context.add_init_script("sessionStorage.setItem('soulband-token'," + json.dumps(token) + ");")
                page = context.new_page(); page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(base); expect(page.locator("#identity-select")).to_be_disabled(); recipients.append(page)
            sender.goto(base)
            sender.get_by_role("button", name="私密沟通", exact=True).click()
            sender.locator("#private-text").fill("晚上听见唱歌影响休息")
            sender.locator("#private-context").fill("PRIVATE-RAW-MARKER")
            sender.get_by_role("button", name="帮我整理表达", exact=True).click()
            expect(sender.locator("#peer-message-form")).to_be_visible()
            assert all(not api("/state", who=who)["reminders"] for who in ("m2", "m3", "m4"))
            checks.append("generation_does_not_send")
            sender.locator("#message-text").fill("我准备休息了，可以先暂停唱歌吗？")
            sender.locator("#message-anonymous").select_option("anonymous")
            sender.get_by_role("button", name="预览并选择发送", exact=True).click()
            expect(sender.get_by_role("heading", name="确认发送留言")).to_be_visible()
            assert all(not api("/state", who=who)["reminders"] for who in ("m2", "m3", "m4"))
            sender.screenshot(path=str(shots / "01-confirm-anonymous.png"), full_page=False)
            sender.get_by_role("button", name="确认发送", exact=True).click()
            expect(sender.get_by_role("button", name="本条留言已发送", exact=True)).to_be_disabled()
            checks.append("explicit_confirm_broadcasts_to_three_recipients")
            for page in recipients:
                expect(page.locator(".inbox-button .count")).to_have_text("1", timeout=15000)
                page.get_by_role("button", name="我的提醒", exact=True).click()
                expect(page.locator(".notification")).to_contain_text("匿名舍友")
                expect(page.locator(".notification")).not_to_contain_text("小林")
                expect(page.locator(".notification")).not_to_contain_text("PRIVATE-RAW-MARKER")
            recipients[0].screenshot(path=str(shots / "02-recipient-inbox.png"), full_page=True)
            checks.append("three_paired_clients_receive_anonymous_inbox_and_unread_badge")
            recipients[0].get_by_role("button", name="我已读到", exact=True).click()
            expect(recipients[0].locator(".notification.unread")).to_have_count(0)
            checks.append("recipient_marks_message_read")
            sender.locator("#message-text").fill("明天想和你商量一下访客安排。")
            sender.locator("#message-anonymous").select_option("named")
            for who in ("m3", "m4"): sender.locator(f'[name="message-recipient"][value="{who}"]').uncheck()
            sender.get_by_role("button", name="预览并选择发送", exact=True).click()
            sender.get_by_role("button", name="确认发送", exact=True).click()
            expect(recipients[0].locator(".notification")).to_have_count(2, timeout=15000)
            expect(recipients[0].locator(".notification").first).to_contain_text("小林")
            assert all(len(api("/state", who=who)["reminders"]) == 1 for who in ("m3", "m4"))
            checks.append("named_message_only_reaches_selected_member")
            # Dynamic block editing preserves existing active version until new approvals.
            api("/proposals/generate", {})
            sender.get_by_role("button", name="诉求与公约", exact=True).click()
            sender.get_by_role("button", name="修改为新版本", exact=True).click()
            sender.get_by_role("button", name="新增文字板块", exact=True).click()
            block = sender.locator("[data-clause-index]").last
            block.locator(".clause-title").fill("访客与物品借用")
            block.locator(".clause-text").fill("带访客来寝室前先商量；借用他人物品先征得本人同意。")
            sender.screenshot(path=str(shots / "03-custom-covenant-section.png"), full_page=False)
            sender.get_by_role("button", name="保存为新版本", exact=True).click()
            expect(sender.locator(".clause-block").last).to_contain_text("访客与物品借用")
            assert not api("/state")["proposals"][-1]["approvals"]
            checks.append("custom_named_section_saved_as_unapproved_new_version")
            sender.get_by_role("button", name="修改为新版本", exact=True).click()
            sender.locator("[data-clause-index]").last.get_by_role("button", name="删除此板块").click()
            sender.get_by_role("button", name="保存为新版本", exact=True).click()
            expect(sender.locator(".clause-block").filter(has_text="访客与物品借用")).to_have_count(0)
            checks.append("section_can_be_removed_without_overwriting_old_version")
            recipients[0].set_viewport_size({"width": 390, "height": 844})
            assert recipients[0].evaluate("document.documentElement.scrollWidth <= innerWidth")
            recipients[0].screenshot(path=str(shots / "04-mobile-inbox.png"), full_page=True)
            checks.append("mobile_inbox_no_overflow")
            assert not errors, errors
            browser.close()
        report = {"checks": checks, "count": len(checks), "errors": errors, "physical_phones": False, "model_mode": "explicit_demo"}
        (shots / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally: server.terminate(); server.wait(timeout=10)


if __name__ == "__main__": main()
