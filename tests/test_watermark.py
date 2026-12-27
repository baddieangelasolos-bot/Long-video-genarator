"""Watermark: keying of the green-screen image, the blend regions and the real FFmpeg overlay on a rendered clip.
Run: python -m unittest tests.test_watermark"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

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


def make_image(path, size=(1220, 676), bars=0):
    """Green screen with white lettering and a soft black shadow in the middle, like the owner's watermark image."""
    w, h = size
    f = font(110)
    im = Image.new("RGB", (w, h), GREEN)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((w // 2, h // 2), "MAZIC MESSI", font=f, fill=200, anchor="mm", stroke_width=6, stroke_fill=200)
    im.paste((0, 0, 0), (0, 0), mask.filter(ImageFilter.GaussianBlur(8)))
    ImageDraw.Draw(im).text((w // 2, h // 2), "MAZIC MESSI", font=f, fill=(255, 255, 255), anchor="mm")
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

    def test_small_at_the_bottom_centre_like_the_capcut_project(self):
        for name, size in (("a", (1220, 676)), ("b", (2440, 1000))):         # another screenshot shape: same spot, same size
            make_image(self.t / f"{name}.jpg", size=size)
            info = WO.prepare(str(self.t / f"{name}.jpg"), str(self.t / f"{name}.png"))
            x0, y0, x1, y1 = info["box"]
            self.assertAlmostEqual(x1 - x0, 169, delta=4)
            self.assertAlmostEqual((x0 + x1) / 2, 960, delta=3)
            self.assertAlmostEqual((y0 + y1) / 2, 888, delta=3)
            self.assertEqual(len(info["regions"]), 1)
        png = np.asarray(Image.open(self.t / "a.png")).astype(int)
        self.assertEqual(png.shape, (1080, 1920, 3))
        r = info = WO.prepare(str(self.t / "a.jpg"), str(self.t / "a.png"))["regions"][0]
        mask = np.zeros((1080, 1920), bool)
        self.assertTrue(r["x"] % 2 == 0 and r["y"] % 2 == 0 and r["w"] % 2 == 0 and r["h"] % 2 == 0)
        mask[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]] = True
        self.assertTrue((png[~mask] == 128).all(), "everything outside the region must be neutral grey")
        self.assertGreater(png.max(), 240)                                  # white stays white

    def test_no_green_is_left_and_the_shadow_turns_black(self):
        make_image(self.t / "wm.jpg")
        WO.prepare(str(self.t / "wm.jpg"), str(self.t / "wm.png"))
        png = np.asarray(Image.open(self.t / "wm.png")).astype(int)
        self.assertLessEqual((png[..., 1] - np.maximum(png[..., 0], png[..., 2])).max(), 4)
        self.assertLess(png.min(), 100)                                     # the dark shadow is still there

    def test_black_borders_are_cut_away(self):
        make_image(self.t / "a.jpg")
        make_image(self.t / "b.jpg", size=(1920, 1080), bars=60)
        a = WO.prepare(str(self.t / "a.jpg"), str(self.t / "a.png"))
        b = WO.prepare(str(self.t / "b.jpg"), str(self.t / "b.png"))
        self.assertEqual(len(b["regions"]), 1)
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
                 {"id": "c", "name": "x.mp4", "size": 5, "mime": "video/mp4", "modified": 99},
                 {"id": "d", "name": "notes.txt", "size": 5, "mime": "text/plain", "modified": 100}]
        self.assertEqual(WO.pick_image(files)["id"], "c")            # newest picture or video; other files are ignored
        self.assertIsNone(WO.pick_image([]))


class TestAnyWatermark(unittest.TestCase):
    """The owner may put any watermark in the folder: it gets the same place, size and blend."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.t = Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def box_of(self, path):
        info = WO.prepare(str(path), str(self.t / "out.png"))
        x0, y0, x1, y1 = info["box"]
        return info, x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2

    def test_transparent_png_and_blue_screen(self):
        im = Image.new("RGBA", (800, 300), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((400, 150), "NEW NAME", font=font(100), fill=(255, 255, 255, 255), anchor="mm")
        im.save(self.t / "a.png")
        blue = Image.new("RGB", (800, 300), (20, 30, 245))
        ImageDraw.Draw(blue).text((400, 150), "NEW NAME", font=font(100), fill=(255, 255, 255), anchor="mm")
        blue.save(self.t / "b.jpg", quality=92)
        for p, how in ((self.t / "a.png", "own transparency"), (self.t / "b.jpg", "#")):
            info, w, h, cx, cy = self.box_of(p)
            self.assertIn(how, info["key"])
            self.assertAlmostEqual(w, 169, delta=5)
            self.assertAlmostEqual(cx, 960, delta=3)
            self.assertAlmostEqual(cy, 888, delta=3)

    def test_a_square_logo_stays_small(self):
        im = Image.new("RGB", (900, 900), GREEN)
        ImageDraw.Draw(im).ellipse([250, 250, 650, 650], fill=(255, 255, 255))
        im.save(self.t / "logo.jpg", quality=92)
        _, w, h, cx, cy = self.box_of(self.t / "logo.jpg")
        self.assertLessEqual(h, 82)
        self.assertAlmostEqual(w, h, delta=3)
        self.assertAlmostEqual(cy, 888, delta=3)

    def test_a_video_in_the_folder_is_used_as_a_still(self):
        make_image(self.t / "wm.jpg")
        ff("-loop", "1", "-i", str(self.t / "wm.jpg"), "-t", "2", "-vf", "scale=1220:676", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "10", str(self.t / "wm.mp4"))
        self.assertEqual(WO.pick_image([{"name": "a.jpg", "mime": "image/jpeg", "size": 1, "modified": 1},
                                        {"name": "b.mp4", "mime": "video/mp4", "size": 1, "modified": 2}])["name"], "b.mp4")
        _, w, _, cx, cy = self.box_of(WO.still_from_video(str(self.t / "wm.mp4"), str(self.t / "still.png")))
        self.assertAlmostEqual(w, 169, delta=5)
        self.assertAlmostEqual(cy, 888, delta=4)


class TestRender(unittest.TestCase):
    def test_overlay_only_inside_regions_and_matches_the_overlay_formula(self):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            make_image(t / "wm.jpg")
            info = WO.prepare(str(t / "wm.jpg"), str(t / "wm.png"))
            info["png"] = str(t / "wm.png")
            ff("-f", "lavfi", "-i", "color=c=0x6a8a40:size=1280x720:rate=30:duration=3", "-f", "lavfi", "-i", "anullsrc", "-t", "3", "-c:v", "libx264", str(t / "src.mp4"))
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
            sel = (png >= 250).all(axis=2) & mask
            self.assertGreater(sel.sum(), 100)
            va = a[sel]
            exp = np.where(va < 128, 2 * va, 255)
            exp = va + 0.7 * (exp - va)
            err = np.abs(b[sel] - exp)
            self.assertLess(np.median(err), 6)

    def test_no_box_where_there_is_no_lettering(self):
        """27 Dec 2026: a pale rectangle showed around the lettering. Where the watermark is empty the picture must be untouched."""
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            make_image(t / "wm.jpg")
            info = WO.prepare(str(t / "wm.jpg"), str(t / "wm.png"))
            info["png"] = str(t / "wm.png")
            spec = json.load(open(ROOT / "config" / "master_rendering_template.json"))["render_spec"]
            spec["video"].update({"preset": "ultrafast", "crf": 0, "profile": "high444"})
            clear = (np.asarray(Image.open(t / "wm.png")) == 128).all(axis=2)
            r = info["regions"][0]
            region = np.zeros((1080, 1920), bool)
            region[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]] = True
            shot = {"shot_id": "s1", "source_video_file": "src.mp4", "trim_start": 0.2, "speed_multiplier": 1.0}
            for i, colour in enumerate(("0x3a1418", "0x6a8a40", "0xd8d4c8")):
                ff("-f", "lavfi", "-i", f"color=c={colour}:size=1920x1080:rate=30:duration=2", "-vf", "noise=alls=30:allf=t",
                   "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(t / f"src{i}.mp4"))
                luma = []
                for j, wm in enumerate((None, info)):
                    seg = RV.render_clip(10 * i + j, shot, 3, t / f"src{i}.mp4", False, spec, t, wm)
                    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(seg), "-frames:v", "1", "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"],
                                         capture_output=True, check=True).stdout
                    luma.append(np.frombuffer(raw, np.uint8)[:1920 * 1080].reshape(1080, 1920).astype(int))
                diff = np.abs(luma[1] - luma[0])
                self.assertEqual(diff[region & clear].max(), 0, colour)        # no box
                self.assertGreater(diff[region & ~clear].max(), 8, colour)     # the lettering is still there


if __name__ == "__main__":
    unittest.main()
