"""Actual Edge UI + existing Ollama; isolated preferences/DB, no model download."""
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
    folder = ROOT / "tests/.data" / ("cache-private-ui-" + uuid.uuid4().hex)
    folder.mkdir(parents=True)
    with socket.socket() as sock: sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]
    env = {**os.environ, "SOULBAND_DB": str(folder / "test.sqlite3"), "SOULBAND_CACHE_CONFIG": str(folder / "preferences.json"), "SOULBAND_INITIAL_MODE": "demo"}
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(port)], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    base = f"http://127.0.0.1:{port}"; errors = []; checks = []
    shots = ROOT / "screenshots/cache-private"; shots.mkdir(parents=True, exist_ok=True)
    def get(path):
        with urllib.request.urlopen(base + path, timeout=5) as r: return json.load(r)
    try:
        for _ in range(100):
            try: get("/api/health"); break
            except OSError: time.sleep(.1)
        request = urllib.request.Request(base + "/api/settings", method="PUT", data=json.dumps({"mode": "ollama", "model": "qwen2.5:7b"}).encode(), headers={"Content-Type": "application/json"})
        urllib.request.urlopen(request, timeout=5).close()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1100})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base)
            page.get_by_role("button", name="私密沟通", exact=True).click()
            page.locator("#private-text").fill("晚上听见唱歌影响睡眠")
            page.locator("#private-recipient").fill("关系不错的舍友")
            page.locator("#private-request").fill("我准备休息时先暂停唱歌，其他时间一起商量")
            page.locator("#private-context").fill("不想让对方觉得我在指责")
            page.get_by_role("button", name="帮我整理表达", exact=True).click()
            expect(page.locator(".reply")).to_be_visible(timeout=150000)
            reply = page.locator(".reply").inner_text()
            assert "我" in reply and "唱歌" in reply, reply
            assert not any(v in reply for v in ("你的睡眠", "建议你戴", "你可以试试")), reply
            page.screenshot(path=str(shots / "01-first-person-real-model.png"), full_page=True)
            checks.append("real_model_first_person_communication")
            page.locator("#private-recipient").fill("")
            page.locator("#private-request").fill("")
            page.locator("#private-context").fill("")
            page.get_by_role("button", name="帮我整理表达", exact=True).click()
            expect(page.get_by_role("button", name="帮我整理表达", exact=True)).to_be_enabled(timeout=150000)
            short_reply = page.locator(".reply").inner_text()
            assert "我" in short_reply and "唱歌" in short_reply, short_reply
            assert not any(v in short_reply for v in ("你的睡眠", "建议你戴", "你可以试试")), short_reply
            page.screenshot(path=str(shots / "01b-short-need-real-model.png"), full_page=True)
            checks.append("short_need_without_pre_written_message")
            assert "不想让对方觉得我在指责" not in json.dumps(get("/api/state"), ensure_ascii=False)
            checks.append("private_context_not_in_shared_state")
            page.get_by_role("button", name="模型连接", exact=True).click()
            selected = folder / "中文缓存 目录"
            page.locator("#cache-directory").fill(str(selected))
            page.get_by_role("button", name="保存缓存目录", exact=True).click()
            expect(page.get_by_text("缓存目录已保存。模型请重新准备，桌面网页缓存重启生效；旧文件保留原位。", exact=True)).to_be_visible()
            page.reload()
            page.get_by_role("button", name="模型连接", exact=True).click()
            expect(page.locator("#cache-directory")).to_have_value(str(selected))
            assert get("/api/cache/settings")["models_directory"] == str(selected / "ollama/models")
            page.screenshot(path=str(shots / "02-cache-directory-persisted.png"), full_page=True)
            checks.append("directory_saved_and_survives_reload")
            assert not get("/api/settings/local-setup")["running"]
            checks.append("saving_cache_does_not_download_or_migrate_models")
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
            page.screenshot(path=str(shots / "03-mobile-cache.png"), full_page=True)
            checks.append("mobile_no_horizontal_overflow")
            assert not errors, errors
            browser.close()
        report = {"checks": checks, "count": len(checks), "errors": errors, "real_ollama": True, "model": "qwen2.5:7b", "reply": reply, "short_reply": short_reply, "model_download_performed": False}
        (shots / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally: process.terminate(); process.wait(timeout=10)


if __name__ == "__main__": main()
