"""A/B 探针：真实屏幕截图对比不同 CSS 方案下 <select> 原生下拉浮窗的配色与尺寸。

- 有界面 Edge + PIL.ImageGrab（headless 截不到原生浮窗）
- 注入测试专用脚本冻结 setInterval，避免 3 秒轮询重绘污染 diff
- 不修改任何项目文件，只在页面内 add_style_tag / add_init_script
产物：screenshots/dbg5-report.json、screenshots/dbg5-<variant>-ascii.txt、dbg5-<variant>-popup.png
"""
import ctypes
import json
import time
from collections import Counter
from pathlib import Path

from PIL import ImageGrab
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8765/"
OUT = Path(__file__).resolve().parent / "screenshots"
OUT.mkdir(exist_ok=True)

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()

ARROW = ("background:url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' "
         "width='10' height='6'%3E%3Cpath d='M1 1l4 4 4-4' stroke='%23555a6e' "
         "stroke-width='1.5' fill='none' stroke-linecap='round'/%3E%3C/svg%3E\") "
         "no-repeat right 5px center/10px 6px")

VARIANTS = [
    ("base", ""),
    ("scheme-select", ".device-control select,.device-control option{color-scheme:light}"),
    ("scheme-root", ":root{color-scheme:light}"),
    ("scheme-root-opt", ":root{color-scheme:light}.device-control option{background:#fff;color:#555a6e}"),
    ("appearance-none", ".device-control select{-webkit-appearance:none;appearance:none;"
                        "padding:2px 18px 2px 6px;" + ARROW + "}"),
    ("wide-76", ".device-control select{width:76px}"),
]

FREEZE = "window.setInterval=function(){return 0};"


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
        "oh:window.outerHeight,iw:window.innerWidth,ih:window.innerHeight})")
    scale = ww / info["ow"] if info["ow"] else 1.0
    ox = (info["ow"] - info["iw"]) / 2
    oy = (info["oh"] - info["ih"]) - ox
    return (info["sx"] + ox + cx) * scale, (info["sy"] + oy + cy) * scale, scale


def diff_rect(base, cur, region, thresh=24):
    x0, y0, x1, y1 = region
    pb = base.load(); pc = cur.load()
    xs = []; ys = []
    for y in range(y0, y1):
        for x in range(x0, x1):
            b = pb[x, y]; c = pc[x, y]
            if abs(b[0]-c[0]) + abs(b[1]-c[1]) + abs(b[2]-c[2]) > thresh:
                xs.append(x); ys.append(y)
    if not xs:
        return None
    return {"x0": min(xs), "y0": min(ys), "x1": max(xs), "y1": max(ys),
            "w": max(xs)-min(xs)+1, "h": max(ys)-min(ys)+1}


