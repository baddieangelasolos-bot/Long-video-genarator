#!/usr/bin/env python3
"""Watermark (26 Dec 2026, placement and key corrected 27 Dec 2026). The owner's watermark is a green-screen image (white
lettering, soft black shadow) in the Drive folder 'Watermark' next to 'resources'. In CapCut he keys out the green and lays it
SMALL at the BOTTOM CENTRE with blend mode Overlay at 70 percent, over the whole video except the end screen.
This module: (1) downloads the newest image of that folder, (2) keys the green out, shrinks and places the lettering where it sits
in his CapCut project (PLACE_*) and writes `watermark_blend.png` (RGB, canvas size; 128 grey = nothing: a transparent pixel is
exactly neutral for an Overlay blend, a half-transparent one gives the result of compositing the overlay at that opacity) and
`watermark_blend.json`, (3) gives render_video the FFmpeg filter that blends only that small region on every clip (pixels elsewhere
stay bit-identical). The end screen is added after the render, so it never gets the watermark.
The top-right text in his screen recording is a CapCut text layer, not this image: he asked for the centre one only."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

OPACITY = 0.70                 # CapCut: blend Overlay, slider 70 percent
SCREEN_NEAR = 24.0             # chroma distance (Cb/Cr, 0-255) within which a pixel is plain green screen (used to cut borders away)
# Placement, measured from the owner's CapCut screen recording of 27 Dec 2026 by matching the letter shapes (score 0.83).
# On a 1920x1080 frame the visible lettering with its shadow is 169 px wide and centred at x=960, y=888.
PLACE_W = 169 / 1920           # width of the visible part, as a share of the frame width
PLACE_CX = 960 / 1920          # its centre
PLACE_CY = 888 / 1080
PLACE_MAX_H = 80 / 1080         # a tall logo is capped at this height instead of filling the middle of the picture
MAX_COVERAGE = 0.35            # more visible than this = the key failed (the green was not removed)
MIN_COVERAGE = 0.00005         # nothing visible = nothing to overlay
MAX_REGIONS = 4
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
VID_EXT = (".mp4", ".mov", ".webm", ".mkv")


def ycc(a: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return 128 - 0.168736 * r - 0.331264 * g + 0.5 * b, 128 + 0.5 * r - 0.418688 * g - 0.081312 * b


def screen_channel(key: np.ndarray) -> int | None:
    """1 = a green screen, 2 = a blue screen, None = neither."""
    for c in (1, 2):
        if all(key[c] > key[o] + 40 for o in (0, 1, 2) if o != c):
            return c
    return None


def find_key(a: np.ndarray) -> np.ndarray:
    """The screen colour = the most common colour of the image; it has to be green or blue."""
    q = (a // 8).astype(np.int32)
    code = q[..., 0] * 1024 + q[..., 1] * 32 + q[..., 2]
    vals, counts = np.unique(code.ravel(), return_counts=True)
    top = vals[counts.argmax()]
    m = code == top
    key = a[m].mean(axis=0, dtype=np.float64)
    if screen_channel(key) is None:
        raise ValueError(f"the watermark image has no green or blue screen and no transparency (most common colour {int(key[0])},{int(key[1])},{int(key[2])})")
    return key


def crop_to_green(a: np.ndarray, key: np.ndarray) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """Cut away borders that are not the green screen (a screenshot may have black bars or an interface around it)."""
    cb, cr = ycc(a)
    kcb, kcr = ycc(key.reshape(1, 1, 3))
    near = np.hypot(cb - kcb[0, 0], cr - kcr[0, 0]) < SCREEN_NEAR
    rows = np.where(near.mean(axis=1) > 0.5)[0]
    cols = np.where(near.mean(axis=0) > 0.5)[0]
    if len(rows) == 0 or len(cols) == 0:
        return a, (0, 0, a.shape[1], a.shape[0])
    y0, y1, x0, x1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    if (y1 - y0) * (x1 - x0) < 0.3 * a.shape[0] * a.shape[1]:
        return a, (0, 0, a.shape[1], a.shape[0])
    return a[y0:y1, x0:x1], (int(x0), int(y0), int(x1), int(y1))


def key_out(a: np.ndarray, key: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(foreground colours 0-255, alpha 0-1). Alpha comes from how much greener (bluer) than the other two colours a pixel is, so a
    half-transparent black shadow on the screen becomes half-transparent BLACK (a distance-to-green key kept it as solid dark
    green: the green outline of 26 Dec). Then the screen colour is taken out of partly covered pixels."""
    c = screen_channel(key)
    o = [i for i in (0, 1, 2) if i != c]
    excess = a[..., c] - np.maximum(a[..., o[0]], a[..., o[1]])
    full = key[c] - max(key[o[0]], key[o[1]])
    al = np.clip(1.0 - excess / full, 0.0, 1.0)
    al = np.clip((al - 0.06) / 0.90, 0.0, 1.0)                              # clean up edge: screen noise to 0, solid to 1
    fg = np.clip((a - (1 - al)[..., None] * key) / np.maximum(al, 0.05)[..., None], 0, 255)
    fg[..., c] = np.minimum(fg[..., c], np.maximum(fg[..., o[0]], fg[..., o[1]]))  # no screen-colour spill
    return fg, al


