#!/usr/bin/env python3
"""Watermark (26 Dec 2026). The owner's watermark is a green-screen image in the Drive folder 'Watermark' (next to 'resources').
He builds it in CapCut like this: chroma key on the green (intensity 50 percent, shadow 50, feather 0, clean up edge 100), blend
mode Overlay at 70 percent, over the whole video, except the end screen.
This module: (1) downloads the newest image of that folder, (2) keys the green out and writes `watermark_blend.png` (RGB, canvas
size; 128 grey = nothing: a transparent pixel is exactly neutral for an Overlay blend, and a half-transparent pixel gives exactly the
result of compositing the overlay at that opacity) and `watermark_blend.json` (key colour, where the visible parts are, opacity),
(3) gives render_video the FFmpeg filter that blends only those small regions on every clip (pixels elsewhere stay bit-identical).
The end screen is added after the render, so it never gets the watermark."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

OPACITY = 0.70                 # CapCut: blend Overlay, slider 70 percent
KEY_LO, KEY_HI = 24.0, 60.0    # CapCut intensity 50 percent: chroma distance (Cb/Cr, 0-255) from fully removed to fully kept
MAX_COVERAGE = 0.35            # more visible than this = the key failed (the green was not removed)
MIN_COVERAGE = 0.00005         # nothing visible = nothing to overlay
MAX_REGIONS = 4
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


def ycc(a: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return 128 - 0.168736 * r - 0.331264 * g + 0.5 * b, 128 + 0.5 * r - 0.418688 * g - 0.081312 * b


def find_key(a: np.ndarray) -> np.ndarray:
    """The green screen colour = the most common colour of the image."""
    q = (a // 8).astype(np.int32)
    code = q[..., 0] * 1024 + q[..., 1] * 32 + q[..., 2]
    vals, counts = np.unique(code.ravel(), return_counts=True)
    top = vals[counts.argmax()]
    m = code == top
    key = a[m].mean(axis=0, dtype=np.float64)
    if not (key[1] > key[0] + 40 and key[1] > key[2] + 40):
        raise ValueError(f"the most common colour of the watermark image is not green ({int(key[0])},{int(key[1])},{int(key[2])})")
    return key


def crop_to_green(a: np.ndarray, key: np.ndarray) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """Cut away borders that are not the green screen (a screenshot may have black bars or an interface around it)."""
    cb, cr = ycc(a)
    kcb, kcr = ycc(key.reshape(1, 1, 3))
    near = np.hypot(cb - kcb[0, 0], cr - kcr[0, 0]) < KEY_LO
    rows = np.where(near.mean(axis=1) > 0.5)[0]
    cols = np.where(near.mean(axis=0) > 0.5)[0]
    if len(rows) == 0 or len(cols) == 0:
        return a, (0, 0, a.shape[1], a.shape[0])
    y0, y1, x0, x1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    if (y1 - y0) * (x1 - x0) < 0.3 * a.shape[0] * a.shape[1]:
        return a, (0, 0, a.shape[1], a.shape[0])
    return a[y0:y1, x0:x1], (int(x0), int(y0), int(x1), int(y1))


def key_out(a: np.ndarray, key: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(foreground colours 0-255, alpha 0-1). Edge pixels lose the green they picked up from the screen (clean up edge)."""
    cb, cr = ycc(a)
    kcb, kcr = ycc(key.reshape(1, 1, 3))
    d = np.hypot(cb - kcb[0, 0], cr - kcr[0, 0])
    al = np.clip((d - KEY_LO) / (KEY_HI - KEY_LO), 0.0, 1.0)
    al = al * al * (3 - 2 * al)                                            # smooth step
    fg = (a - (1 - al)[..., None] * key) / np.maximum(al, 0.05)[..., None]  # remove the screen colour from partly covered pixels
    return np.clip(fg, 0, 255), al


