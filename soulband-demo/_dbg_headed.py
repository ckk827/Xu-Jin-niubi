"""有界面 Edge + 真实屏幕截图：定位 <select> 原生下拉浮窗的实际几何与配色。

只做只读观测，不改任何项目文件。
"""
import sys, time, json
from pathlib import Path
from PIL import ImageGrab
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8765/"
OUT = Path(__file__).resolve().parent / "screenshots"
OUT.mkdir(exist_ok=True)


def grab(name):
    img = ImageGrab.grab()
    img.save(OUT / name)
    return img


def analyze(base, openimg, sel_box):
    """base/openimg 为全屏 PIL 图，返回浮窗矩形与配色推断。"""
    w, h = base.size
    diff_cols = {}
    diff_rows = {}
    changed = []
    step = 1
    px_b = base.load()
    px_o = openimg.load()
    for y in range(0, h, step):
        for x in range(0, w, step):
            b = px_b[x, y]
            o = px_o[x, y]
            if abs(b[0]-o[0]) + abs(b[1]-o[1]) + abs(b[2]-o[2]) > 24:
                changed.append((x, y))
                diff_cols[x] = diff_cols.get(x, 0) + 1
                diff_rows[y] = diff_rows.get(y, 0) + 1
    if not changed:
        return {"popup": None, "note": "no pixel difference between closed and open"}
    xs = [c[0] for c in changed]
    ys = [c[1] for c in changed]
    rect = {"x0": min(xs), "y0": min(ys), "x1": max(xs), "y1": max(ys)}
    rect["w"] = rect["x1"] - rect["x0"] + 1
    rect["h"] = rect["y1"] - rect["y0"] + 1
    # 浮窗内部主色：取变化区域内出现最多的颜色
    from collections import Counter
    cnt = Counter()
    for (x, y) in changed:
        cnt[openimg.getpixel((x, y))] += 1
    top = cnt.most_common(6)
    # 行结构：把变化区域按行统计变化像素数，找出条目分界
    row_profile = []
    for y in range(rect["y0"], rect["y1"] + 1):
        row_profile.append(diff_rows.get(y, 0))
    # 找连续 "有内容" 的行段
    segs = []
    cur = None
    for i, v in enumerate(row_profile):
        if v > 0 and cur is None:
            cur = i
        elif v == 0 and cur is not None:
            segs.append((cur + rect["y0"], i - 1 + rect["y0"]))
            cur = None
    if cur is not None:
        segs.append((cur + rect["y0"], len(row_profile) - 1 + rect["y0"]))
    # 浮窗区域内的背景色采样（取变化区域四角内缩 2px）
    samples = {}
    for label, (dx, dy) in {"tl": (2, 2), "tr": (rect["w"] - 3, 2),
                            "bl": (2, rect["h"] - 3), "br": (rect["w"] - 3, rect["h"] - 3)}.items():
        samples[label] = openimg.getpixel((rect["x0"] + dx, rect["y0"] + dy))
    return {
        "popup": rect,
        "select_css_box": sel_box,
        "top_colors_in_changed_area": [[list(c), n] for c, n in top],
        "corner_samples": {k: list(v) for k, v in samples.items()},
        "row_segments": segs,
        "row_segment_count": len(segs),
    }


def main():
    report = {"steps": []}
    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="msedge", headless=False,
            args=["--window-position=40,40", "--window-size=1480,940"],
        )
        ctx = browser.new_context(viewport=None)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE, wait_until="networkidle")
        page.bring_to_front()
        time.sleep(1.5)

        selects = page.locator(".device-control select")
        n = selects.count()
        report["select_count"] = n
        labels = [selects.nth(i).get_attribute("aria-label") for i in range(n)]
        report["aria_labels"] = labels

        # 先把鼠标移开，避免 hover 影响基线
        page.mouse.move(5, 5)
        time.sleep(0.4)
        base = grab("dbg-real-closed.png")
        report["screen"] = list(base.size)

        # 选第一个"电脑"控件（aria-label 含 Windows 或 电脑）
        target = 0
        for i, l in enumerate(labels):
            if l and ("电脑" in l or "Windows" in l or "PC" in l):
                target = i
                break
        sel = selects.nth(target)
        report["target_index"] = target
        report["target_label"] = labels[target]
        box = sel.bounding_box()
        report["select_box"] = box
        report["select_metrics"] = sel.evaluate(
            "e=>{const c=getComputedStyle(e);return {w:e.getBoundingClientRect().width,"
            "h:e.getBoundingClientRect().height,fontSize:c.fontSize,padding:c.padding,"
            "border:c.border,borderRadius:c.borderRadius,bg:c.backgroundColor,color:c.color,"
            "appearance:c.appearance,colorScheme:c.colorScheme,lineHeight:c.lineHeight}}"
        )

        # 点击箭头区域（右侧 1/5）
        click_x = box["x"] + box["width"] - 5
        click_y = box["y"] + box["height"] / 2
        page.mouse.click(click_x, click_y)
        time.sleep(1.2)
        report["open_state"] = sel.evaluate("e=>e.matches(':open')")
        report["active_is_select"] = page.evaluate(
            "()=>document.activeElement && document.activeElement.tagName"
        )
        opened = grab("dbg-real-open.png")
        page.screenshot(path=str(OUT / "dbg-real-open-page.png"))

        info = analyze(base, opened, box)
        report["analysis"] = info
        report["errors"] = errors
        browser.close()

    print("REPORT_JSON_START")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("REPORT_JSON_END")


if __name__ == "__main__":
    main()