def quant(c):
    return tuple((v // 8) * 8 for v in c[:3])


def analyse(img, rect, scale):
    px = img.load()
    hist = Counter()
    for y in range(rect["y0"], rect["y1"] + 1):
        for x in range(rect["x0"], rect["x1"] + 1):
            hist[quant(px[x, y])] += 1
    total = sum(hist.values())
    top = [{"rgb": list(c), "n": n, "pct": round(100*n/total, 1)} for c, n in hist.most_common(10)]

    light = sum(n for c, n in hist.items() if sum(c) >= 600)
    dark = sum(n for c, n in hist.items() if sum(c) <= 420)
    mid = total - light - dark

    bands = []
    cur = None
    for y in range(rect["y0"], rect["y1"] + 1):
        row = Counter()
        for x in range(rect["x0"], rect["x1"] + 1):
            row[quant(px[x, y])] += 1
        bg = row.most_common(1)[0][0]
        ink = [x for x in range(rect["x0"], rect["x1"] + 1)
               if abs(sum(quant(px[x, y])) - sum(bg)) > 60]
        if cur and cur["bg"] == bg:
            cur["y1"] = y
            if ink:
                cur["ix0"] = min(cur["ix0"], min(ink)) if cur["ix0"] is not None else min(ink)
                cur["ix1"] = max(cur["ix1"], max(ink)) if cur["ix1"] is not None else max(ink)
        else:
            if cur:
                bands.append(cur)
            cur = {"y0": y, "y1": y, "bg": bg,
                   "ix0": min(ink) if ink else None,
                   "ix1": max(ink) if ink else None}
    if cur:
        bands.append(cur)
    band_out = []
    for b in bands:
        item = {"y0": b["y0"], "y1": b["y1"],
                "h_css": round((b["y1"]-b["y0"]+1)/scale, 2), "bg": list(b["bg"])}
        if b["ix0"] is not None:
            item["ink_left_css"] = round((b["ix0"]-rect["x0"])/scale, 2)
            item["ink_right_css"] = round((rect["x1"]-b["ix1"])/scale, 2)
            item["ink_w_css"] = round((b["ix1"]-b["ix0"]+1)/scale, 2)
        band_out.append(item)

    # 1:1 字符图：按量化色映射字符
    order = [c for c, _ in hist.most_common(6)]
    legend = {"#": order[0] if order else None}
    chars = ["#", "@", "+", "=", ":", "."]
    legend = {chars[i]: list(order[i]) for i in range(min(len(order), len(chars)))}
    lines = []
    for y in range(rect["y0"], rect["y1"] + 1):
        row = []
        for x in range(rect["x0"], rect["x1"] + 1):
            q = quant(px[x, y])
            ch = "?"
            for i, c in enumerate(order[:len(chars)]):
                if q == c:
                    ch = chars[i]
                    break
            row.append(ch)
        lines.append("".join(row))
    return {"hist_top": top, "light_pct": round(100*light/total, 1),
            "dark_pct": round(100*dark/total, 1), "mid_pct": round(100*mid/total, 1),
            "bands": band_out, "legend": legend, "ascii": lines}


def probe(page, win, locator, label, attempts=6):
    sel = locator
    sel.scroll_into_view_if_needed()
    page.mouse.move(3, 3)
    time.sleep(0.5)
    box = sel.bounding_box()
    sx, sy, scale = to_physical(page, box["x"] + box["width"]/2,
                                box["y"] + box["height"]/2, win)
    sel_rect = {"x0": round(sx - box["width"]*scale/2), "y0": round(sy - box["height"]*scale/2),
                "x1": round(sx + box["width"]*scale/2), "y1": round(sy + box["height"]*scale/2)}
    region = (max(0, sel_rect["x0"] - 12), max(0, sel_rect["y0"] - 4),
              min(2560, sel_rect["x1"] + 12), min(1600, sel_rect["y1"] + 230))

    case = {"label": label, "select_box_css": box, "select_rect_physical": sel_rect,
            "scale": scale, "region": region,
            "metrics": sel.evaluate(
                "e=>{const c=getComputedStyle(e);const r=e.getBoundingClientRect();"
                "return {w:+r.width.toFixed(2),h:+r.height.toFixed(2),fontSize:c.fontSize,"
                "padding:c.padding,border:c.border,borderRadius:c.borderRadius,"
                "bg:c.backgroundColor,color:c.color,appearance:c.appearance,"
                "colorScheme:c.colorScheme,lineHeight:c.lineHeight}}"),
            "option_style": sel.evaluate(
                "e=>{const o=e.options[0];const c=getComputedStyle(o);"
                "return {bg:c.backgroundColor,color:c.color,fontSize:c.fontSize,padding:c.padding}}"),
            "attempts": []}

    rect = None
    opened = None
    for attempt in range(attempts):
        page.keyboard.press("Escape")
        page.mouse.move(3, 3)
        time.sleep(0.8)
        base = ImageGrab.grab()
        page.mouse.click(box["x"] + box["width"] - 5, box["y"] + box["height"]/2)
        time.sleep(1.0)
        is_open = sel.evaluate("e=>e.matches(':open')")
        shot = ImageGrab.grab()
        r = diff_rect(base, shot, region)
        ok = bool(r and 60 <= r["h"] <= 260)
        case["attempts"].append({"n": attempt, "open": is_open,
                                 "rect": r if r else None, "accepted": ok})
        if ok:
            rect, opened = r, shot
            break
    case["open"] = sel.evaluate("e=>e.matches(':open')")
    case["popup_rect_physical"] = rect
    if rect and opened:
        case["popup_css"] = {"w": round(rect["w"]/scale, 2), "h": round(rect["h"]/scale, 2)}
        case["popup_dx_css"] = round((rect["x0"] - sel_rect["x0"])/scale, 2)
        case["popup_dy_css"] = round((rect["y0"] - sel_rect["y1"])/scale, 2)
        info = analyse(opened, rect, scale)
        ascii_lines = info.pop("ascii")
        case.update(info)
        (OUT / f"dbg5-{label}-ascii.txt").write_text(
            "\n".join(ascii_lines), encoding="utf-8")
        pad = 16
        opened.crop((max(0, rect["x0"]-pad), max(0, rect["y0"]-pad),
                     min(2560, rect["x1"]+pad+1), min(1600, rect["y1"]+pad+1))).save(
            OUT / f"dbg5-{label}-popup.png")
    page.keyboard.press("Escape")
    time.sleep(0.4)
    return case


def main():
    report = {"variants": [], "env": {}}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=False,
                                    args=["--window-position=0,0", "--window-size=1440,940"])
        ctx = browser.new_context(viewport=None)
        ctx.add_init_script(FREEZE)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE, wait_until="networkidle")
        time.sleep(1.2)

        wins = find_window("宿伴")
        report["env"]["window"] = wins[0] if wins else None
        if not wins:
            (OUT / "dbg5-report.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print("NO_WINDOW")
            browser.close()
            return
        win = wins[0]
        user32.ShowWindow(win[0], 9)
        user32.SetForegroundWindow(win[0])
        time.sleep(0.8)

        report["env"]["page"] = page.evaluate(
            "()=>({dpr:window.devicePixelRatio,ow:window.outerWidth,oh:window.outerHeight,"
            "iw:window.innerWidth,ih:window.innerHeight,sx:window.screenX,sy:window.screenY,"
            "dark:matchMedia('(prefers-color-scheme: dark)').matches,"
            "scheme:getComputedStyle(document.documentElement).colorScheme})")

        for name, css in VARIANTS:
            tag = page.add_style_tag(content=css) if css else None
            time.sleep(0.3)
            case = probe(page, win, page.locator(".device-control select").nth(0),
                         f"device-{name}")
            case["css"] = css
            report["variants"].append(case)
            if tag:
                tag.evaluate("e=>e.remove()")
            time.sleep(0.3)

        ident = page.locator("#identity-select")
        if ident.count():
            case = probe(page, win, ident, "identity-base")
            case["css"] = ""
            report["variants"].append(case)

        report["env"]["errors"] = errors
        browser.close()

    (OUT / "dbg5-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK")


if __name__ == "__main__":
    main()
