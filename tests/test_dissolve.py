"""
Run: python -m unittest tests.test_dissolve
A source's own cross-dissolve must never end up inside a clip: the hard-cut detector cannot see it, so a clip could flash the next scene
for a few tenths of a second (the "glitch", 28 Dec 2026). Uses small synthetic videos, the real FFmpeg and the real pipeline scripts.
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
sys.path.insert(0, str(ROOT / "pipeline"))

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


if __name__ == "__main__":
    unittest.main()
