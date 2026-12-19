"""
v4 (testing, 18 Dec 2026). Run: python -m unittest tests.test_v4_testing
Two problems found in the video of run #58:
1. ghost frames: a cross-dissolve of the source footage ended up inside one clip (the cut detector only saw hard cuts);
2. a stutter: two neighbouring clips of the same camera shot with a small skip of time in between.
Gemini is not used; the dissolve tests render small test videos with the real FFmpeg and run the real pipeline scripts.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "pipeline"))
import classify_shots as cs        # noqa: E402
import comp_rules                  # noqa: E402
import plan_repair as pr           # noqa: E402
import script_planner as sp        # noqa: E402
import shot_events as se           # noqa: E402
import timeline_core as core       # noqa: E402

TEMPLATE = ROOT / "config" / "master_rendering_template.json"
FFMPEG = shutil.which("ffmpeg")
W, H = 96, 54


def textured(seed):
    return np.random.RandomState(seed).rand(H, W).astype(np.float32) * 255


def sequence():
    """30 fps: scene A (60 frames), 12-frame linear dissolve A to B, scene B (60), hard cut to scene C (60)."""
    A, B, C = textured(1), textured(2), textured(3)
    rng = np.random.RandomState(9)
    noisy = lambda f: np.clip(f + rng.randn(H, W) * 1.0, 0, 255).astype(np.float32)
    fr = [noisy(A) for _ in range(60)]
    fr += [noisy((1 - (k + 1) / 13) * A + ((k + 1) / 13) * B) for k in range(12)]
    fr += [noisy(B) for _ in range(60)] + [noisy(C) for _ in range(60)]
    return fr


def metrics(frames, fps=30.0):
    import fullscan
    K = fullscan.gradual_k(fps)
    g = fullscan.Gradual(K)
    dk, res = zip(*[g.push(f) for f in frames])
    return np.array(dk), np.array(res), K


class TestDissolveDetector(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("LVG_SRC_DIR", tempfile.mkdtemp())
        sys.argv = ["x"]

    def test_a_cross_dissolve_is_found_and_a_hard_cut_is_not(self):
        import cutq
        dk, res, K = metrics(sequence())
        spans = cutq.find_dissolves(dk, res, K, 30.0)
        self.assertEqual(len(spans), 1, spans)
        s, e = spans[0]
        self.assertLessEqual(s, 2.0)                 # the dissolve runs from 2.0 s to 2.4 s: the zone covers it completely
        self.assertGreaterEqual(e, 2.4)
        self.assertLess(e, 3.6)                      # and stays near it (the hard cut at 4.4 s is not part of it)

    def test_fast_motion_and_still_footage_are_not_dissolves(self):
        import cutq
        base = textured(5)
        pan = [np.roll(base, 5 * i, axis=1) for i in range(90)]             # a fast pan of a detailed picture
        still = [textured(6)] * 90
        for frames in (pan, still):
            dk, res, K = metrics(frames)
            self.assertEqual(cutq.find_dissolves(dk, res, K, 30.0), [])

    def test_a_fade_to_black_is_found_too(self):
        import cutq
        A = textured(7)
        fr = [A] * 60 + [A * (1 - (k + 1) / 13) for k in range(12)] + [np.zeros((H, W), np.float32)] * 60
        dk, res, K = metrics(fr)
        self.assertEqual(len(cutq.find_dissolves(dk, res, K, 30.0)), 1)


@unittest.skipUnless(FFMPEG, "needs ffmpeg")
class TestDissolveInTheRealPipeline(unittest.TestCase):
    """A real test video: 5 s scene 1, 0.5 s cross-dissolve, scene 2, hard cut, scene 3. The scan must see the dissolve and the rows must
    keep clear of it, so no clip window can contain the blend."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.src, cls.out = cls.tmp / "src", cls.tmp / "shots"
        cls.src.mkdir()
        cls.out.mkdir()
        cmd = [FFMPEG, "-v", "error", "-y",
               "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=30:duration=6",
               "-f", "lavfi", "-i", "rgbtestsrc=size=320x180:rate=30:duration=6",
               "-f", "lavfi", "-i", "mandelbrot=size=320x180:rate=30,trim=duration=6,setpts=PTS-STARTPTS",
               "-filter_complex", "[0:v][1:v]xfade=transition=fade:duration=0.5:offset=5[x];[x][2:v]concat=n=2:v=1:a=0,format=yuv420p[v]",
               "-map", "[v]", "-t", "17", "-pix_fmt", "yuv420p", str(cls.src / "s01.mp4")]
        subprocess.run(cmd, check=True, timeout=120)
        env = dict(os.environ, LVG_SRC_DIR=str(cls.src), LVG_SHOTS_DIR=str(cls.out), ROWS_ONLY="1")
        subprocess.run([sys.executable, str(ROOT / "pipeline" / "fullscan.py"), "s01"], check=True, env=env, cwd=ROOT / "pipeline", timeout=120,
                       capture_output=True)
        cls.env = env
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(cls.src / "s01.mp4")],
                                   capture_output=True, text=True).stdout)
        cls.dur = dur
        cls.shots_proc = subprocess.run([sys.executable, str(ROOT / "pipeline" / "shots.py"), "s01", "30", str(dur), "1.2"], check=True, env=env,
                                 cwd=ROOT / "pipeline", capture_output=True, text=True, timeout=120)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_the_scan_writes_the_gradual_data(self):
        self.assertTrue((self.src / "gradual_s01.npz").exists())
        self.assertTrue((self.src / "full_s01.npy").exists())

    def test_the_dissolve_is_a_zone_and_the_rows_keep_clear_of_it(self):
        os.environ["LVG_SRC_DIR"] = str(self.src)
        import importlib, cutq
        importlib.reload(cutq)
        zones = cutq.dissolves("s01", 0, self.dur, 30.0)
        near = [z for z in zones if z[0] < 5.5 and z[1] > 5.0]
        self.assertTrue(near, zones)
        zs, ze = near[0]
        rows = json.loads((self.out / "s01_rows.json").read_text())
        self.assertTrue(rows)
        for r in rows:
            self.assertFalse(r["s"] < ze and r["e"] > zs, f"row {r['id']} {r['s']}-{r['e']} touches the dissolve zone {zs}-{ze}")
        self.assertIn("dissolve zone", self.shots_proc.stdout)
        # footage on both sides of the dissolve is still used, as two different shots
        before = [r for r in rows if r["e"] <= zs]
        after = [r for r in rows if r["s"] >= ze and r["e"] <= 11.0]
        self.assertTrue(before and after)
        self.assertNotEqual(before[0]["shot_start"], after[0]["shot_start"])


