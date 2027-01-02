#!/usr/bin/env python3
"""
transitions.py (v7-effects-testing) - the owner's 12 chosen transitions, drawn by code.

The owner sent a screen recording of the CapCut transitions he wants (2 Jan 2027). These are our own code versions,
matched by eye to that recording for order of colours, shapes and timing. They are NOT CapCut's files (CapCut does not
allow its materials to be taken out of the app). Abandoned TV, Glass-cutting and Vertical Flash are left out on his order.

apply(name, u, img): img is the picture block (BGR uint8, no black bars), u runs 0..1 over the whole transition.
u < EFFECTS[name].cut belongs to the outgoing clip, u >= cut to the incoming clip. Every effect starts and ends on the
untouched picture and only uses the clip's own frames, so clip lengths, music timing and cut points never change.
"""
from __future__ import annotations

from collections import namedtuple

import cv2
import numpy as np

LW, LH = 480, 240                                   # the soft light is drawn small and scaled up
X, Y = np.meshgrid(np.linspace(0, 1, LW, dtype=np.float32), np.linspace(0, 1, LH, dtype=np.float32))


# ---------------------------------------------------------------- helpers ---
def k(u, *p):
    """Keyframes: k(u, (0, 0), (0.5, 1), (1, 0))."""
    return float(np.interp(u, [a for a, _ in p], [b for _, b in p]))


def colour(u, *p):
    """Colour keyframes (u, (r, g, b), strength) -> (r, g, b) in 0..1 already multiplied by the strength."""
    us = [a for a, _, _ in p]
    rgb = [np.interp(u, us, [c[i] for _, c, _ in p]) for i in range(3)]
    return np.array(rgb, np.float32) / 255.0 * float(np.interp(u, us, [s for _, _, s in p]))


def lay(L, mask, rgb, amt=1.0):
    """Screen one coloured shape onto the light layer L (RGB, 0..1)."""
    if amt <= 0:
        return
    m = np.clip(mask * amt, 0, 1)[..., None]
    L += (1 - L) * m * (np.asarray(rgb, np.float32) / 255.0)


def wash(L, rgb01):
    L += (1 - L) * rgb01


