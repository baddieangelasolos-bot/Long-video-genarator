"""The read-only report on the finished video. Run: python -m unittest tests.test_render_report"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "autonomy"))
import render_report as RR  # noqa: E402


def make(path, parts, sound_s):
    """parts: (lavfi source, seconds)."""
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for src, secs in parts:
        cmd += ["-f", "lavfi", "-t", str(secs), "-i", f"{src}{'=' if '=' not in src else ':'}size=640x360:rate=30"]
    cmd += ["-f", "lavfi", "-t", str(sound_s), "-i", "sine=frequency=300",
            "-filter_complex", "".join(f"[{i}:v]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=0[v]",
            "-map", "[v]", "-map", f"{len(parts)}:a", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)]
    subprocess.run(cmd, check=True)


class TestReport(unittest.TestCase):
    def test_finds_black_short_shot_and_missing_picture_without_touching_the_video(self):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            v = t / "bad.mp4"
            make(v, [("testsrc2", 2), ("color=c=red", 0.1), ("testsrc2", 2), ("color=c=black", 2), ("testsrc", 1)], 9)
            before = v.read_bytes()
            r = RR.check(str(v), 7.1, str(t / "out"))
            self.assertEqual(v.read_bytes(), before)
            text = " ".join(r["warnings"])
            self.assertIn("black picture", text)
            self.assertIn("shorter than the sound", text)
            self.assertTrue((t / "out" / "render_report.json").exists())
            try:
                import scenedetect  # noqa: F401
            except ImportError:
                return
            self.assertEqual(len(r["very_short_shots_at"]), 1, r)
            self.assertAlmostEqual(r["very_short_shots_at"][0], 2.0, delta=0.05)

    def test_a_good_video_has_no_warnings(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "good.mp4"
            make(v, [("testsrc2", 4)], 4)
            r = RR.check(str(v), 4, td)
            self.assertEqual(r["warnings"], [], r)
            if shutil.which("mediainfo"):
                self.assertIn("AVC", (Path(td) / "mediainfo.txt").read_text())


if __name__ == "__main__":
    unittest.main()
