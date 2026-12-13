"""有界面 Edge + 真实屏幕截图：把 <select> 原生下拉浮窗按 1:1 像素转成字符图，逐行量底色与墨迹。

- diff 区域限制在 select 正下方的窄列，避免 3 秒轮询重绘造成的整页噪声
- 对比：设备信号 select（伙伴此刻）与顶栏 #identity-select（参考）
只读观测，不改任何项目文件。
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


def ascii_art(img, rect):
    px = img.load()
    lines = []
    for y in range(rect["y0"], rect["y1"] + 1):
        row = []
        for x in range(rect["x0"], rect["x1"] + 1):
            r, g, b = px[x, y]
            s = r + g + b
            row.append(" " if s >= 735 else "." if s >= 690 else "+" if s >= 600
                       else "*" if s >= 420 else "#")
        lines.append("".join(row))
    return lines


def row_bands(img, rect, scale):
    px = img.load()
    bands = []
    cur = None
    for y in range(rect["y0"], rect["y1"] + 1):
        c = Counter()
        for x in range(rect["x0"], rect["x1"] + 1):
            c[px[x, y]] += 1
        bg = c.most_common(1)[0][0]
        ink = [x for x in range(rect["x0"], rect["x1"] + 1)
               if abs(sum(px[x, y]) - sum(bg)) > 60]
        if cur and cur["bg"] == bg:
            cur["y1"] = y
            if ink:
                cur["ink_x0"] = min(cur["ink_x0"], min(ink)) if cur["ink_x0"] is not None else min(ink)
                cur["ink_x1"] = max(cur["ink_x1"], max(ink)) if cur["ink_x1"] is not None else max(ink)
        else:
            if cur:
                bands.append(cur)
            cur = {"y0": y, "y1": y, "bg": list(bg),
                   "ink_x0": min(ink) if ink else None,
                   "ink_x1": max(ink) if ink else None}
    if cur:
        bands.append(cur)
    out = []
    for b in bands:
        item = {"y0": b["y0"], "y1": b["y1"], "h_px": b["y1"]-b["y0"]+1,
                "h_css": round((b["y1"]-b["y0"]+1)/scale, 2), "bg": b["bg"]}
        if b["ink_x0"] is not None:
            item["ink_left_gap_css"] = round((b["ink_x0"]-rect["x0"])/scale, 2)
            item["ink_right_gap_css"] = round((rect["x1"]-b["ink_x1"])/scale, 2)
            item["ink_width_css"] = round((b["ink_x1"]-b["ink_x0"]+1)/scale, 2)
        out.append(item)
    return out


def probe_select(page, win, locator, label, report, extra=None):
    sel = locator
    sel.scroll_into_view_if_needed()
    page.mouse.move(3, 3)
    time.sleep(0.5)
    box = sel.bounding_box()
    sx, sy, scale = to_physical(page, box["x"] + box["width"]/2,
                                box["y"] + box["height"]/2, win)
    sel_rect = {"x0": round(sx - box["width"]*scale/2), "y0": round(sy - box["height"]*scale/2),
                "x1": round(sx + box["width"]*scale/2), "y1": round(sy + box["height"]*scale/2)}
    # 窄列：select 左右各扩 24 物理 px，向下 260 物理 px
    region = (max(0, sel_rect["x0"] - 24), max(0, sel_rect["y0"] - 6),
              min(2560, sel_rect["x1"] + 24), min(1600, sel_rect["y1"] + 260))

    case = {"label": label, "select_box_css": box, "select_rect_physical": sel_rect,
            "scale": scale, "region": region,
            "selected_text": sel.evaluate("e=>e.selectedOptions[0].textContent"),
            "options": sel.evaluate("e=>[...e.options].map(o=>o.textContent)"),
            "metrics": sel.evaluate(
                "e=>{const c=getComputedStyle(e);const r=e.getBoundingClientRect();"
                "return {w:r.width,h:r.height,fontSize:c.fontSize,padding:c.padding,"
                "border:c.border,borderRadius:c.borderRadius,bg:c.backgroundColor,"
                "color:c.color,appearance:c.appearance,colorScheme:c.colorScheme,"
                "lineHeight:c.lineHeight}}"),
            "option_style": sel.evaluate(
                "e=>{const o=e.options[0];const c=getComputedStyle(o);"
                "return {bg:c.backgroundColor,color:c.color,fontSize:c.fontSize,padding:c.padding}}")}
    if extra:
        case.update(extra)

    rect = None
    opened = None
    for attempt in range(5):
        page.keyboard.press("Escape")
        page.mouse.move(3, 3)
        time.sleep(0.9)
        base = ImageGrab.grab()
        page.mouse.click(box["x"] + box["width"] - 5, box["y"] + box["height"]/2)
        time.sleep(1.1)
        is_open = sel.evaluate("e=>e.matches(':open')")
        opened = ImageGrab.grab()
        r = diff_rect(base, opened, region)
        case.setdefault("attempts", []).append({"attempt": attempt, "open": is_open, "rect": r})
        if r:
            rect = r
            break
    case["open"] = sel.evaluate("e=>e.matches(':open')")
    case["popup_rect_physical"] = rect
    if rect:
        case["popup_css"] = {"w": round(rect["w"]/scale, 2), "h": round(rect["h"]/scale, 2)}
        case["popup_left_offset_css"] = round((rect["x0"] - sel_rect["x0"])/scale, 2)
        case["popup_top_offset_css"] = round((rect["y0"] - sel_rect["y1"])/scale, 2)
        case["bands"] = row_bands(opened, rect, scale)
        art = ascii_art(opened, rect)
        case["ascii_lines"] = len(art)
        (OUT / f"dbg4-{label}-ascii.txt").write_text("\n".join(art), encoding="utf-8")
        pad = 20
        opened.crop((max(0, rect["x0"]-pad), max(0, rect["y0"]-pad),
                     min(2560, rect["x1"]+pad+1), min(1600, rect["y1"]+pad+1))).save(
            OUT / f"dbg4-{label}-popup.png")
    page.keyboard.press("Escape")
    time.sleep(0.4)
    report["cases"].append(case)
    return case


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
        win = wins[0]
        user32.ShowWindow(win[0], 9)
        user32.SetForegroundWindow(win[0])
        time.sleep(0.8)

        # 1) 伙伴此刻 · 电脑（当前选中 未知）
        probe_select(page, win, page.locator(".device-control select").nth(0),
                     "device-pc", report,
                     extra={"row_metrics": page.locator(".device-control select").nth(0).evaluate(
                         """e=>{const row=e.closest('.device-row');const card=row.closest('.member-card');
                         const rc=row.getBoundingClientRect();const cc=card.getBoundingClientRect();
                         const cs=getComputedStyle(row);const lab=e.closest('.device-control').getBoundingClientRect();
                         return {rowW:rc.width,rowH:rc.height,cardW:cc.width,cardH:cc.height,
                                 rowFlexWrap:cs.flexWrap,rowGap:cs.gap,rowJustify:cs.justifyContent,
                                 labelW:lab.width,labelH:lab.height,
                                 cardOverflow:getComputedStyle(card).overflow}}""")})

        # 2) 把电脑改成"无操作"（最长选项），再看浮窗是否裁切
        page.locator(".device-control select").nth(0).select_option("idle")
        time.sleep(0.4)
        probe_select(page, win, page.locator(".device-control select").nth(0),
                     "device-pc-idle", report)

        # 3) 伙伴此刻 · 手机
        probe_select(page, win, page.locator(".device-control select").nth(1),
                     "device-phone", report)

        # 4) 参考：顶栏身份 select
        ident = page.locator("#identity-select")
        if ident.count():
            probe_select(page, win, ident, "identity", report)

        report["errors"] = errors
        browser.close()

    (OUT / "dbg4-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK", OUT / "dbg4-report.json")


if __name__ == "__main__":
    main()
