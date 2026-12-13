"""有界面 Edge + 真实屏幕截图：定位 <select> 原生下拉浮窗的实际几何与配色（第二版）。

改进：
- 用 window.screenX/screenY/outer*/inner*/devicePixelRatio 把 CSS 坐标换算成物理屏幕坐标
- 用 ctypes 把 Edge 窗口置前
- 点击后校验 :open，未打开则退回 Alt+Down
- 只在 select 附近区域做 diff，避免整屏噪声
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


def find_edge_windows():
    out = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls, 256)
            if cls.value == "Chrome_WidgetWin_1":
                rect = (ctypes.c_long * 4)()
                user32.GetWindowRect(hwnd, rect)
                out.append({"hwnd": hwnd, "title": buf.value,
                            "rect": [rect[0], rect[1], rect[2], rect[3]]})
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return out


def foreground(hwnd):
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(hwnd)


def screen_pos(page, client_x, client_y, hwnd=None):
    """返回 (物理px x, 物理px y, 调试信息)。物理缩放从窗口实际矩形反推，不信任 devicePixelRatio。"""
    info = page.evaluate(
        """()=>({sx:window.screenX, sy:window.screenY, ow:window.outerWidth,
                 oh:window.outerHeight, iw:window.innerWidth, ih:window.innerHeight,
                 dpr:window.devicePixelRatio})"""
    )
    scale = info["dpr"]
    if hwnd is not None:
        rect = (ctypes.c_long * 4)()
        user32.GetWindowRect(hwnd, rect)
        pw = rect[2] - rect[0]
        ph = rect[3] - rect[1]
        if info["ow"]:
            scale = pw / info["ow"]
        info["win_rect_physical"] = [rect[0], rect[1], rect[2], rect[3]]
        info["derived_scale"] = scale
        # 用窗口左/上边界加标题栏估算 chrome 边距（物理 px / scale）
        info["chrome_left_css"] = (rect[0] / scale) - info["sx"]
        info["chrome_top_css"] = (rect[1] / scale) - info["sy"]
    ox = (info["ow"] - info["iw"]) / 2
    oy = (info["oh"] - info["ih"]) - ox
    info["offset_css"] = [ox, oy]
    css_x = info["sx"] + ox + client_x
    css_y = info["sy"] + oy + client_y
    return css_x * scale, css_y * scale, info


def main():
    report = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="msedge", headless=False,
            args=["--window-position=0,0", "--window-size=1440,940",
                  "--disable-features=Translate,MediaRouter"],
        )
        ctx = browser.new_context(viewport=None)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE, wait_until="networkidle")
        time.sleep(1.5)

        wins = find_edge_windows()
        report["edge_windows"] = wins
        target_hwnd = None
        for w_ in wins:
            if "宿伴" in (w_["title"] or ""):
                target_hwnd = w_["hwnd"]
        if target_hwnd is None and wins:
            target_hwnd = wins[-1]["hwnd"]
        report["target_hwnd"] = target_hwnd
        if target_hwnd:
            foreground(target_hwnd)
        time.sleep(0.8)

        selects = page.locator(".device-control select")
        n = selects.count()
        report["select_count"] = n
        labels = [selects.nth(i).get_attribute("aria-label") for i in range(n)]
        report["aria_labels"] = labels

        target = 0
        for i, l in enumerate(labels):
            if l and "Windows" in l:
                target = i
                break
        sel = selects.nth(target)
        sel.scroll_into_view_if_needed()
        time.sleep(0.4)
        page.mouse.move(3, 3)
        time.sleep(0.3)

        box = sel.bounding_box()
        report["select_box_css"] = box
        report["select_metrics"] = sel.evaluate(
            "e=>{const c=getComputedStyle(e);const r=e.getBoundingClientRect();"
            "return {w:r.width,h:r.height,fontSize:c.fontSize,padding:c.padding,"
            "border:c.border,borderRadius:c.borderRadius,bg:c.backgroundColor,"
            "color:c.color,appearance:c.appearance,colorScheme:c.colorScheme,"
            "lineHeight:c.lineHeight,zoom:c.zoom}}"
        )
        report["option_metrics"] = sel.evaluate(
            "e=>{const o=e.options[0];const c=getComputedStyle(o);"
            "return {bg:c.backgroundColor,color:c.color,fontSize:c.fontSize,padding:c.padding}}"
        )
        report["row_metrics"] = sel.evaluate(
            """e=>{const row=e.closest('.device-row');const card=row.closest('.member-card');
            const rc=row.getBoundingClientRect();const cc=card.getBoundingClientRect();
            const cs=getComputedStyle(row);const lab=e.closest('.device-control').getBoundingClientRect();
            return {rowW:rc.width,rowH:rc.height,rowTop:rc.top,cardW:cc.width,
                    rowFlexWrap:cs.flexWrap,rowGap:cs.gap,labelW:lab.width,labelH:lab.height,
                    labelTop:lab.top}}"""
        )

        sx, sy, winfo = screen_pos(page, box["x"] + box["width"] / 2,
                                   box["y"] + box["height"] / 2, target_hwnd)
        report["window_info"] = winfo
        scale = winfo.get("derived_scale") or winfo["dpr"]
        report["physical_scale"] = scale
        report["select_center_physical"] = [round(sx), round(sy)]

        # 基线截图（浮窗未打开）
        base = ImageGrab.grab()
        base.save(OUT / "dbg2-closed.png")
        report["screen_physical"] = list(base.size)

        # 记录 select 附近的屏幕裁剪区域（物理 px，向上/向下都留足）
        pad = 420
        cx0 = max(0, int(sx - pad)); cy0 = max(0, int(sy - pad))
        cx1 = min(base.size[0], int(sx + pad)); cy1 = min(base.size[1], int(sy + pad))
        report["crop"] = [cx0, cy0, cx1, cy1]
        base.crop((cx0, cy0, cx1, cy1)).save(OUT / "dbg2-closed-crop.png")

        # 打开浮窗：先点箭头
        page.mouse.click(box["x"] + box["width"] - 5, box["y"] + box["height"] / 2)
        time.sleep(1.0)
        opened = sel.evaluate("e=>e.matches(':open')")
        report["open_by_click"] = opened
        report["active_after_click"] = page.evaluate(
            "()=>document.activeElement&&document.activeElement.tagName")
        if not opened:
            sel.focus()
            time.sleep(0.2)
            page.keyboard.press("Alt+ArrowDown")
            time.sleep(1.0)
            report["open_by_alt_down"] = sel.evaluate("e=>e.matches(':open')")
            report["active_after_alt"] = page.evaluate(
                "()=>document.activeElement&&document.activeElement.tagName")

        openimg = ImageGrab.grab()
        openimg.save(OUT / "dbg2-open.png")
        openimg.crop((cx0, cy0, cx1, cy1)).save(OUT / "dbg2-open-crop.png")
        page.screenshot(path=str(OUT / "dbg2-open-page.png"))

        # diff：只在裁剪区内
        pb = base.load(); po = openimg.load()
        changed = []
        for y in range(cy0, cy1):
            for x in range(cx0, cx1):
                b = pb[x, y]; o = po[x, y]
                if abs(b[0]-o[0]) + abs(b[1]-o[1]) + abs(b[2]-o[2]) > 24:
                    changed.append((x, y))
        report["changed_pixels"] = len(changed)
        if changed:
            xs = [c[0] for c in changed]; ys = [c[1] for c in changed]
            rect = {"x0": min(xs), "y0": min(ys), "x1": max(xs), "y1": max(ys)}
            rect["w"] = rect["x1"] - rect["x0"] + 1
            rect["h"] = rect["y1"] - rect["y0"] + 1
            report["popup_physical_rect"] = rect
            report["popup_css_size"] = [round(rect["w"] / scale, 2),
                                        round(rect["h"] / scale, 2)]
            cnt = Counter(openimg.getpixel(c) for c in changed)
            report["popup_top_colors"] = [[list(c), k] for c, k in cnt.most_common(8)]
            # 行分段
            rows = {}
            for (x, y) in changed:
                rows[y] = rows.get(y, 0) + 1
            segs = []; cur = None
            for y in range(rect["y0"], rect["y1"] + 1):
                v = rows.get(y, 0)
                if v > 0 and cur is None:
                    cur = y
                elif v == 0 and cur is not None:
                    segs.append([cur, y - 1]); cur = None
            if cur is not None:
                segs.append([cur, rect["y1"]])
            report["popup_row_segments"] = segs
            report["popup_row_segment_count"] = len(segs)
            # 浮窗内部：逐行取"最常见颜色"，找条目底色与高亮色
            per_row = []
            for y in range(rect["y0"], rect["y1"] + 1, max(1, round(scale))):
                c2 = Counter()
                for x in range(rect["x0"], rect["x1"] + 1):
                    c2[openimg.getpixel((x, y))] += 1
                top = c2.most_common(2)
                per_row.append({"y": y, "top": [[list(c), k] for c, k in top]})
            report["popup_per_row"] = per_row
        else:
            report["popup_physical_rect"] = None
            report["note"] = "裁剪区内无像素变化：原生浮窗未出现在屏幕截图里"

        report["errors"] = errors
        browser.close()

    (OUT / "dbg2-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("REPORT_WRITTEN", OUT / "dbg2-report.json")


if __name__ == "__main__":
    main()
