"""决定性实验：真实 OS 级鼠标点击打开下拉浮窗，区分「自动化假象」与「用户真实看到的异常」。

背景：Playwright 的 mouse.click 是 CDP 注入事件，不会让窗口成为前台窗口；
Windows 的菜单高亮色在前台/非前台下不同（非前台 = #767676 灰）。
本脚本用 user32.SetCursorPos + mouse_event 发真实系统点击，窗口会被真正激活。

同时输出每个选项行的 1:1 字符图（# = 墨迹，空格 = 背景），用于判断文字是否被裁切。

产物：screenshots/dbg8-report.json、dbg8-<v>-band<N>.txt、dbg8-<v>-open.png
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
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
VK_ESCAPE = 0x1B
KEYEVENTF_KEYUP = 0x0002

FREEZE = "window.setInterval=function(){return 0};"

VARIANTS = [
    ("native", "", "device"),
    ("wide-76", ".device-control select{width:76px}", "device"),
    ("native-identity", "", "identity"),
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


def os_click(x, y):
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.15)
    user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    time.sleep(0.05)
    user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


def os_escape():
    user32.keybd_event(VK_ESCAPE, 0, 0, 0)
    time.sleep(0.05)
    user32.keybd_event(VK_ESCAPE, 0, KEYEVENTF_KEYUP, 0)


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


def analyse_bands(img, rect, scale):
    """按行背景色切分选项行，并给出每行的墨迹范围与 1:1 字符图。"""
    px = img.load()
    rows = []
    for y in range(rect["y0"], rect["y1"]+1):
        row = Counter()
        for x in range(rect["x0"], rect["x1"]+1):
            row[px[x, y][:3]] += 1
        bg = row.most_common(1)[0][0]
        rows.append({"y": y, "bg": bg, "row": row})
    bands = []
    cur = None
    for r in rows:
        if cur and cur["bg"] == r["bg"]:
            cur["y1"] = r["y"]
        else:
            if cur:
                bands.append(cur)
            cur = {"y0": r["y"], "y1": r["y"], "bg": r["bg"]}
    if cur:
        bands.append(cur)

    out = []
    for i, b in enumerate(bands):
        bg = b["bg"]
        ink_pts = []
        for y in range(b["y0"], b["y1"]+1):
            for x in range(rect["x0"], rect["x1"]+1):
                p = px[x, y][:3]
                if abs(lum(p) - lum(bg)) > 40:
                    ink_pts.append((x, y, p))
        item = {"index": i, "y0": b["y0"], "y1": b["y1"],
                "h_px": b["y1"]-b["y0"]+1,
                "h_css": round((b["y1"]-b["y0"]+1)/scale, 2),
                "bg": hexc(bg), "bg_lum": round(lum(bg), 1),
                "ink_pixels": len(ink_pts)}
        if ink_pts:
            xs = [p[0] for p in ink_pts]
            ys = [p[1] for p in ink_pts]
            ink_counter = Counter(p[2] for p in ink_pts)
            ink_main = ink_counter.most_common(1)[0][0]
            item.update({
                "ink_main": hexc(ink_main),
                "ink_main_lum": round(lum(ink_main), 1),
                "contrast": round(abs(lum(ink_main)-lum(bg)), 1),
                "ink_x0": min(xs), "ink_x1": max(xs),
                "ink_y0": min(ys), "ink_y1": max(ys),
                "ink_left_css": round((min(xs)-rect["x0"])/scale, 2),
                "ink_right_css": round((rect["x1"]-max(xs))/scale, 2),
                "ink_w_css": round((max(xs)-min(xs)+1)/scale, 2),
                "ink_h_css": round((max(ys)-min(ys)+1)/scale, 2),
                "clipped_right": bool(max(xs) >= rect["x1"]-1),
                "clipped_left": bool(min(xs) <= rect["x0"]+1),
            })
        out.append(item)
    return out


def band_ascii(img, rect, band):
    px = img.load()
    bg = band["bg"] if isinstance(band.get("bg"), tuple) else None
    lines = []
    for y in range(band["y0"], band["y1"]+1):
        row = []
        for x in range(rect["x0"], rect["x1"]+1):
            p = px[x, y][:3]
            row.append("#" if abs(lum(p) - lum(bg)) > 40 else " ")
        lines.append("".join(row))
    return lines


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
            (OUT/"dbg8-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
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
            "scheme:getComputedStyle(document.documentElement).colorScheme,"
            "hasFocus:document.hasFocus()})")
        report["env"]["screen"] = list(ImageGrab.grab().size)

        probe_pt = page.evaluate(
            "()=>{const el=document.querySelector('.content')||document.body;"
            "const r=el.getBoundingClientRect();return {x:r.left+6,y:r.top+6}}")
        px_x, px_y, scale = to_physical(page, probe_pt["x"], probe_pt["y"], win_rect)
        sample = ImageGrab.grab().getpixel((int(px_x), int(px_y)))[:3]
        report["env"]["occlusion_probe"] = {
            "css": probe_pt, "physical": [int(px_x), int(px_y)], "rgb": list(sample),
            "ok": all(abs(sample[i]-[246, 247, 251][i]) <= 6 for i in range(3))}

        for name, css, kind in VARIANTS:
            tag = page.add_style_tag(content=css) if css else None
            time.sleep(0.3)
            if kind == "identity":
                sel = page.locator("#identity-select")
            else:
                sel = page.locator(".device-control select").nth(0)
            if not sel.count():
                report["variants"].append({"label": name, "skipped": "selector not found"})
                if tag:
                    tag.evaluate("e=>e.remove()")
                continue
            sel.scroll_into_view_if_needed()
            time.sleep(0.4)
            box = sel.bounding_box()
            sx, sy, scale = to_physical(page, box["x"]+box["width"]/2,
                                        box["y"]+box["height"]/2, win_rect)
            sel_rect = {"x0": round(sx-box["width"]*scale/2), "y0": round(sy-box["height"]*scale/2),
                        "x1": round(sx+box["width"]*scale/2), "y1": round(sy+box["height"]*scale/2)}
            region = (max(0, sel_rect["x0"]-60), max(0, sel_rect["y0"]-30),
                      min(2560, sel_rect["x1"]+60), min(1600, sel_rect["y1"]+300))

            case = {"label": name, "css": css, "kind": kind,
                    "select_box_css": {k: round(v, 2) for k, v in box.items()},
                    "select_rect_physical": sel_rect,
                    "select_metrics": sel.evaluate(
                        "e=>{const c=getComputedStyle(e);const r=e.getBoundingClientRect();"
                        "return {w:+r.width.toFixed(2),h:+r.height.toFixed(2),fontSize:c.fontSize,"
                        "padding:c.padding,bg:c.backgroundColor,color:c.color,"
                        "appearance:c.appearance,colorScheme:c.colorScheme}}"),
                    "options": sel.evaluate("e=>[...e.options].map(o=>o.textContent)"),
                    "selected": sel.evaluate("e=>e.selectedOptions[0].textContent"),
                    "attempts": []}

            best = None
            for attempt in range(5):
                os_escape()
                user32.SetCursorPos(5, 5)
                time.sleep(0.7)
                closed = ImageGrab.grab()
                # 真实 OS 点击箭头区域
                os_click(sx + box["width"]*scale/2 - 6, sy)
                time.sleep(1.1)
                is_open = sel.evaluate("e=>e.matches(':open')")
                fg = user32.GetForegroundWindow()
                opened = ImageGrab.grab()
                r = diff_rect(closed, opened, region)
                case["attempts"].append({
                    "n": attempt, "open": is_open,
                    "foreground_is_browser": bool(fg == win["hwnd"]),
                    "rect": r})
                if r and r["w"] <= 240 and 50 <= r["h"] <= 220:
                    best = (r, opened, attempt)
                    break
            if best:
                r, opened, attempt = best
                case["chosen_attempt"] = attempt
                case["popup_rect_physical"] = r
                case["popup_css"] = {"w": round(r["w"]/scale, 2), "h": round(r["h"]/scale, 2)}
                case["popup_dx_css"] = round((r["x0"]-sel_rect["x0"])/scale, 2)
                case["popup_dy_css"] = round((r["y0"]-sel_rect["y1"])/scale, 2)
                bands = analyse_bands(opened, r, scale)
                case["bands"] = bands
                for b in bands:
                    art = band_ascii(opened, r, {"y0": b["y0"], "y1": b["y1"],
                                                 "bg": tuple(int(b["bg"][i:i+2], 16) for i in (0, 2, 4))})
                    (OUT/f"dbg8-{name}-band{b['index']}.txt").write_text(
                        "\n".join(art), encoding="utf-8")
                pad = 12
                opened.crop((max(0, r["x0"]-pad), max(0, r["y0"]-pad),
                             min(2560, r["x1"]+pad+1), min(1600, r["y1"]+pad+1))).save(
                    OUT/f"dbg8-{name}-open.png")
            else:
                case["popup_rect_physical"] = None
            os_escape()
            time.sleep(0.3)
            if tag:
                tag.evaluate("e=>e.remove()")
            report["variants"].append(case)

        report["env"]["errors"] = errors
        browser.close()

    (OUT/"dbg8-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK")


if __name__ == "__main__":
    main()
