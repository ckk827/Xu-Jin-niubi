"""控制实验 v2：裸 <select> vs 本项目 select，判定灰条是 CSS 起因还是环境起因。

关键修正（相对 _dbg_ctrl.py）：
- 每次抓图前做遮挡自检（页面 --bg 像素必须是 #f6f7fb），失败则重新置顶并重试，结果作废
- 把真实 OS 光标移到屏幕右下角，排除「悬停高亮」这一变量
- base 与 open 两次抓图之间绝不移动窗口（v2 的反复置顶会污染 diff）
- 裸 select 不套任何 class，作为「纯浏览器默认」基线

产物：screenshots/dbg10-report.json、dbg10-<id>-band<N>.txt、dbg10-<id>-open.png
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
FAR_CURSOR = (2500, 1500)

FREEZE = "window.setInterval=function(){return 0};"

INJECT = """
() => {
  const host = document.createElement('div');
  host.id = 'ctrl-host';
  host.style.cssText = 'position:fixed;left:60px;top:150px;z-index:99999;'
    + 'display:flex;flex-direction:column;gap:40px;padding:24px;'
    + 'background:#f6f7fb;border:1px solid #e7e9f1;border-radius:12px;';
  const mk = (id) => {
    const w = document.createElement('div');
    w.innerHTML = '<select id="' + id + '">'
      + '<option value="active">活动</option>'
      + '<option value="idle">无操作</option>'
      + '<option value="unknown" selected>未知</option>'
      + '</select>';
    host.appendChild(w);
  };
  mk('ctrl-bare');
  document.body.appendChild(host);
  return [...host.querySelectorAll('select')].map(s => {
    const c = getComputedStyle(s);
    const r = s.getBoundingClientRect();
    return {id: s.id, x: r.left, y: r.top, w: r.width, h: r.height,
            fontSize: c.fontSize, color: c.color, bg: c.backgroundColor,
            appearance: c.appearance, colorScheme: c.colorScheme};
  });
}
"""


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


def raise_top(hwnd):
    user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                        SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
    user32.SetForegroundWindow(hwnd)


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


def analyse(img, rect, scale):
    px = img.load()
    rows = []
    for y in range(rect["y0"], rect["y1"]+1):
        row = Counter()
        for x in range(rect["x0"], rect["x1"]+1):
            row[px[x, y][:3]] += 1
        rows.append({"y": y, "bg": row.most_common(1)[0][0]})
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
        ink = []
        for y in range(b["y0"], b["y1"]+1):
            for x in range(rect["x0"], rect["x1"]+1):
                p = px[x, y][:3]
                if abs(lum(p)-lum(bg)) > 25:
                    ink.append((x, p))
        item = {"index": i, "y0": b["y0"], "y1": b["y1"],
                "h_css": round((b["y1"]-b["y0"]+1)/scale, 2),
                "bg": hexc(bg), "bg_lum": round(lum(bg), 1), "ink_pixels": len(ink)}
        if ink:
            cnt = Counter(p[1] for p in ink)
            main = cnt.most_common(1)[0][0]
            xs = [p[0] for p in ink]
            item.update({"ink_main": hexc(main),
                         "ink_main_lum": round(lum(main), 1),
                         "contrast": round(abs(lum(main)-lum(bg)), 1),
                         "ink_left_css": round((min(xs)-rect["x0"])/scale, 2),
                         "ink_w_css": round((max(xs)-min(xs)+1)/scale, 2)})
        out.append(item)
    return out


def band_ascii(img, rect, band):
    px = img.load()
    bg = tuple(int(band["bg"][i:i+2], 16) for i in (0, 2, 4))
    return ["".join("#" if abs(lum(px[x, y][:3])-lum(bg)) > 25 else "."
                    for x in range(rect["x0"], rect["x1"]+1))
            for y in range(band["y0"], band["y1"]+1)]


def main():
    report = {"cases": [], "env": {}}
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
            (OUT/"dbg10-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print("NO_WINDOW"); browser.close(); return
        win = wins[0]
        win_rect = win["rect"]
        raise_top(win["hwnd"])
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
        report["env"]["probe_physical"] = [int(px_x), int(px_y)]

        def occlusion_ok(img):
            s = img.getpixel((int(px_x), int(px_y)))[:3]
            return all(abs(s[i]-[246, 247, 251][i]) <= 6 for i in range(3)), list(s)

        ok, rgb = occlusion_ok(ImageGrab.grab())
        report["env"]["occlusion_probe"] = {"rgb": rgb, "ok": ok}

        ctrl = page.evaluate(INJECT)
        report["env"]["ctrl_layout"] = ctrl
        time.sleep(0.6)
        # 关键：项目 select 可能在视口外，必须先滚动进视口，否则点击落空（上一轮 open=False 的原因）
        page.locator(".device-control select").first.scroll_into_view_if_needed()
        time.sleep(0.8)
        device = page.evaluate(
            "()=>{const s=document.querySelector('.device-control select');"
            "const r=s.getBoundingClientRect();const c=getComputedStyle(s);"
            "return {id:'project',x:r.left,y:r.top,w:r.width,h:r.height,"
            "fontSize:c.fontSize,color:c.color,bg:c.backgroundColor,"
            "appearance:c.appearance,colorScheme:c.colorScheme}}")
        report["env"]["device_box"] = device
        targets = ctrl + [device]

        for item in targets:
            label = item["id"]
            sx, sy, scale = to_physical(page, item["x"]+item["w"]/2,
                                        item["y"]+item["h"]/2, win_rect)
            sel_rect = {"x0": round(sx-item["w"]*scale/2), "y0": round(sy-item["h"]*scale/2),
                        "x1": round(sx+item["w"]*scale/2), "y1": round(sy+item["h"]*scale/2)}
            region = (max(0, sel_rect["x0"]-70), max(0, sel_rect["y0"]-40),
                      min(2560, sel_rect["x1"]+70), min(1600, sel_rect["y1"]+320))
            case = {"id": label,
                    "css_box": {k: (round(v, 2) if isinstance(v, (int, float)) else v)
                                for k, v in item.items()},
                    "select_rect_physical": sel_rect, "attempts": []}

            best = None
            for attempt in range(8):
                page.keyboard.press("Escape")
                raise_top(win["hwnd"])
                user32.SetCursorPos(*FAR_CURSOR)
                time.sleep(0.8)
                closed = ImageGrab.grab()
                good, rgb = occlusion_ok(closed)
                if not good:
                    case["attempts"].append({"n": attempt, "skipped": "occluded", "rgb": rgb})
                    time.sleep(0.5)
                    continue
                page.mouse.click(item["x"]+item["w"]-5, item["y"]+item["h"]/2)
                user32.SetCursorPos(*FAR_CURSOR)
                time.sleep(1.0)
                is_open = page.locator("#"+label if label == "ctrl-bare"
                                      else ".device-control select").first.evaluate(
                    "e=>e.matches(':open')")
                opened = ImageGrab.grab()
                good2, rgb2 = occlusion_ok(opened)
                r = diff_rect(closed, opened, region)
                case["attempts"].append({"n": attempt, "open": is_open,
                                         "occluded_after": not good2, "rgb_after": rgb2,
                                         "rect": r})
                if good2 and r and r["w"] <= 260 and 45 <= r["h"] <= 230:
                    best = (r, opened, attempt)
                    break
            if best:
                r, opened, attempt = best
                case["chosen_attempt"] = attempt
                case["popup_rect_physical"] = r
                case["popup_css"] = {"w": round(r["w"]/scale, 2), "h": round(r["h"]/scale, 2)}
                bands = analyse(opened, r, scale)
                case["bands"] = bands
                for b in bands:
                    (OUT/f"dbg10-{label}-band{b['index']}.txt").write_text(
                        "\n".join(band_ascii(opened, r, b)), encoding="utf-8")
                pad = 12
                opened.crop((max(0, r["x0"]-pad), max(0, r["y0"]-pad),
                             min(2560, r["x1"]+pad+1), min(1600, r["y1"]+pad+1))).save(
                    OUT/f"dbg10-{label}-open.png")
            else:
                case["popup_rect_physical"] = None
            page.keyboard.press("Escape")
            time.sleep(0.3)
            report["cases"].append(case)

        report["env"]["errors"] = errors
        browser.close()

    (OUT/"dbg10-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK")


if __name__ == "__main__":
    main()
