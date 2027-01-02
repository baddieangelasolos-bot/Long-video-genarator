"""Transition effects (v7-effects-testing): the effects, the owner's config, the places, and a real render of clips."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "autonomy"))
import effects_plan as EP  # noqa: E402
import render_video as RV  # noqa: E402
import transitions as TR  # noqa: E402


def picture():
    y, x = np.mgrid[0:240, 0:480]
    return np.dstack([x % 256, y % 256, (x + y) % 256]).astype(np.uint8)


def shot(i, section, typ, dur=4.0):
    return {"shot_id": f"s{i}", "section": section, "shot_type": typ, "source_video_file": "a.mp4",
            "trim_start": i * 10.0, "duration": dur, "speed_multiplier": 1.0, "transition": "hard_cut"}


SHOTS = [shot(0, "intro", "face"), shot(1, "intro", "face"), shot(2, "main", "wide"), shot(3, "main", "goal"),
         shot(4, "main", "celebration"), shot(5, "main", "dribble"), shot(6, "main", "face"), shot(7, "main", "goal"),
         shot(8, "main", "dribble"), shot(9, "outro", "face")]


class TestEffects(unittest.TestCase):
    def test_the_owners_twelve_and_none_of_the_skipped_three(self):
        self.assertEqual(len(TR.EFFECTS), 12)
        for name in ("abandoned_tv", "glass_cutting", "vertical_flash"):
            self.assertNotIn(name, TR.EFFECTS)

    def test_every_effect_starts_and_ends_on_the_clip_and_shows_in_between(self):
        img = picture()
        for name, e in TR.EFFECTS.items():
            for u in (0.0, 1.0):
                self.assertLess(np.abs(TR.apply(name, u, img).astype(int) - img).mean(), 1.0, f"{name} u={u}")
            strongest = max(np.abs(TR.apply(name, u, img).astype(int) - img).mean() for u in np.linspace(.1, .9, 9))
            self.assertGreater(strongest, 30, name)

    def test_an_effect_takes_at_most_45_percent_of_a_clip(self):
        cuts = [{"i": 0, "shot_id": "a", "effect": "light_fragments"}]
        fx = TR.clip_effects([60, 40], ["a", "b"], cuts)
        self.assertEqual(fx[0]["tail"][1], 27)
        self.assertEqual(fx[1]["head"][1], 18)
        self.assertEqual(sorted(TR.frame_plan(60, fx[0])), list(range(33, 60)))
        self.assertEqual(TR.clip_effects([60, 40], ["x", "b"], cuts), [{}, {}])      # another timeline: ignored


class TestConfig(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "effects.txt"
            p.write_text(text, encoding="utf-8")
            return EP.read_config(p)

    def test_the_shipped_file_is_clean_and_uses_all_twelve(self):
        cfg, warn = EP.read_config(ROOT / "config" / "effects.txt")
        self.assertEqual(warn, [])
        self.assertEqual({n for p in EP.PLACES for n in cfg[p][1]}, set(TR.EFFECTS))

    def test_typos_become_plain_cuts_and_are_reported(self):
        cfg, warn = self.read("intro_to_main = fixed scorch\nbefore_close_up = random: Glare-3, scorched\nnonsense\n")
        self.assertEqual(cfg["intro_to_main"], ("off", []))
        self.assertEqual(cfg["before_close_up"], ("random", ["glare_3", "scorched"]))
        self.assertEqual(len(warn), 3)


class TestPlan(unittest.TestCase):
    def test_places(self):
        places = dict(EP.find_places(SHOTS, []))
        self.assertEqual(places[0], "inside_intro")
        self.assertEqual(places[1], "intro_to_main")
        self.assertEqual(places[4], "after_first_goal")      # after the celebration, not between goal and celebration
        self.assertEqual(places[5], "before_close_up")
        self.assertEqual(places[7], "after_other_goals")
        self.assertEqual(places[8], "main_to_outro")

    def run_plan(self, config, ask):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            (t / "timeline.json").write_text(json.dumps({"timeline": SHOTS}))
            (t / "effects.txt").write_text(config)
            return EP.plan(t / "timeline.json", t / "none.json", t / "effects.txt", t / "effects.json", ask=ask, seed=1)

    def test_fixed_brain_and_limits(self):
        cfg = ("intro_to_main = fixed scorched\nbefore_close_up = brain glare_3, glare_2\n"
               "after_first_goal = fixed glowburst_2\nmin_gap_seconds = 0\n")
        r = self.run_plan(cfg, lambda asks, shots, cat: ({asks[0][0]: "glare_2"}, "m"))
        self.assertEqual([(c["i"], c["effect"]) for c in r["cuts"]], [(1, "scorched"), (4, "glowburst_2"), (5, "glare_2")])
        r = self.run_plan(cfg + "max_per_video = 1\n", lambda *a: ({}, None))
        self.assertEqual([c["effect"] for c in r["cuts"]], ["scorched"])

    def test_brain_failure_falls_back_to_random(self):
        def boom(*a):
            raise RuntimeError("no key")
        r = self.run_plan("before_close_up = brain glare_3\n", boom)
        self.assertEqual([c["effect"] for c in r["cuts"]], ["glare_3"])
        self.assertTrue(any("brain pick failed" in w for w in r["warnings"]))


class TestRender(unittest.TestCase):
    def test_clip_with_effects_and_watermark_keeps_frames_and_black_bars(self):
        import watermark_overlay as WO
        from PIL import Image, ImageDraw
        spec = json.loads((ROOT / "config" / "master_rendering_template.json").read_text())["render_spec"]
        os.environ["LVG_RENDER_PRESET"] = "ultrafast"
        try:
            with tempfile.TemporaryDirectory() as td:
                t = Path(td)
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=3",
                                "-pix_fmt", "yuv420p", str(t / "a.mp4")], check=True)
                im = Image.new("RGB", (1220, 676), (0, 255, 0))
                ImageDraw.Draw(im).rectangle((400, 300, 820, 380), fill=(255, 255, 255))
                im.save(t / "wm.jpg", quality=92)
                wm = WO.prepare(str(t / "wm.jpg"), str(t / "wm.png"))
                wm["png"] = str(t / "wm.png")
                plain = RV.render_clip(0, shot(0, "main", "face", 1.0), 60, t / "a.mp4", False, spec, t, wm)
                fx = {"head": ("scorched", 12), "tail": ("glare_2", 12)}
                made = RV.render_clip(1, shot(0, "main", "face", 1.0), 60, t / "a.mp4", False, spec, t, wm, fx)

                def frames(p):
                    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                         capture_output=True, check=True).stdout
                    return np.frombuffer(raw, np.uint8).reshape(-1, 1080, 1920).astype(int)
                a, b = frames(plain), frames(made)
                self.assertEqual((len(a), len(b)), (60, 60))
                self.assertLess(np.abs(a[30] - b[30]).mean(), 1.5)          # a middle frame is the same picture
                self.assertGreater(np.abs(a[0] - b[0]).mean(), 20)          # the effect is there at the start
                self.assertLess(b[0][:58].mean(), 20)                       # the black bar stays black
        finally:
            os.environ.pop("LVG_RENDER_PRESET", None)


if __name__ == "__main__":
    unittest.main()