def fit(fg: np.ndarray, al: np.ndarray, cw: int, ch: int) -> tuple[np.ndarray, np.ndarray]:
    """Scale to the canvas like CapCut's overlay: stretched when the shape matches (within 5 percent), otherwise fitted and centred."""
    h, w = al.shape
    pm = fg * al[..., None]
    def rs(x: np.ndarray, size: tuple[int, int], mode: str) -> np.ndarray:
        if x.ndim == 2:
            return np.asarray(Image.fromarray(x.astype(np.float32), "F").resize(size, Image.LANCZOS))
        return np.stack([rs(x[..., i], size, mode) for i in range(x.shape[2])], axis=-1)
    if abs((w / h) / (cw / ch) - 1) <= 0.05:
        size, off = (cw, ch), (0, 0)
    else:
        sc = min(cw / w, ch / h)
        size = (max(1, round(w * sc)), max(1, round(h * sc)))
        off = ((cw - size[0]) // 2, (ch - size[1]) // 2)
    pm2, al2 = np.clip(rs(pm, size, "pm"), 0, 255), np.clip(rs(al, size, "a"), 0, 1)
    PM, AL = np.zeros((ch, cw, 3), np.float32), np.zeros((ch, cw), np.float32)
    PM[off[1]:off[1] + size[1], off[0]:off[0] + size[0]] = pm2
    AL[off[1]:off[1] + size[1], off[0]:off[0] + size[0]] = al2
    FG = np.where(AL[..., None] > 1e-3, PM / np.maximum(AL, 1e-3)[..., None], 0)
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


def prepare(src: str, out_png: str, canvas: tuple[int, int] = (1920, 1080)) -> dict:
    """Key the watermark image and write watermark_blend.png / .json next to out_png. Raises ValueError with a plain reason."""
    a = np.asarray(Image.open(src).convert("RGB"), dtype=np.float32)
    key = find_key(a)
    a2, box = crop_to_green(a, key)
    fg, al = key_out(a2, key)
    FG, AL = fit(fg, al, canvas[0], canvas[1])
    cov = float((AL > 0.05).mean())
    if cov > MAX_COVERAGE:
        raise ValueError(f"the watermark covers {cov:.0%} of the frame after keying: the green was not removed")
    if cov < MIN_COVERAGE:
        raise ValueError("nothing is left of the watermark image after keying out the green")
    blend = 128.0 + AL[..., None] * (FG - 128.0)
    blend = np.where(AL[..., None] < 1e-3, 128.0, blend)
    Image.fromarray(np.clip(np.rint(blend), 0, 255).astype(np.uint8), "RGB").save(out_png, optimize=True)
    info = {"key": "#%02x%02x%02x" % tuple(int(min(255, max(0, round(v)))) for v in key), "source_crop": list(box), "source_size": [a.shape[1], a.shape[0]],
            "coverage": round(cov, 5), "opacity": OPACITY, "regions": regions_of(AL), "canvas": list(canvas)}
    json.dump(info, open(os.path.splitext(out_png)[0] + ".json", "w"), indent=1)
    return info


def blend_filter(info: dict, base: str = "base", wm: str = "wm", out: str = "vwm") -> str:
    """FFmpeg filter_complex part: [base] (yuv420p video) and [wm] (the PNG stream) -> [out], Overlay blend only inside the regions.
    A is the video pixel, B the watermark pixel (128 = neutral). Overlay decides on the video pixel (CapCut / Photoshop)."""
    regs = info["regions"]
    n = len(regs)
    o = info.get("opacity", OPACITY)
    expr = f"if(eq(B,128),A,A+{o}*(if(lt(A,128),2*A*B/255,255-2*(255-A)*(255-B)/255)-A))"
    parts = [f"[{base}]split={n + 1}[b_all]" + "".join(f"[b{i}]" for i in range(n)),
             f"[{wm}]split={n}" + "".join(f"[w{i}]" for i in range(n))]
    cur = "b_all"
    for i, r in enumerate(regs):
        c = f"{r['w']}:{r['h']}:{r['x']}:{r['y']}"
        parts.append(f"[b{i}]crop={c},format=gbrp[bc{i}]")
        parts.append(f"[w{i}]crop={c},format=gbrp[wc{i}]")
        parts.append(f"[bc{i}][wc{i}]blend=all_expr='{expr}':shortest=1,format=yuv420p[o{i}]")
        nxt = out if i == n - 1 else f"t{i}"
        parts.append(f"[{cur}][o{i}]overlay={r['x']}:{r['y']}:format=yuv420[{nxt}]")
        cur = nxt
    return ";".join(parts)


def pick_image(files: list) -> dict | None:
    imgs = [f for f in files or [] if int(f.get("size") or 0) > 0
            and (str(f.get("mime", "")).startswith("image/") or str(f.get("name", "")).lower().endswith(IMG_EXT))]
    return max(imgs, key=lambda f: f.get("modified", 0)) if imgs else None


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
        return "skipped: no image in the Drive folder 'Watermark' next to 'resources'"
    import end_screen as ES
    os.makedirs(workdir, exist_ok=True)
    dest = os.path.join(workdir, "watermark_src" + (os.path.splitext(f["name"])[1].lower() or ".jpg"))
    ES.download(f, dest)
    info = prepare(dest, os.path.join(workdir, "watermark_blend.png"))
    where = ", ".join(f"{r['w']}x{r['h']} at {r['x']},{r['y']}" for r in info["regions"])
    return (f"used '{f['name']}': green {info['key']}, {info['coverage']:.2%} of the frame stays visible in {len(info['regions'])} "
            f"place(s) ({where}), Overlay blend {int(info['opacity'] * 100)} percent")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Key a green-screen watermark image into build/watermark/watermark_blend.png")
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    print(json.dumps(prepare(a.image, a.out), indent=1))
