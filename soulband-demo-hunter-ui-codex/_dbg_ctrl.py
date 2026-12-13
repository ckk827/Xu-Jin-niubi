"""控制实验：同屏放 3 个 <select>，判定灰色高亮条是「CSS 起因」还是「环境（未激活窗口）起因」。

对照组：
- ctrl-bare     裸 <select>，不套任何项目 class（只有浏览器默认样式）
- ctrl-project  套用 .device-control select 的完整计算样式（与页面一致）
- ctrl-optbg    套用项目样式 + option{background:#fff;color:#333} 强制浅色

若三者浮窗都出现 #767676 灰条 → 环境起因（弹出窗口未被激活，Windows 用非激活高亮色），
此时用户的「显示不正常」就不是 CSS 能修的，需要换方案。
若只有 project 出现 → CSS 起因。

产物：screenshots/dbg9-report.json、dbg9-<label>-band<N>.txt、dbg9-<label>-open.png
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

INJECT = """
() => {
  const host = document.createElement('div');
  host.id = 'ctrl-host';
  host.style.cssText = 'position:fixed;left:620px;top:120px;z-index:99999;'
    + 'display:flex;flex-direction:column;gap:26px;padding:18px;'
    + 'background:#f6f7fb;border:1px solid #e7e9f1;border-radius:12px;';
  const mk = (id, cls, extraCss) => {
    const w = document.createElement('div');
    w.innerHTML = '<select id="' + id + '" class="' + cls + '">'
      + '<option value="active">活动</option>'
      + '<option value="idle">无操作</option>'
      + '<option value="unknown" selected>未知</option>'
      + '</select>';
    const s = w.querySelector('select');
    if (extraCss) s.style.cssText = extraCss;
    host.appendChild(w);
    return s;
  };
  mk('ctrl-bare', '', '');
  mk('ctrl-project', 'device-control', '');
  mk('ctrl-optbg', 'device-control', '');
  document.body.appendChild(host);
  const st = document.createElement('style');
  st.id = 'ctrl-style';
  st.textContent = '.device-control{display:flex;gap:4px;align-items:center}'
    + '.device-control select{border:1px solid #e7e9f1;border-radius:8px;'
    + 'background:#ffffff;color:#555a6e;font-size:12px;width:58px;padding:2px 4px;'
    + 'cursor:pointer}'
    + '#ctrl-optbg{width:58px;padding:2px 4px;border:1px solid #e7e9f1;border-radius:8px;'
    + 'background:#ffffff;color:#555a6e;font-size:12px;cursor:pointer}'
    + '#ctrl-optbg option{background:#ffffff;color:#333333}';
  document.head.appendChild(st);
  return [...host.querySelectorAll('select')].map(s => {
    const c = getComputedStyle(s);
    const r = s.getBoundingClientRect();
    return {id: s.id, x: r.left, y: r.top, w: r.width, h: r.height,
            fontSize: c.fontSize, color: c.color, bg: c.backgroundColor};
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
        rows.append({"y": y, "bg": row.most_common(1)[0][0], "row": row})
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
                if abs(lum(p)-lum(bg)) > 40:
                    ink.append((x, y, p))
        item = {"index": i, "y0": b["y0"], "y1": b["y1"],
                "h_css": round((b["y1"]-b["y0"]+1)/scale, 2),
                "bg": hexc(bg), "bg_lum": round(lum(bg), 1), "ink_pixels": len(ink)}
        if ink:
            cnt = Counter(p[2] for p in ink)
            main = cnt.most_common(1)[0][0]
            xs = [p[0] for p in ink]
            item.update({"ink_main": hexc(main),
                         "ink_main_lum": round(lum(main), 1),
                         "contrast": round(abs(lum(main)-lum(bg)), 1),
                         "ink_left_css": round((min(xs)-rect["x0"])/scale, 2),
                         "ink_right_css": round((rect["x1"]-max(xs))/scale, 2),
                         "ink_w_css": round((max(xs)-min(xs)+1)/scale, 2)})
        out.append(item)
    return out


def band_ascii(img, rect, band):
    px = img.load()
    bg = tuple(int(band["bg"][i:i+2], 16) for i in (0, 2, 4))
    return ["".join("#" if abs(lum(px[x, y][:3])-lum(bg)) > 40 else " "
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
            (OUT/"dbg9-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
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

        layout = page.evaluate(INJECT)
        report["env"]["ctrl_layout"] = layout
        time.sleep(0.6)

        for item in layout:
            sel = page.locator("#" + item["id"])
            sx, sy, scale = to_physical(page, item["x"]+item["w"]/2,
                                        item["y"]+item["h"]/2, win_rect)
            sel_rect = {"x0": round(sx-item["w"]*scale/2), "y0": round(sy-item["h"]*scale/2),
                        "x1": round(sx+item["w"]*scale/2), "y1": round(sy+item["h"]*scale/2)}
            region = (max(0, sel_rect["x0"]-60), max(0, sel_rect["y0"]-30),
                      min(2560, sel_rect["x1"]+60), min(1600, sel_rect["y1"]+300))
            case = {"id": item["id"], "css_box": {k: round(v, 2) for k, v in item.items()
                                                  if k in ("x", "y", "w", "h")},
                    "select_rect_physical": sel_rect,
                    "option_style": sel.evaluate(
                        "e=>{const c=getComputedStyle(e.options[0]);"
                        "return {bg:c.backgroundColor,color:c.color,fontSize:c.fontSize}}"),
                    "attempts": []}
            best = None
            for attempt in range(5):
                page.keyboard.press("Escape")
                page.mouse.move(3, 3)
                time.sleep(0.8)
                closed = ImageGrab.grab()
                page.mouse.click(item["x"]+item["w"]-5, item["y"]+item["h"]/2)
                time.sleep(1.0)
                is_open = sel.evaluate("e=>e.matches(':open')")
                opened = ImageGrab.grab()
                r = diff_rect(closed, opened, region)
                case["attempts"].append({"n": attempt, "open": is_open, "rect": r})
                if r and r["w"] <= 240 and 50 <= r["h"] <= 220:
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
                    (OUT/f"dbg9-{item['id']}-band{b['index']}.txt").write_text(
                        "\n".join(band_ascii(opened, r, b)), encoding="utf-8")
                pad = 12
                opened.crop((max(0, r["x0"]-pad), max(0, r["y0"]-pad),
                             min(2560, r["x1"]+pad+1), min(1600, r["y1"]+pad+1))).save(
                    OUT/f"dbg9-{item['id']}-open.png")
            else:
                case["popup_rect_physical"] = None
            page.keyboard.press("Escape")
            time.sleep(0.3)
            report["cases"].append(case)

        report["env"]["errors"] = errors
        browser.close()

    (OUT/"dbg9-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK")


if __name__ == "__main__":
    main()