def seg(a, b, typ, shot, file="s01.mp4"):
    return {"source_video_file": file, "start": a, "end": b, "shot_type": typ, "quality": 4, "shot": shot}


def shot(i, typ, a, d, section="main", file="s01.mp4", speed=1.0):
    return {"shot_id": f"S{i:03d}", "section": section, "shot_type": typ, "source_video_file": file, "trim_start": a, "duration": d,
            "speed_multiplier": speed, "transition": "hard_cut"}


class TestStutterRepair(unittest.TestCase):
    CAT = [seg(0, 30, "wide", 0.0), seg(40, 60, "wide", 40.0), seg(0, 30, "duel_1v1", 0.0, "s02.mp4")]

    def run_repair(self, shots, cat=None):
        notes: list[str] = []
        n = pr.join_same_shot_stutters(shots, {"catalog": cat if cat is not None else self.CAT}, notes)
        return n, notes

    def test_a_small_skip_inside_one_camera_shot_becomes_continuous(self):
        a, b = shot(1, "wide", 5.0, 2.0), shot(2, "wide", 7.6, 2.0)          # skips 0.6 s
        n, notes = self.run_repair([a, b])
        self.assertEqual(n, 1)
        self.assertAlmostEqual(b["trim_start"], 7.02, places=3)               # continues the first clip (0.02 s margin)
        self.assertEqual(b["duration"], 2.0)
        self.assertTrue(any("stutter" in x for x in notes))

    def test_continuous_clear_cuts_other_shots_and_other_sources_stay(self):
        for second in (shot(2, "wide", 7.1, 2.0),        # 0.1 s: already continuous
                       shot(2, "wide", 11.0, 2.0),       # 4 s: a deliberate cut
                       shot(2, "wide", 7.6, 2.0, file="s02.mp4"),    # another source
                       ):
            a, b = shot(1, "wide", 5.0, 2.0), second
            before = b["trim_start"]
            n, _ = self.run_repair([a, b])
            self.assertEqual((n, b["trim_start"]), (0, before))
        a, b = shot(1, "wide", 25.0, 2.0), shot(2, "wide", 41.0, 2.0)         # two different camera shots
        self.assertEqual(self.run_repair([a, b])[0], 0)

    def test_nothing_is_done_without_shot_ids_or_when_the_move_would_reuse_footage(self):
        a, b = shot(1, "wide", 5.0, 2.0), shot(2, "wide", 7.6, 2.0)
        old = [{k: v for k, v in g.items() if k != "shot"} for g in self.CAT]
        self.assertEqual(self.run_repair([a, b], old)[0], 0)
        blocker = shot(3, "wide", 7.3, 1.0, section="outro")                   # another clip already uses 7.3 to 8.3
        a, b = shot(1, "wide", 5.0, 2.0), shot(2, "wide", 7.6, 2.0)
        self.assertEqual(self.run_repair([a, b, blocker])[0], 0)

    def test_speed_is_respected(self):
        a, b = shot(1, "wide", 5.0, 2.0, speed=1.5), shot(2, "wide", 8.5, 2.0)    # a uses 3.0 s of source: ends at 8.0, skip 0.5 s
        self.assertEqual(self.run_repair([a, b])[0], 1)
        self.assertAlmostEqual(b["trim_start"], 8.02, places=3)

    def test_validation_warns_but_never_rejects(self):
        tpl = core.load_template(TEMPLATE)
        ctx = {"template": tpl, "catalog": self.CAT, "dups": []}
        shots = [shot(1, "wide", 5.0, 2.0), shot(2, "wide", 7.6, 2.0)]
        errs, warns = comp_rules.check(shots, ctx, strict=True)
        self.assertTrue(any(w.startswith("W-STUTTER S002") for w in warns), warns)
        self.assertFalse([e for e in errs if "STUTTER" in e])
        shots[1]["trim_start"] = 7.02
        self.assertFalse([w for w in comp_rules.check(shots, ctx, strict=True)[1] if "STUTTER" in w])


