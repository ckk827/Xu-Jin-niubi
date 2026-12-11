"""A/B 探针 v2：真实屏幕截图对比 <select> 原生下拉浮窗配色，窗口强制置顶并做遮挡自检。

- 有界面 Edge + PIL.ImageGrab（headless 截不到原生浮窗）
- 冻结 setInterval，避免 3 秒轮询重绘污染 diff
- SetWindowPos(HWND_TOPMOST) 强制浏览器与弹出窗口置顶（否则会被别的窗口遮挡）
- 遮挡自检：抓取页面已知浅色区域，若不是 ~#f6f7fb 则判定被遮挡，本次结果作废
- 不修改任何项目文件，只在页面内 add_style_tag / add_init_script
产物：screenshots/dbg6-report.json、dbg6-<variant>-grid.txt、dbg6-<variant>-popup.png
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
user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                               ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
HWND_TOPMOST = ctypes.c_void_p(-1)
SWP_NOMOVE, SWP_NOSIZE, SWP_SHOWWINDOW = 0x0002, 0x0001, 0x0040

FREEZE = "window.setInterval=function(){return 0};"

VARIANTS = [
    ("base", ""),
    ("opt-bg", ".device-control option{background:#ffffff;color:#555a6e}"),
    ("scheme-light", ".device-control select,.device-control option{color-scheme:light}"),
    ("scheme-opt-bg", ".device-control select{color-scheme:light}"
                      ".device-control option{background:#ffffff;color:#555a6e}"),
]


def enum_windows():
    out = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls, 256)
            r = (ctypes.c_long * 4)()
            user32.GetWindowRect(hwnd, r)
            out.append({"hwnd": hwnd, "title": buf.value, "cls": cls.value,
                        "rect": [r[0], r[1], r[2], r[3]]})
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return out


def raise_topmost(hwnds):
    for h in hwnds:
        user32.SetWindowPos(h, HWND_TOPMOST, 0, 0, 0, 0,
                            SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)


def to_physical(page, cx, cy, win_rect):
    info = page.evaluate(
        "()=>({sx:window.screenX,sy:window.screenY,ow:window.outerWidth,"
        "oh:window.outerHeight,iw:window.innerWidth,ih:window.innerHeight})")
    ww = win_rect[2] - win_rect[0]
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


def lum(c):
    return 0.2126*c[0] + 0.7152*c[1] + 0.0722*c[2]


def grid(img, rect, rows=14, cols=26):
    px = img.load()
    w = rect["x1"] - rect["x0"] + 1
    h = rect["y1"] - rect["y0"] + 1
    lines = []
    cells = []
    for r in range(rows):
        y0 = rect["y0"] + h*r//rows
        y1 = rect["y0"] + max(h*(r+1)//rows, h*r//rows + 1)
        row = []
        for c in range(cols):
            x0 = rect["x0"] + w*c//cols
            x1 = rect["x0"] + max(w*(c+1)//cols, w*c//cols + 1)
            acc = [0, 0, 0]; n = 0
            for y in range(y0, min(y1, rect["y1"]+1)):
                for x in range(x0, min(x1, rect["x1"]+1)):
                    p = px[x, y]
                    acc[0] += p[0]; acc[1] += p[1]; acc[2] += p[2]; n += 1
            avg = tuple(v//max(n, 1) for v in acc)
            cells.append(avg)
            row.append("%02x%02x%02x" % avg)
        lines.append(" ".join(row))
    return lines, cells


def analyse(img, rect, scale):
    px = img.load()
    hist = Counter()
    for y in range(rect["y0"], rect["y1"]+1):
        for x in range(rect["x0"], rect["x1"]+1):
            hist[px[x, y][:3]] += 1
    total = sum(hist.values())
    top = [{"rgb": list(c), "n": n, "pct": round(100*n/total, 1)} for c, n in hist.most_common(8)]
    lums = [lum(c) for c in hist]
    weights = [n for _, n in hist.most_common()]
    avg_lum = sum(lum(c)*n for c, n in hist.items())/total
    # 逐行：背景（众数）与文字（与背景亮度差最大者），用于判断可读性
    rows = []
    for y in range(rect["y0"], rect["y1"]+1):
        row = Counter()
        for x in range(rect["x0"], rect["x1"]+1):
            row[px[x, y][:3]] += 1
        bg = row.most_common(1)[0][0]
        ink = [c for c in row if abs(lum(c)-lum(bg)) > 40]
        rows.append({"y": y, "bg": list(bg), "bg_lum": round(lum(bg), 1),
                     "ink_lum": round(max((lum(c) for c in ink), default=lum(bg)), 1),
                     "contrast": round(abs(max((lum(c) for c in ink), default=lum(bg)) - lum(bg)), 1)})
    return {"hist_top": top, "avg_lum": round(avg_lum, 1),
            "lum_min": round(min(lums), 1), "lum_max": round(max(lums), 1),
            "rows": rows}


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

        wins = [w for w in enum_windows()
                if w["cls"] == "Chrome_WidgetWin_1" and "宿伴" in w["title"]]
        if not wins:
            report["env"]["error"] = "no window"
            (OUT/"dbg6-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print("NO_WINDOW"); browser.close(); return
        win = wins[0]
        win_rect = win["rect"]
        raise_topmost([win["hwnd"]])
        time.sleep(0.6)

        report["env"]["window"] = win
        report["env"]["page"] = page.evaluate(
            "()=>({dpr:window.devicePixelRatio,ow:window.outerWidth,oh:window.outerHeight,"
            "iw:window.innerWidth,ih:window.innerHeight,sx:window.screenX,sy:window.screenY,"
            "dark:matchMedia('(prefers-color-scheme: dark)').matches,"
            "scheme:getComputedStyle(document.documentElement).colorScheme})")
        report["env"]["screen"] = list(ImageGrab.grab().size)

        # 遮挡自检：页面 --bg 应为 #f6f7fb
        probe_pt = page.evaluate(
            "()=>{const el=document.querySelector('.content')||document.body;"
            "const r=el.getBoundingClientRect();return {x:r.left+6,y:r.top+6}}")
        px_x, px_y, scale = to_physical(page, probe_pt["x"], probe_pt["y"], win_rect)
        shot = ImageGrab.grab()
        sample = shot.getpixel((int(px_x), int(px_y)))[:3]
        report["env"]["occlusion_probe"] = {"css": probe_pt, "physical": [int(px_x), int(px_y)],
                                            "rgb": list(sample),
                                            "expected_bg": [246, 247, 251],
                                            "ok": all(abs(sample[i]-[246,247,251][i]) <= 6 for i in range(3))}

        sel = page.locator(".device-control select").nth(0)
        sel.scroll_into_view_if_needed()
        page.mouse.move(3, 3)
        time.sleep(0.5)
        box = sel.bounding_box()
        sx, sy, scale = to_physical(page, box["x"]+box["width"]/2,
                                    box["y"]+box["height"]/2, win_rect)
        sel_rect = {"x0": round(sx-box["width"]*scale/2), "y0": round(sy-box["height"]*scale/2),
                    "x1": round(sx+box["width"]*scale/2), "y1": round(sy+box["height"]*scale/2)}
        region = (max(0, sel_rect["x0"]-40), max(0, sel_rect["y0"]-40),
                  min(2560, sel_rect["x1"]+40), min(1600, sel_rect["y1"]+300))

        for name, css in VARIANTS:
            tag = page.add_style_tag(content=css) if css else None
            time.sleep(0.3)
            case = {"label": name, "css": css,
                    "select_metrics": sel.evaluate(
                        "e=>{const c=getComputedStyle(e);const r=e.getBoundingClientRect();"
                        "return {w:+r.width.toFixed(2),h:+r.height.toFixed(2),fontSize:c.fontSize,"
                        "padding:c.padding,bg:c.backgroundColor,color:c.color,"
                        "appearance:c.appearance,colorScheme:c.colorScheme}}"),
                    "option_style": sel.evaluate(
                        "e=>{const c=getComputedStyle(e.options[0]);"
                        "return {bg:c.backgroundColor,color:c.color,fontSize:c.fontSize}}"),
                    "attempts": []}
            rect = None; opened = None
            for attempt in range(6):
                page.keyboard.press("Escape")
                page.mouse.move(3, 3)
                time.sleep(0.7)
                raise_topmost([w["hwnd"] for w in enum_windows() if w["cls"] == "Chrome_WidgetWin_1"])
                time.sleep(0.3)
                base_img = ImageGrab.grab()
                page.mouse.click(box["x"]+box["width"]-5, box["y"]+box["height"]/2)
                time.sleep(0.9)
                pop_wins = [w for w in enum_windows() if w["cls"] == "Chrome_WidgetWin_1"]
                raise_topmost([w["hwnd"] for w in pop_wins])
                time.sleep(0.4)
                is_open = sel.evaluate("e=>e.matches(':open')")
                open_img = ImageGrab.grab()
                r = diff_rect(base_img, open_img, region)
                ok = bool(r and 60 <= r["h"] <= 300 and r["w"] <= 200)
                case["attempts"].append({"n": attempt, "open": is_open,
                                         "rect": r, "accepted": ok,
                                         "windows": [{"t": w["title"][:20], "r": w["rect"]} for w in pop_wins]})
                if ok:
                    rect, opened = r, open_img
                    break
            if rect and opened:
                case["popup_rect_physical"] = rect
                case["popup_css"] = {"w": round(rect["w"]/scale, 2), "h": round(rect["h"]/scale, 2)}
                case["popup_dx_css"] = round((rect["x0"]-sel_rect["x0"])/scale, 2)
                case["popup_dy_css"] = round((rect["y0"]-sel_rect["y1"])/scale, 2)
                info = analyse(opened, rect, scale)
                rows = info.pop("rows")
                case.update(info)
                # 汇总行带：按背景色合并
                bands = []
                cur = None
                for rr in rows:
                    key = tuple(rr["bg"])
                    if cur and cur["bg"] == key:
                        cur["y1"] = rr["y"]; cur["contrast"] = max(cur["contrast"], rr["contrast"])
                    else:
                        if cur: bands.append(cur)
                        cur = {"y0": rr["y"], "y1": rr["y"], "bg": list(key),
                               "bg_lum": rr["bg_lum"], "contrast": rr["contrast"]}
                if cur: bands.append(cur)
                case["bands"] = [{"y0": b["y0"], "y1": b["y1"],
                                  "h_css": round((b["y1"]-b["y0"]+1)/scale, 2),
                                  "bg": b["bg"], "bg_lum": b["bg_lum"],
                                  "max_contrast": b["contrast"]} for b in bands]
                glines, _ = grid(opened, rect)
                (OUT/f"dbg6-{name}-grid.txt").write_text("\n".join(glines), encoding="utf-8")
                pad = 16
                opened.crop((max(0, rect["x0"]-pad), max(0, rect["y0"]-pad),
                             min(2560, rect["x1"]+pad+1), min(1600, rect["y1"]+pad+1))).save(
                    OUT/f"dbg6-{name}-popup.png")
            else:
                case["popup_rect_physical"] = None
            page.keyboard.press("Escape")
            time.sleep(0.3)
            if tag:
                tag.evaluate("e=>e.remove()")
            report["variants"].append(case)

        report["env"]["errors"] = errors
        browser.close()

    (OUT/"dbg6-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK")


if __name__ == "__main__":
    main()
