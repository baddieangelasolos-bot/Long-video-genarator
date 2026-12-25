"""Watermark: keying of the green-screen image, the blend regions and the real FFmpeg overlay on a rendered clip.
Run: python -m unittest tests.test_watermark"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "autonomy"))
sys.path.insert(0, str(ROOT / "scripts"))
import watermark_overlay as WO  # noqa: E402
import render_video as RV  # noqa: E402

GREEN = (43, 255, 0)


def font(n):
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", n)
    except OSError:
        return ImageFont.load_default(n)


def make_image(path, size=(1920, 1080), bars=0):
    """Green screen, bold white text top right, faint text bottom centre (like the owner's watermark)."""
    w, h = size
    im = Image.new("RGB", (w, h), GREEN)
    d = ImageDraw.Draw(im)
    d.text((w - 330, 40), "MAZIC MESSI", font=font(36), fill=(255, 255, 255))
    d.text((w // 2 - 120, h - 90), "MAZIC MESSI", font=font(28), fill=(150, 215, 110))
    if bars:
        big = Image.new("RGB", (w + 2 * bars, h + 2 * bars), (0, 0, 0))
        big.paste(im, (bars, bars))
        im = big
    im.save(path, quality=92)


def ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a], check=True)


class TestPrepare(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_key_and_regions(self):
        make_image(self.t / "wm.jpg")
        info = WO.prepare(str(self.t / "wm.jpg"), str(self.t / "wm.png"))
        self.assertTrue(info["key"].startswith("#2b") or info["key"].startswith("#2a") or info["key"].startswith("#2c"), info["key"])
        self.assertEqual(len(info["regions"]), 2)
        self.assertLess(info["coverage"], 0.02)
        png = np.asarray(Image.open(self.t / "wm.png"))
        self.assertEqual(png.shape, (1080, 1920, 3))
        mask = np.zeros((1080, 1920), bool)
        for r in info["regions"]:
            self.assertTrue(r["x"] % 2 == 0 and r["y"] % 2 == 0 and r["w"] % 2 == 0 and r["h"] % 2 == 0)
            mask[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]] = True
        self.assertTrue((png[~mask] == 128).all(), "everything outside the regions must be neutral grey")
        top = min(info["regions"], key=lambda r: r["y"])
        self.assertGreater(top["x"], 1500)
        self.assertLess(top["y"], 120)                                   # bold text sits top right
        self.assertGreater(png[top["y"]:top["y"] + top["h"], top["x"]:top["x"] + top["w"]].max(), 240)   # white stays white
        self.assertLess(abs(int(png[..., 1].astype(int).max()) - 255), 256)

    def test_black_borders_are_cut_away(self):
        make_image(self.t / "a.jpg")
        make_image(self.t / "b.jpg", size=(1920, 1080), bars=60)
        a = WO.prepare(str(self.t / "a.jpg"), str(self.t / "a.png"))
        b = WO.prepare(str(self.t / "b.jpg"), str(self.t / "b.png"))
        self.assertEqual(len(b["regions"]), 2)
        for ra, rb in zip(a["regions"], b["regions"]):
            for k in ("x", "y"):
                self.assertLess(abs(ra[k] - rb[k]), 12)

    def test_no_green_or_all_green_is_refused(self):
        Image.new("RGB", (800, 450), (120, 120, 120)).save(self.t / "g.png")
        with self.assertRaises(ValueError):
            WO.prepare(str(self.t / "g.png"), str(self.t / "g_out.png"))
        Image.new("RGB", (800, 450), GREEN).save(self.t / "all.png")
        with self.assertRaises(ValueError):
            WO.prepare(str(self.t / "all.png"), str(self.t / "all_out.png"))

    def test_pick_image(self):
        files = [{"id": "a", "name": "old.jpg", "size": 5, "mime": "image/jpeg", "modified": 1},
                 {"id": "b", "name": "new.png", "size": 5, "mime": "image/png", "modified": 9},
                 {"id": "c", "name": "x.mp4", "size": 5, "mime": "video/mp4", "modified": 99}]
        self.assertEqual(WO.pick_image(files)["id"], "b")
        self.assertIsNone(WO.pick_image([]))


class TestRender(unittest.TestCase):
    def test_overlay_only_inside_regions_and_matches_the_overlay_formula(self):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            make_image(t / "wm.jpg")
            info = WO.prepare(str(t / "wm.jpg"), str(t / "wm.png"))
            info["png"] = str(t / "wm.png")
            ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=3", "-f", "lavfi", "-i", "anullsrc", "-t", "3", "-c:v", "libx264", str(t / "src.mp4"))
            spec = json.load(open(ROOT / "config" / "master_rendering_template.json"))["render_spec"]
            spec["video"].update({"preset": "ultrafast", "crf": 0, "profile": "high444"})      # lossless: compares the filter, not encoder noise
            shot = {"shot_id": "s1", "source_video_file": "src.mp4", "trim_start": 0.2, "speed_multiplier": 1.0}
            plain = RV.render_clip(0, shot, 60, t / "src.mp4", False, spec, t)
            (t / "plain.ts").write_bytes(plain.read_bytes())
            marked = RV.render_clip(1, shot, 60, t / "src.mp4", False, spec, t, info)

            def frames(p):
                raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-vf", "select=eq(n\\,30)", "-frames:v", "1", "-pix_fmt", "rgb24",
                                      "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
                return np.frombuffer(raw, np.uint8).reshape(1080, 1920, 3).astype(int)
            n = lambda p: int(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout.split()[0])
            self.assertEqual(n(plain), 60)
            self.assertEqual(n(marked), 60)
            a, b = frames(t / "plain.ts"), frames(marked)
            mask = np.zeros((1080, 1920), bool)
            for r in info["regions"]:
                mask[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]] = True
            outside = np.abs(a - b)[~mask]
            self.assertEqual(outside.max(), 0, "pixels outside the watermark regions must stay bit-identical")
            inside = np.abs(a - b)[mask]
            self.assertGreater(inside.max(), 40, "the watermark must be visible")
            # formula check on solid white watermark pixels: video v -> v + 0.7 * (overlay(v, 255) - v)
            png = np.asarray(Image.open(t / "wm.png")).astype(int)
            sel = (png == 255).all(axis=2) & mask
            va = a[sel]
            exp = np.where(va < 128, 2 * va, 255)
            exp = va + 0.7 * (exp - va)
            err = np.abs(b[sel] - exp)
            self.assertLess(np.median(err), 6)


if __name__ == "__main__":
    unittest.main()