def blob(cx, cy, rx, ry, hard=1.0):
    return np.exp(-((((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2) ** hard))


def band(pos, width, slope=0.0):
    """A soft stripe; slope 0 = vertical, positive = leaning."""
    return np.exp(-(((X + (Y - 0.5) * slope - pos) / width) ** 2))


def hband(pos, width, slope=0.0):
    return np.exp(-(((Y + (X - 0.5) * slope - pos) / width) ** 2))


def window(u, a, b, edge=0.03):
    """1 between a and b with short soft edges."""
    return float(np.clip(min(u - a, b - u) / edge + 0.5, 0, 1))


def blurred(img, amt, sx=0.018, sy=0.018):
    if amt <= 0.01:
        return img
    h, w = img.shape[:2]
    small = cv2.resize(img, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), max(0.1, w / 4 * sx * amt), sigmaY=max(0.1, w / 4 * sy * amt))
    big = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
    m = min(1.0, amt * 2)
    return cv2.addWeighted(big, m, img, 1 - m, 0)


def zoomed(img, z):
    if abs(z - 1) < 0.002:
        return img
    h, w = img.shape[:2]
    M = np.float32([[z, 0, (1 - z) * w / 2], [0, z, (1 - z) * h / 2]])
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


WHITE, ICE = (255, 255, 255), (236, 252, 255)


# ---------------------------------------------------------------- effects ---
def glare_3(u, img, L):
    wash(L, colour(u, (0, (0, 225, 245), 0), (.08, (0, 225, 245), .88), (.24, (165, 248, 255), .96), (.36, (120, 110, 190), .8),
                   (.47, (165, 95, 55), 1), (.55, (255, 250, 238), .98), (.62, (255, 250, 238), .98), (.69, (250, 195, 235), .85),
                   (.76, (165, 55, 45), 1), (.86, (110, 40, 170), .9), (.95, (110, 40, 170), .7), (1, (110, 40, 170), 0)))
    lay(L, band(k(u, (0, 1.1), (.35, 0)), .09), (220, 255, 255), k(u, (0, 0), (.1, .8), (.35, 0)))
    return blurred(img, k(u, (0, 0), (.12, .7), (.4, 0)), sx=.012, sy=.001)


def scorched(u, img, L):
    wash(L, colour(u, (0, (255, 70, 60), 0), (.07, (255, 78, 68), .76), (.18, (255, 78, 68), .76), (.25, (255, 205, 0), .99), (.35, (255, 214, 10), .99),
                   (.43, (255, 232, 110), .99), (.5, WHITE, 1), (.66, WHITE, 1), (.74, (255, 222, 190), .86),
                   (.9, (255, 216, 180), .74), (1, (255, 236, 222), 0)))
    lay(L, np.ones_like(X), WHITE, k(u, (.3, 0), (.4, .5), (.5, 1), (.68, 1), (.76, 0)))
    lay(L, blob(1.0, .4, .22, .8), (255, 175, 190), k(u, (.66, 0), (.75, .9), (1, 0)))
    return img


def glare_2(u, img, L):
    wash(L, colour(u, (0, (190, 60, 10), 0), (.15, (188, 58, 8), .92), (.3, (248, 150, 28), .97), (.42, (255, 249, 236), .98),
                   (.56, (255, 249, 236), .96), (.66, (235, 128, 28), .9), (.86, (235, 128, 28), .75), (1, (235, 128, 28), 0)))
    a = k(u, (.58, 0), (.68, .75), (1, 0))
    lay(L, band(k(u, (.6, .2), (1, .45)), .05), (255, 225, 190), a)
    lay(L, band(k(u, (.6, .85), (1, .65)), .035), (255, 225, 190), a * .8)
    return img


def neon_burn(u, img, L):
    edge = k(u, (0, -.15), (.2, .6))                                          # white light enters from the left
    lay(L, np.clip((edge - X) / .12 + .5, 0, 1), (255, 250, 225), window(u, .02, .22))
    a = window(u, .2, .46)
    mag = np.clip((.3 - (X + (Y - .5) * .12)) / .12 + .5, 0, 1)
    lay(L, 1 - mag, (255, 245, 40), a * .95)
    lay(L, mag, (255, 45, 240), a * .96)
    lay(L, blob(.55, .45, .35, .6), WHITE, a * .55)
    b = window(u, .46, .63)
    if b > 0:                                                                 # white X with a red wedge
        lay(L, np.ones_like(X), (255, 240, 150), b * .85)
        lay(L, np.clip(1 - np.abs(Y - .5) * 3, 0, 1) * np.clip(.28 - X, 0, 1) * 5, (255, 130, 0), b)
        for s in (1, -1):
            d = np.abs((X - .5) * 1.25 - s * (Y - .5) * .75)
            lay(L, np.clip((.085 - d) / .012 + .5, 0, 1), WHITE, b)
        lay(L, np.clip((.2 - Y - np.abs(X - .48) * 1.4) / .01, 0, 1), (255, 40, 0), b)
    lay(L, np.ones_like(X), WHITE, k(u, (.6, 0), (.64, 1), (.79, 1), (.83, 0)))
    c = k(u, (.79, 0), (.83, 1), (.9, 1), (1, 0))
    d = (X + Y) / 2
    red = np.exp(-(((d - .36) / .17) ** 4))
    lay(L, 1 - red, (255, 245, 60), c * .9)
    lay(L, red, (255, 5, 15), c)
    return img


def film_erase(u, img, L):
    right = np.clip((X - .25) * 1.6, 0, 1)
    lay(L, right, (215, 228, 255), window(u, .02, .09))
    lay(L, right, WHITE, window(u, .08, .15))
    lay(L, blob(.45, .3, .35, .6), (255, 40, 0), window(u, .08, .15))
    lay(L, np.ones_like(X), (255, 120, 20), window(u, .09, .15) * .45)
    lay(L, 1 - X, (255, 40, 70), window(u, .14, .22))
    lay(L, X, (205, 230, 255), window(u, .14, .22))
    lay(L, np.ones_like(X), (255, 185, 50), window(u, .21, .36) * .78)
    lay(L, blob(.75, .25, .35, .5), (255, 245, 215), window(u, .21, .31))
    for y in (.22, .62):
        lay(L, hband(y, .07), (170, 200, 255), window(u, .29, .37) * .8)
    p = window(u, .36, .46)
    lay(L, np.ones_like(X), (255, 70, 85), p * .68)
    lay(L, hband(.52, .035), (255, 0, 0), p)
    lay(L, np.clip((.07 - X) / .01, 0, 1), (255, 20, 40), window(u, .38, .48))
    if .38 <= u < .68:                                                        # thin film scratches travelling down
        y = k(u, (.38, .05), (.47, .12), (.52, .45), (.58, .72), (.68, .98))
        lay(L, hband(y, .006, .14), (255, 190, 90), .95)
        lay(L, hband(y + .18, .004, -.06), (255, 215, 150), .8 * window(u, .5, .62))
    lay(L, np.ones_like(X), (255, 80, 45), window(u, .69, .77) * .8)
    b = window(u, .76, .87)
    lay(L, np.ones_like(X), (40, 190, 255), b * .72)
    lay(L, hband(.24, .08, .05), WHITE, b * .9)
    lay(L, np.ones_like(X), (255, 70, 95), k(u, (.85, 0), (.88, .75), (.95, .7), (1, 0)))
    return img


def laser_spasm(u, img, L):
    d = X * .55 + Y * .45
    lay(L, np.exp(-(((d - k(u, (0, .34), (.3, .5))) / .27) ** 2)), (255, 20, 255), window(u, .04, .3, .06))
    b = window(u, .3, .66, .05)
    lay(L, np.ones_like(X), (255, 255, 55), b * .96)
    lay(L, blob(.45, .68, .55, .55), WHITE, b)
    d2 = X * .5 - Y * .5 + .5
    lay(L, np.exp(-(((d2 - k(u, (.64, .36), (1, .56))) / .25) ** 2)), (95, 255, 35), window(u, .64, .97, .06))
    return img


def light_fragments(u, img, L):
    warm = (255, 232, 160)
    a = k(u, (0, 0), (.05, 1), (.13, 1), (.22, .25), (.3, 0))
    for cx, cy, r in ((.07, .3, .09), (.16, .82, .13), (.93, .16, .1), (.84, .62, .07), (.6, .93, .09)):
        lay(L, blob(cx + .12 * u, cy, r, r * 1.9, 3), warm, a)
    wash(L, colour(u, (0, (185, 105, 5), 0), (.13, (185, 105, 5), 0), (.18, (185, 105, 5), .62), (.3, (185, 105, 5), .5),
                   (.38, (255, 225, 150), .45), (1, (255, 225, 150), 0)))
    lay(L, band(k(u, (.25, -.3), (.45, .3), (.7, .12)), .2, .5), (255, 215, 90), k(u, (.25, 0), (.34, 1), (.6, .9), (.72, 0)))
    lay(L, np.ones_like(X), (255, 253, 247), k(u, (.3, 0), (.44, .93), (.52, 1), (.68, 1), (.8, .35), (.86, 0)))
    lay(L, np.ones_like(X), (255, 220, 160), k(u, (.68, 0), (.76, .6), (.86, .3), (1, 0)))
    lay(L, band(.1, .13, .45), (255, 205, 80), window(u, .52, .72, .08) * .85)
    wash(L, colour(u, (.8, (185, 105, 5), 0), (.87, (185, 105, 5), .5), (1, (185, 105, 5), 0)))
    return img


def glowburst_2(u, img, L):
    a = k(u, (0, 0), (.22, .85), (.38, 1), (.62, 1), (.82, .4), (1, 0))
    img = blurred(zoomed(img, 1 + .09 * a), a, sx=.02, sy=.02)
    lay(L, np.ones_like(X), (255, 246, 232), k(u, (0, 0), (.16, .32), (.4, .55), (.6, .52), (.85, .18), (1, 0)))
    for cx, cy, dx, r in ((.25, .3, .25, .26), (.68, .55, -.18, .3), (.5, .15, .1, .2)):
        lay(L, blob(cx + dx * u, cy, r, r * 1.7), (255, 228, 188), a * .65)
    return img


def neon_leak(u, img, L):
    a = window(u, .03, .15, .05)                                              # green orbs
    lay(L, blob(.33 + .2 * u, .36, .2, .42), (70, 255, 110), a)
    lay(L, blob(.08, .72, .13, .28), (190, 255, 120), a)
    lay(L, blob(.36 + .2 * u, .4, .09, .18), WHITE, a)
    lay(L, blob(.08, .2, .1, .25), (255, 90, 60), a * .8)
    b = window(u, .14, .28, .04)                                              # pink bloom
    lay(L, blob(.4, .34, .36, .68, 2), (255, 70, 235), b)
    lay(L, blob(.18, 1.0, .35, .35), (60, 255, 215), b)
    lay(L, blob(.62, .5, .24, .6, 2), WHITE, b)
    lay(L, blob(.3, .33, .045, .09, 3), WHITE, b)
    c = window(u, .27, .42, .04)                                              # violet to white
    lay(L, np.clip(1 - (1 - Y) * .4, 0, 1) * (1 - X * .3), (95, 85, 255), c)
    lay(L, blob(.62, .2, .55, .75, 2), WHITE, c)
    lay(L, np.ones_like(X), WHITE, k(u, (.36, 0), (.42, 1), (.54, 1), (.58, 0)))
    d = window(u, .54, .69, .05)
    lay(L, np.ones_like(X), (190, 218, 255), d * .65)
    lay(L, blob(.6, .25, .5, .55), WHITE, d)
    e = window(u, .68, .81, .05)
    lay(L, blob(.5, .98, .42, .68, 2), (235, 80, 255), e)
    lay(L, blob(.5, 1.05, .25, .45, 2), WHITE, e)
    lay(L, blob(.05, .55, .16, .75), (100, 195, 255), window(u, .8, .95, .08) * .9)
    return img


def cyber_flare(u, img, L):
    v = (112, 55, 222)
    wash(L, colour(u, (0, v, 0), (.1, v, .3), (.2, v, .52), (.28, (150, 120, 240), .72), (.34, (245, 238, 255), .96),
                   (.42, (245, 238, 255), .93), (.5, (160, 125, 240), .62), (.64, v, .42), (.82, v, .18), (1, v, 0)))
    lay(L, blob(k(u, (.15, -.1), (.55, .75)), .18, .2, .5), WHITE, k(u, (.15, 0), (.3, .9), (.46, .8), (.6, 0)))
    return img


def pastel_motion(u, img, L):
    a = window(u, .05, .15, .02)                                              # pink with a cyan X
    if a > 0:
        d = np.minimum(np.abs((X - .5) * 1.2 - (Y - .5) * .8), np.abs((X - .5) * 1.2 + (Y - .5) * .8))
        cross = np.clip((.09 - d) / .01 + .5, 0, 1)
        lay(L, 1 - cross, (215, 95, 100), a)
        lay(L, cross, (0, 225, 220), a)
    b = window(u, .28, .43, .04)                                              # teal shade and a white upright line
    lay(L, np.ones_like(X), (10, 55, 55), b)
    lay(L, band(k(u, (.28, .97), (.43, .88)), .012), WHITE, b)
    lay(L, band(.9, .07), (210, 255, 255), b * .6)
    lay(L, np.ones_like(X), ICE, k(u, (.4, 0), (.46, 1), (.68, 1), (.72, 0)))
    c = window(u, .71, .96, .03)
    lay(L, np.ones_like(X), (255, 30, 55), c * .8)
    p = window(u, .71, .85, .02)
    lay(L, blob(k(u, (.7, .42), (.85, .52)), .55, .09, .11, 4), (230, 255, 70), p)
    lay(L, blob(.12, .8, .1, .05, 3), (230, 255, 70), p)
    s = window(u, .85, .96, .02)
    for cx, cy in ((.18, .25), (.42, .68), (.75, .45), (.88, .8)):
        lay(L, np.exp(-((((X - cx) - (Y - cy) * -.6) / .09) ** 6 + (((Y - cy) + (X - cx) * .5) / .03) ** 4)), (225, 255, 80), s)
    return img


def sunset_flash(u, img, L):
    wash(L, colour(u, (0, (255, 85, 10), 0), (.04, (255, 85, 10), .82), (.09, (255, 110, 10), .86), (.13, (255, 225, 30), .94),
                   (.2, (255, 238, 120), .97), (.25, WHITE, 1), (.36, WHITE, 1), (.41, (255, 250, 150), .97),
                   (.5, (255, 226, 35), .93), (.6, (255, 152, 15), .87), (.72, (255, 85, 55), .74), (.88, (255, 75, 75), .4),
                   (1, (255, 75, 75), 0)))
    lay(L, np.clip(X * 1.4 - .3, 0, 1), (255, 250, 90), k(u, (0, 0), (.06, .85), (.18, .6), (.3, 0), (.42, 0), (.55, .55), (.75, 0)))
    return img


Effect = namedtuple("Effect", "fn seconds cut about")
EFFECTS = {
    "glare_3": Effect(glare_3, .62, .57, "cyan to violet glare; cool, stylish"),
    "glare_2": Effect(glare_2, .48, .46, "quick warm orange glare"),
    "scorched": Effect(scorched, .60, .52, "red, yellow, white burn; strong"),
    "neon_burn": Effect(neon_burn, .56, .68, "pink and yellow burn with a white X; very loud"),
    "film_erase": Effect(film_erase, 1.04, .50, "old film: colour flashes and scratch lines; longer"),
    "laser_spasm": Effect(laser_spasm, .34, .48, "very fast magenta, yellow, green beam; for action"),
    "light_fragments": Effect(light_fragments, 1.40, .56, "warm golden light pieces and white sweep; slow, emotional"),
    "glowburst_2": Effect(glowburst_2, .56, .50, "soft dreamy glow burst with blur"),
    "neon_leak": Effect(neon_leak, .82, .46, "green, pink, violet light leak; party mood"),
    "cyber_flare": Effect(cyber_flare, 1.40, .38, "gentle violet flare; slow, calm"),
    "pastel_motion": Effect(pastel_motion, .75, .56, "pink, ice-white, red shapes; playful"),
    "sunset_flash": Effect(sunset_flash, 1.16, .30, "orange to white to red sunset flash; good for endings"),
}


def apply(name: str, u: float, img: np.ndarray) -> np.ndarray:
    """The picture `img` (BGR) with effect `name` at position u (0..1). Returns a new array."""
    L = np.zeros((LH, LW, 3), np.float32)
    base = EFFECTS[name].fn(float(u), img, L)
    if not L.any():
        return base.copy()
    big = cv2.resize(L[..., ::-1], (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)
    inv = base.astype(np.float32)
    inv -= 255.0
    inv *= 1.0 - big                                # screen: 255 - (255 - picture) * (1 - light)
    inv += 255.0
    return np.clip(inv + 0.5, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- rendering one clip with effects ---
def clip_effects(frames: list[int], ids: list, cuts: list, fps: int = 60) -> list[dict]:
    """For every clip {'head': (name, n_frames), 'tail': (name, n_frames)}. An effect takes at most 45 % of a clip."""
    fx: list[dict] = [{} for _ in frames]
    for c in cuts:
        i, name = c.get("i"), c.get("effect")
        if name not in EFFECTS or not isinstance(i, int) or not 0 <= i < len(frames) - 1 or ids[i] != c.get("shot_id"):
            continue
        total = round(EFFECTS[name].seconds * fps)
        pre = round(total * EFFECTS[name].cut)
        tail, head = min(pre, int(frames[i] * .45)), min(total - pre, int(frames[i + 1] * .45))
        if tail > 0 and head > 0:
            fx[i]["tail"], fx[i + 1]["head"] = (name, tail), (name, head)
    return fx


def frame_plan(frames: int, fx: dict) -> dict[int, tuple[str, float]]:
    """{frame number of the clip: (effect, u)} for the frames that carry an effect."""
    out = {}
    if "head" in fx:
        name, n = fx["head"]
        c = EFFECTS[name].cut
        out.update({j: (name, c + (1 - c) * (j + .5) / n) for j in range(n)})
    if "tail" in fx:
        name, n = fx["tail"]
        out.update({frames - n + j: (name, EFFECTS[name].cut * (j + .5) / n) for j in range(n)})
    return out


def on_yuv(raw: bytes, w: int, h: int, name: str, u: float, top: int, height: int) -> bytes:
    """Apply the effect to one yuv420p frame. Only the DIFFERENCE the effect makes is added, so nothing else shifts."""
    yuv = np.frombuffer(raw, np.uint8).reshape(h * 3 // 2, w)
    bgr = cv2.cvtColor(yuv, cv2.COLOR_YUV2BGR_I420)
    new = bgr.copy()
    new[top:top + height] = apply(name, u, bgr[top:top + height])          # the black bars stay black
    diff = cv2.cvtColor(new, cv2.COLOR_BGR2YUV_I420).astype(np.int16) - cv2.cvtColor(bgr, cv2.COLOR_BGR2YUV_I420)
    return np.clip(yuv + diff, 0, 255).astype(np.uint8).tobytes()
