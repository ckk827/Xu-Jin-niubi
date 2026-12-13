import json
from PIL import Image, ImageChops

def bbox_of_diff(a, b):
    diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
    return diff.getbbox()

def color_hist(img, box):
    crop = img.convert("RGB").crop(box)
    colors = crop.getcolors(maxcolors=1000000) or []
    colors.sort(reverse=True)
    return [(c, "#%02x%02x%02x" % rgb) for c, rgb in colors[:8]]

out = {}
try:
    closed = Image.open("screenshots/dbg-popup-after-poll.png")
    opened = Image.open("screenshots/dbg-popup-open.png")
    out["size"] = closed.size
    box = bbox_of_diff(closed, opened)
    out["diff_bbox"] = box
    if box:
        pad = 6
        region = (max(0, box[0]-pad), max(0, box[1]-pad), min(opened.width, box[2]+pad), min(opened.height, box[3]+pad))
        out["region"] = region
        out["region_size"] = (region[2]-region[0], region[3]-region[1])
        out["open_colors"] = color_hist(opened, region)
        out["closed_colors"] = color_hist(closed, region)
        # look for rows that contain dark-ish text pixels inside the popup
        crop = opened.convert("RGB").crop(region)
        w, h = crop.size
        px = crop.load()
        dark_rows = []
        for y in range(h):
            n = 0
            for x in range(w):
                r, g, b = px[x, y]
                if r < 200 and g < 200 and b < 200:
                    n += 1
            if n:
                dark_rows.append((y, n))
        out["dark_row_count"] = len(dark_rows)
        out["dark_rows_sample"] = dark_rows[:60]
        out["dark_pixels_total"] = sum(n for _, n in dark_rows)
        # horizontal extent of dark pixels
        cols = []
        for x in range(w):
            n = 0
            for y in range(h):
                r, g, b = px[x, y]
                if r < 200 and g < 200 and b < 200:
                    n += 1
            if n:
                cols.append(x)
        out["dark_col_range"] = (min(cols), max(cols)) if cols else None
except Exception as e:
    out["error"] = repr(e)

print(json.dumps(out, ensure_ascii=False, indent=1))