class TestCatalogCarriesTheCameraShot(unittest.TestCase):
    def test_merge_rows_keeps_the_shot_id_and_the_planner_loads_it(self):
        rows = [{"id": "s01-00", "src": "s01", "s": 0.1, "e": 4.0, "shot_start": 0.0, "shot_end": 8.0},
                {"id": "s01-01", "src": "s01", "s": 4.0, "e": 7.9, "shot_start": 0.0, "shot_end": 8.0},
                {"id": "s01-02", "src": "s01", "s": 8.1, "e": 12.0, "shot_start": 8.0, "shot_end": 12.0}]
        labels = {r["id"]: ("wide", 4, {}) for r in rows}
        segs = cs.merge_rows(rows, labels, 2)
        self.assertEqual([g["shot"] for g in segs], [0.0, 8.0])                 # rows of one camera shot merge, the next shot differs
        tpl = core.load_template(TEMPLATE)
        ctx = {"template": tpl, "sources": {"s01.mp4": {"duration": 20.0, "fps": 60.0}}}
        p = Path(tempfile.mkdtemp()) / "c.json"
        p.write_text(json.dumps(segs + [dict(segs[0], shot="x")]))
        cat = sp.load_catalog(str(p), ctx)
        self.assertEqual([g.get("shot") for g in cat], [0.0, 8.0, None])         # a bad value is left out


if __name__ == "__main__":
    unittest.main()
