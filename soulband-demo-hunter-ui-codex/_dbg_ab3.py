"""下拉浮窗取证 v3：真实屏幕截图，结构化输出，不做接受/拒绝过滤。

- 有界面 Edge + PIL.ImageGrab（headless 截不到原生浮窗）
- 冻结 setInterval，避免 3 秒轮询重绘
- 只在启动时置顶一次；base 与 open 两次抓图之间不再动窗口（v2 的反复置顶会污染 diff）
- 启动时做遮挡自检（页面 --bg 应为 #f6f7fb）
- 始终保存：dbg7-<v>-closed.png / -open.png / -grid.txt / -rows.txt
产物：screenshots/dbg7-report.json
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
    ("scheme-light", ".device-control select,.device-control option{color-scheme:light}"),
    ("opt-bg", ".device-control option{background:#ffffff;color:#555a6e}"),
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


def hexc(c):
    return "%02x%02x%02x" % tuple(c[:3])


def dump_grid(img, rect, rows, cols):
    px = img.load()
    w = rect["x1"] - rect["x0"] + 1
    h = rect["y1"] - rect["y0"] + 1
    lines = []
    for r in range(rows):
        y0 = rect["y0"] + h*r//rows
        y1 = rect["y0"] + max(h*(r+1)//rows, h*r//rows + 1)
        cells = []
        for c in range(cols):
            x0 = rect["x0"] + w*c//cols
            x1 = rect["x0"] + max(w*(c+1)//cols, w*c//cols + 1)
            acc = [0, 0, 0]; n = 0
            for y in range(y0, min(y1, rect["y1"]+1)):
                for x in range(x0, min(x1, rect["x1"]+1)):
                    p = px[x, y]
                    acc[0] += p[0]; acc[1] += p[1]; acc[2] += p[2]; n += 1
            cells.append(hexc([v//max(n, 1) for v in acc]))
        lines.append(" ".join(cells))
    return lines


def dump_rows(img, rect):
    px = img.load()
    out = []
    for y in range(rect["y0"], rect["y1"]+1):
        row = Counter()
        for x in range(rect["x0"], rect["x1"]+1):
            row[px[x, y][:3]] += 1
        bg, n = row.most_common(1)[0]
        inks = [c for c in row if abs(lum(c)-lum(bg)) > 40]
        strongest = max((lum(c) for c in inks), default=lum(bg))
        out.append({"y": y, "bg": hexc(bg), "bg_lum": round(lum(bg), 1),
                    "bg_pct": round(100*n/sum(row.values()), 1),
                    "distinct": len(row),
                    "ink_contrast": round(abs(strongest-lum(bg)), 1)})
    return out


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
            (OUT/"dbg7-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print("NO_WINDOW"); browser.close(); return
        win = wins[0]
        win_rect = win["rect"]
        user32.SetWindowPos(win["hwnd"], HWND_TOPMOST, 0, 0, 0, 0,
                            SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
        user32.SetForegroundWindow(win["hwnd"])
        time.sleep(0.8)

        report["env"]["window"] = win
        report["env"]["page"] = page.evaluate(
            "()=>({dpr:window.devicePixelRatio,ow:window.outerWidth,oh:window.outerHeight,"
            "iw:window.innerWidth,ih:window.innerHeight,sx:window.screenX,sy:window.screenY,"
            "dark:matchMedia('(prefers-color-scheme: dark)').matches,"
            "scheme:getComputedStyle(document.documentElement).colorScheme})")
        report["env"]["screen"] = list(ImageGrab.grab().size)

        probe_pt = page.evaluate(
            "()=>{const el=document.querySelector('.content')||document.body;"
            "const r=el.getBoundingClientRect();return {x:r.left+6,y:r.top+6}}")
        px_x, px_y, scale = to_physical(page, probe_pt["x"], probe_pt["y"], win_rect)
        sample = ImageGrab.grab().getpixel((int(px_x), int(px_y)))[:3]
        report["env"]["occlusion_probe"] = {
            "css": probe_pt, "physical": [int(px_x), int(px_y)], "rgb": list(sample),
            "ok": all(abs(sample[i]-[246, 247, 251][i]) <= 6 for i in range(3))}

        sel = page.locator(".device-control select").nth(0)
        sel.scroll_into_view_if_needed()
        page.mouse.move(3, 3)
        time.sleep(0.5)
        box = sel.bounding_box()
        sx, sy, scale = to_physical(page, box["x"]+box["width"]/2,
                                    box["y"]+box["height"]/2, win_rect)
        sel_rect = {"x0": round(sx-box["width"]*scale/2), "y0": round(sy-box["height"]*scale/2),
                    "x1": round(sx+box["width"]*scale/2), "y1": round(sy+box["height"]*scale/2)}
        # 宽取证区域：左右各扩 60 物理 px，向下 300 物理 px
        region = (max(0, sel_rect["x0"]-60), max(0, sel_rect["y0"]-30),
                  min(2560, sel_rect["x1"]+60), min(1600, sel_rect["y1"]+300))
        region_rect = {"x0": region[0], "y0": region[1], "x1": region[2]-1, "y1": region[3]-1}
        report["env"]["select_rect_physical"] = sel_rect
        report["env"]["region"] = region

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
            best = None
            for attempt in range(6):
                page.keyboard.press("Escape")
                page.mouse.move(3, 3)
                time.sleep(0.8)
                closed = ImageGrab.grab()
                page.mouse.click(box["x"]+box["width"]-5, box["y"]+box["height"]/2)
                time.sleep(1.0)
                is_open = sel.evaluate("e=>e.matches(':open')")
                opened = ImageGrab.grab()
                r = diff_rect(closed, opened, region)
                case["attempts"].append({"n": attempt, "open": is_open, "rect": r})
                # 取高度最接近 3 个选项（≈60–140 物理 px）且宽度 ≤ 200 的那次
                if r and r["w"] <= 220 and 55 <= r["h"] <= 200:
                    best = (r, closed, opened, attempt)
                    break
            if best:
                r, closed, opened, attempt = best
                case["chosen_attempt"] = attempt
                case["popup_rect_physical"] = r
                case["popup_css"] = {"w": round(r["w"]/scale, 2), "h": round(r["h"]/scale, 2)}
                case["popup_dx_css"] = round((r["x0"]-sel_rect["x0"])/scale, 2)
                case["popup_dy_css"] = round((r["y0"]-sel_rect["y1"])/scale, 2)
                pad = 12
                closed.crop((max(0, r["x0"]-pad), max(0, r["y0"]-pad),
                             min(2560, r["x1"]+pad+1), min(1600, r["y1"]+pad+1))).save(
                    OUT/f"dbg7-{name}-closed.png")
                opened.crop((max(0, r["x0"]-pad), max(0, r["y0"]-pad),
                             min(2560, r["x1"]+pad+1), min(1600, r["y1"]+pad+1))).save(
                    OUT/f"dbg7-{name}-open.png")
                (OUT/f"dbg7-{name}-grid.txt").write_text(
                    "\n".join(dump_grid(opened, r, rows=24, cols=18)), encoding="utf-8")
                rows = dump_rows(opened, r)
                (OUT/f"dbg7-{name}-rows.txt").write_text(
                    "\n".join(f"{x['y']} bg={x['bg']} lum={x['bg_lum']} pct={x['bg_pct']} "
                              f"distinct={x['distinct']} contrast={x['ink_contrast']}" for x in rows),
                    encoding="utf-8")
                hist = Counter()
                px = opened.load()
                for y in range(r["y0"], r["y1"]+1):
                    for x in range(r["x0"], r["x1"]+1):
                        hist[px[x, y][:3]] += 1
                total = sum(hist.values())
                case["hist_top"] = [{"rgb": list(c), "n": n, "pct": round(100*n/total, 1)}
                                    for c, n in hist.most_common(8)]
                case["row_bands"] = []
                cur = None
                for x in rows:
                    if cur and cur["bg"] == x["bg"]:
                        cur["y1"] = x["y"]
                        cur["contrast"] = max(cur["contrast"], x["ink_contrast"])
                    else:
                        if cur: case["row_bands"].append(cur)
                        cur = {"y0": x["y"], "y1": x["y"], "bg": x["bg"],
                               "bg_lum": x["bg_lum"], "contrast": x["ink_contrast"]}
                if cur: case["row_bands"].append(cur)
                for b in case["row_bands"]:
                    b["h_css"] = round((b["y1"]-b["y0"]+1)/scale, 2)
            else:
                case["popup_rect_physical"] = None
            page.keyboard.press("Escape")
            time.sleep(0.3)
            if tag:
                tag.evaluate("e=>e.remove()")
            report["variants"].append(case)

        report["env"]["errors"] = errors
        browser.close()

    (OUT/"dbg7-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK")


if __name__ == "__main__":
    main()