def place(fg: np.ndarray, al: np.ndarray, cw: int, ch: int) -> tuple[np.ndarray, np.ndarray]:
    """Shrink the lettering to PLACE_W and put its centre at PLACE_CX, PLACE_CY on a cw x ch frame. Sized by what is VISIBLE, so
    a new screenshot with more or less green around the lettering still lands at the same size and spot."""
    solid = al > 0.5
    rows, cols = np.where(solid.sum(axis=1) >= 3)[0], np.where(solid.sum(axis=0) >= 3)[0]
    if len(rows) == 0 or len(cols) == 0:
        raise ValueError("nothing is left of the watermark image after keying out the green")
    bx0, bx1, by0, by1 = cols[0], cols[-1] + 1, rows[0], rows[-1] + 1
    sc = min(PLACE_W * cw / (bx1 - bx0), PLACE_MAX_H * ch / (by1 - by0))
    size = (max(1, round(al.shape[1] * sc)), max(1, round(al.shape[0] * sc)))
    def rs(x: np.ndarray) -> np.ndarray:
        return np.asarray(Image.fromarray(x.astype(np.float32), "F").resize(size, Image.LANCZOS))
    pm = np.stack([np.clip(rs(fg[..., i] * al), 0, 255) for i in range(3)], axis=-1)
    am = np.clip(rs(al), 0, 1)
    ox = round(PLACE_CX * cw - (bx0 + bx1) / 2 * sc)
    oy = round(PLACE_CY * ch - (by0 + by1) / 2 * sc)
    PM, AL = np.zeros((ch, cw, 3), np.float32), np.zeros((ch, cw), np.float32)
    x0, y0 = max(0, ox), max(0, oy)
    x1, y1 = min(cw, ox + size[0]), min(ch, oy + size[1])
    PM[y0:y1, x0:x1] = pm[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    AL[y0:y1, x0:x1] = am[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    AL[AL < 0.004] = 0
    FG = np.where(AL[..., None] > 0, PM / np.maximum(AL, 1e-3)[..., None], 0)
    return np.clip(FG, 0, 255), AL


def regions_of(al: np.ndarray) -> list[dict]:
    """Small boxes (even coordinates) around the visible parts; everything outside them is left alone by the filter."""
    import cv2
    m = (al > 0.02).astype(np.uint8)
    m = cv2.dilate(m, np.ones((9, 9), np.uint8), iterations=2)
    n, _lab, st, _c = cv2.connectedComponentsWithStats(m, connectivity=8)
    boxes = [[int(x), int(y), int(x + w), int(y + h)] for x, y, w, h, _a in st[1:]]
    while len(boxes) > MAX_REGIONS:                                        # merge the two closest boxes
        best = None
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                dx = max(a[0] - b[2], b[0] - a[2], 0)
                dy = max(a[1] - b[3], b[1] - a[3], 0)
                if best is None or dx + dy < best[0]:
                    best = (dx + dy, i, j)
        _d, i, j = best
        a, b = boxes[i], boxes.pop(j)
        boxes[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
    H, W = al.shape
    out = []
    for x0, y0, x1, y1 in sorted(boxes):
        x0, y0 = max(0, x0 - 4) // 2 * 2, max(0, y0 - 4) // 2 * 2
        x1, y1 = min(W, x1 + 4 + 1) // 2 * 2, min(H, y1 + 4 + 1) // 2 * 2
        out.append({"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0})
    return out


def load(src: str) -> tuple[np.ndarray, np.ndarray, str, tuple]:
    """(colours, alpha, what was done, crop). An image with its own transparency is used as it is; otherwise the screen is keyed."""
    im = Image.open(src)
    if "A" in im.mode or "transparency" in im.info:
        rgba = np.asarray(im.convert("RGBA"), dtype=np.float32)
        al = rgba[..., 3] / 255.0
        if float((al < 0.98).mean()) > 0.01:
            return rgba[..., :3], al, "own transparency", (0, 0, al.shape[1], al.shape[0])
    a = np.asarray(im.convert("RGB"), dtype=np.float32)
    key = find_key(a)
    a2, box = crop_to_green(a, key)
    fg, al = key_out(a2, key)
    return fg, al, "#%02x%02x%02x" % tuple(int(min(255, max(0, round(v)))) for v in key), box


def prepare(src: str, out_png: str, canvas: tuple[int, int] = (1920, 1080)) -> dict:
    """Key the watermark image and write watermark_blend.png / .json next to out_png. Raises ValueError with a plain reason."""
    fg, al, how, box = load(src)
    keyed = float((al > 0.05).mean())                                       # share of the SOURCE image that survives the key
    if keyed > MAX_COVERAGE and how != "own transparency":
        raise ValueError(f"{keyed:.0%} of the watermark image is left after keying: the screen colour was not removed")
    with Image.open(src) as im:
        size = list(im.size)
    FG, AL = place(fg, al, canvas[0], canvas[1])
    cov = float((AL > 0.05).mean())
    if cov < MIN_COVERAGE:
        raise ValueError("nothing visible is left of the watermark image")
    blend = 128.0 + AL[..., None] * (FG - 128.0)
    blend = np.where(AL[..., None] < 1e-3, 128.0, blend)
    Image.fromarray(np.clip(np.rint(blend), 0, 255).astype(np.uint8), "RGB").save(out_png, optimize=True)
    ys, xs = np.where(AL > 0.5)
    box_px = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1] if len(xs) else None
    info = {"box": box_px, "key": how, "source_crop": list(box), "source_size": size,
            "coverage": round(cov, 5), "opacity": OPACITY, "regions": regions_of(AL), "canvas": list(canvas)}
    json.dump(info, open(os.path.splitext(out_png)[0] + ".json", "w"), indent=1)
    return info


def blend_filter(info: dict, base: str = "base", wm: str = "wm", out: str = "vwm") -> str:
    """FFmpeg filter_complex part: [base] (yuv420p video) and [wm] (the PNG stream) -> [out].
    Overlay blend is computed in RGB (A = video pixel, B = watermark pixel, 128 = neutral; Overlay decides on the video pixel, like
    CapCut / Photoshop), but the RGB picture is never put back: only the DIFFERENCE the watermark makes is added to the untouched
    video (result = video + (blended - same pixels converted the same way without the watermark)). Converting a whole patch to
    RGB and back shifted its brightness by up to 7 levels, which showed as a pale box around the lettering (27 Dec 2026)."""
    regs = info["regions"]
    n = len(regs)
    o = info.get("opacity", OPACITY)
    expr = f"if(eq(B,128),A,A+{o}*(if(lt(A,128),2*A*B/255,255-2*(255-A)*(255-B)/255)-A))"
    parts = [f"[{base}]split={n + 1}[b_all]" + "".join(f"[b{i}]" for i in range(n)),
             f"[{wm}]split={n}" + "".join(f"[w{i}]" for i in range(n))]
    cur = "b_all"
    for i, r in enumerate(regs):
        c = f"{r['w']}:{r['h']}:{r['x']}:{r['y']}"
        parts.append(f"[b{i}]crop={c},format=yuv420p,split[orig{i}][conv{i}]")
        parts.append(f"[conv{i}]format=gbrp,split[rgb{i}][rgbk{i}]")
        parts.append(f"[w{i}]crop={c},format=gbrp[wc{i}]")
        parts.append(f"[rgb{i}][wc{i}]blend=all_expr='{expr}':shortest=1,format=yuv420p[marked{i}]")
        parts.append(f"[rgbk{i}]format=yuv420p[same{i}]")
        parts.append(f"[marked{i}][same{i}]blend=all_mode=grainextract[delta{i}]")      # marked - same + 128
        parts.append(f"[orig{i}][delta{i}]blend=all_mode=grainmerge[o{i}]")            # video + delta - 128
        nxt = out if i == n - 1 else f"t{i}"
        parts.append(f"[{cur}][o{i}]overlay={r['x']}:{r['y']}:format=yuv420[{nxt}]")
        cur = nxt
    return ";".join(parts)


def pick_image(files: list) -> dict | None:
    """The newest picture or video in the folder (a video is used as a still picture)."""
    ok = [f for f in files or [] if int(f.get("size") or 0) > 0
          and (str(f.get("mime", "")).startswith(("image/", "video/")) or str(f.get("name", "")).lower().endswith(IMG_EXT + VID_EXT))]
    return max(ok, key=lambda f: f.get("modified", 0)) if ok else None


def still_from_video(path: str, out_png: str) -> str:
    """The middle frame of a watermark video (keeps its transparency if it has any)."""
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], text=True).strip())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{dur / 2:.2f}", "-i", path, "-frames:v", "1", out_png], check=True)
    return out_png


def apply(workdir: str, listing: list | None = None) -> str:
    """Download and key the watermark. Returns a one-line report; 'skipped: ...' when there is none."""
    if listing is None:
        import drive_export as DE
        r = DE.call("list_sources")
        if "watermark" not in r:
            return "skipped: Apps Script has no watermark support yet (run the workflow 'Deploy to Google Apps Script')"
        listing = r["watermark"]
    f = pick_image(listing)
    if not f:
        return "skipped: no picture or video in the Drive folder 'Watermark' next to 'resources'"
    import end_screen as ES
    os.makedirs(workdir, exist_ok=True)
    ext = os.path.splitext(f["name"])[1].lower() or ".jpg"
    dest = os.path.join(workdir, "watermark_src" + ext)
    ES.download(f, dest)
    if str(f.get("mime", "")).startswith("video/") or ext in VID_EXT:
        dest = still_from_video(dest, os.path.join(workdir, "watermark_still.png"))
    info = prepare(dest, os.path.join(workdir, "watermark_blend.png"))
    where = ", ".join(f"{r['w']}x{r['h']} at {r['x']},{r['y']}" for r in info["regions"])
    b = info["box"]
    at = f"{b[2] - b[0]}x{b[3] - b[1]} px centred at {(b[0] + b[2]) // 2},{(b[1] + b[3]) // 2}" if b else where
    return (f"used '{f['name']}': key {info['key']}, watermark {at} (bottom centre), Overlay blend {int(info['opacity'] * 100)} percent")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Key a green-screen watermark image into build/watermark/watermark_blend.png")
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    print(json.dumps(prepare(a.image, a.out), indent=1))
