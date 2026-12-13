"""有界面 Edge + 真实屏幕截图：把 <select> 原生下拉浮窗渲染成 ASCII，逐行量墨迹范围，检测裁切。

只读观测，不改任何项目文件。
"""
import ctypes
import json
import time
from pathlib import Path

from PIL import ImageGrab
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8765/"
OUT = Path(__file__).resolve().parent / "screenshots"
OUT.mkdir(exist_ok=True)

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()


def find_window(substr):
    found = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls, 256)
            if cls.value == "Chrome_WidgetWin_1" and substr in buf.value:
                r = (ctypes.c_long * 4)()
                user32.GetWindowRect(hwnd, r)
                found.append((hwnd, r[0], r[1], r[2], r[3]))
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return found


def to_physical(page, cx, cy, win):
    hwnd, wx, wy, ww, wh = win
    info = page.evaluate(
        "()=>({sx:window.screenX,sy:window.screenY,ow:window.outerWidth,"
        "oh:window.outerHeight,iw:window.innerWidth,ih:window.innerHeight,"
        "dpr:window.devicePixelRatio})")
    scale = ww / info["ow"] if info["ow"] else info["dpr"]
    ox = (info["ow"] - info["iw"]) / 2
    oy = (info["oh"] - info["ih"]) - ox
    return (info["sx"] + ox + cx) * scale, (info["sy"] + oy + cy) * scale, scale, info


def diff_rect(base, cur, region):
    x0, y0, x1, y1 = region
    pb = base.load(); pc = cur.load()
    xs = []; ys = []
    for y in range(y0, y1):
        for x in range(x0, x1):
            b = pb[x, y]; c = pc[x, y]
            if abs(b[0]-c[0]) + abs(b[1]-c[1]) + abs(b[2]-c[2]) > 24:
                xs.append(x); ys.append(y)
    if not xs:
        return None
    return {"x0": min(xs), "y0": min(ys), "x1": max(xs), "y1": max(ys),
            "w": max(xs)-min(xs)+1, "h": max(ys)-min(ys)+1}


def ascii_render(img, rect, scale):
    px = img.load()
    lines = []
    for y in range(rect["y0"], rect["y1"] + 1):
        row = []
        for x in range(rect["x0"], rect["x1"] + 1):
            r, g, b = px[x, y]
            s = r + g + b
            if s >= 735:
                row.append(" ")
            elif s >= 690:
                row.append(".")
            elif s >= 600:
                row.append("+")
            elif s >= 420:
                row.append("*")
            else:
                row.append("#")
        lines.append("".join(row))
    return lines


def row_bands(rect, img):
    """按背景色切分浮窗内的条目行，返回每个条带的 y 范围、底色、墨迹 x 范围。"""
    px = img.load()
    bands = []
    cur = None
    for y in range(rect["y0"], rect["y1"] + 1):
        # 取该行最常见颜色作为底色
        from collections import Counter
        c = Counter()
        for x in range(rect["x0"], rect["x1"] + 1):
            c[px[x, y]] += 1
        bg, _ = c.most_common(1)[0]
        ink = [x for x in range(rect["x0"], rect["x1"] + 1)
               if sum(px[x, y]) - sum(bg) > 60 or sum(bg) - sum(px[x, y]) > 60]
        if cur and cur["bg"] == bg:
            cur["y1"] = y
            if ink:
                cur["ink_x0"] = min(cur.get("ink_x0", 10**9), min(ink))
                cur["ink_x1"] = max(cur.get("ink_x1", -1), max(ink))
        else:
            if cur:
                bands.append(cur)
            cur = {"y0": y, "y1": y, "bg": list(bg),
                   "ink_x0": min(ink) if ink else None,
                   "ink_x1": max(ink) if ink else None}
    if cur:
        bands.append(cur)
    for b in bands:
        b["h"] = b["y1"] - b["y0"] + 1
        b["h_css"] = round(b["h"] / 1.5, 2)
        if b["ink_x0"] is not None:
            b["ink_left_gap_css"] = round((b["ink_x0"] - rect["x0"]) / 1.5, 2)
            b["ink_right_gap_css"] = round((rect["x1"] - b["ink_x1"]) / 1.5, 2)
            b["ink_width_css"] = round((b["ink_x1"] - b["ink_x0"] + 1) / 1.5, 2)
    return bands


def main():
    report = {"cases": []}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=False,
                                    args=["--window-position=0,0", "--window-size=1440,940"])
        ctx = browser.new_context(viewport=None)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE, wait_until="networkidle")
        time.sleep(1.5)

        wins = find_window("宿伴")
        report["window"] = wins[0] if wins else None
        if wins:
            user32.ShowWindow(wins[0][0], 9)
            user32.SetForegroundWindow(wins[0][0])
        time.sleep(0.8)

        selects = page.locator(".device-control select")
        sel = selects.nth(0)
        sel.scroll_into_view_if_needed()
        page.mouse.move(3, 3)
        time.sleep(0.4)
        box = sel.bounding_box()
        report["select_box_css"] = box
        report["select_text"] = sel.evaluate("e=>e.selectedOptions[0].textContent")
        report["options"] = sel.evaluate("e=>[...e.options].map(o=>o.textContent)")

        sx, sy, scale, winfo = to_physical(page, box["x"] + box["width"]/2,
                                           box["y"] + box["height"]/2, wins[0])
        report["scale"] = scale
        report["select_physical_rect"] = {
            "x0": round(sx - box["width"]*scale/2), "y0": round(sy - box["height"]*scale/2),
            "x1": round(sx + box["width"]*scale/2), "y1": round(sy + box["height"]*scale/2)}

        pad = 420
        region = (max(0, int(sx-pad)), max(0, int(sy-pad)),
                  min(2560, int(sx+pad)), min(1600, int(sy+pad)))

        rect = None
        opened = None
        base = None
        for attempt in range(4):
            # 确保浮窗关闭后再取基线
            page.keyboard.press("Escape")
            page.mouse.move(3, 3)
            time.sleep(0.9)
            base = ImageGrab.grab()
            base.crop(region).save(OUT / f"dbg3-closed-crop-{attempt}.png")

            page.mouse.click(box["x"] + box["width"] - 5, box["y"] + box["height"]/2)
            time.sleep(1.2)
            is_open = sel.evaluate("e=>e.matches(':open')")
            opened = ImageGrab.grab()
            r = diff_rect(base, opened, region)
            report.setdefault("attempts", []).append(
                {"attempt": attempt, "open": is_open, "rect": r})
            if r:
                rect = r
                break
        report["open"] = sel.evaluate("e=>e.matches(':open')")
        report["popup_rect"] = rect
        if rect:
            report["popup_css"] = {"w": round(rect["w"]/scale, 2), "h": round(rect["h"]/scale, 2)}
            report["bands"] = row_bands(rect, opened)
            report["ascii"] = ascii_render(opened, rect, scale)
            opened.crop((rect["x0"]-30, rect["y0"]-30, rect["x1"]+31, rect["y1"]+31)).save(
                OUT / "dbg3-popup.png")
            opened.crop(region).save(OUT / "dbg3-open-crop.png")
        report["errors"] = errors
        browser.close()

    (OUT / "dbg3-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if report.get("ascii"):
        (OUT / "dbg3-popup-ascii.txt").write_text("\n".join(report["ascii"]), encoding="utf-8")
    print("OK", OUT / "dbg3-report.json")


if __name__ == "__main__":
    main()
