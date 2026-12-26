"""End screen: folder choice per player, clip choice, and a real FFmpeg join (music video + clip, outside the music time).
Run: python -m unittest tests.test_end_screen"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "autonomy"))
import end_screen as ES  # noqa: E402

FOLDERS = {k: [] for k in ("Ronaldo", "Neymar", "Messi", "Lamine Yamal", "Default or other player")}


def ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a], check=True)


class TestPick(unittest.TestCase):
    def test_four_players_and_default(self):
        for player, want in [("Lamine Yamal", "Lamine Yamal"), ("YAMAL", "Lamine Yamal"), ("Lionel Messi", "Messi"),
                             ("Cristiano Ronaldo", "Ronaldo"), ("Neymar Jr", "Neymar"), ("Neymar da Silva Santos Júnior", "Neymar"),
                             ("Kylian Mbappé", "Default or other player"), ("HIGHLIGHTS", "Default or other player"), ("", "Default or other player")]:
            self.assertEqual(ES.pick_folder(player, FOLDERS)[0], want, player)

    def test_no_default_folder_means_skip(self):
        f = {k: v for k, v in FOLDERS.items() if not k.startswith("Default")}
        self.assertIsNone(ES.pick_folder("Haaland", f)[0])
        self.assertEqual(ES.pick_folder("Messi", f)[0], "Messi")

    def test_newest_video_clip_only(self):
        files = [{"id": "a", "name": "old.mp4", "size": 5, "mime": "video/mp4", "modified": 1},
                 {"id": "b", "name": "new.mov", "size": 5, "mime": "video/quicktime", "modified": 9},
                 {"id": "c", "name": "notes.txt", "size": 5, "mime": "text/plain", "modified": 99},
                 {"id": "d", "name": "empty.mp4", "size": 0, "mime": "video/mp4", "modified": 100}]
        self.assertEqual(ES.pick_clip(files)["id"], "b")
        self.assertIsNone(ES.pick_clip([]))


class TestJoin(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        self.spec = json.load(open(ROOT / "config" / "master_rendering_template.json"))["render_spec"]
        self.spec["video"]["preset"] = "ultrafast"
        a = self.spec["audio"]
        ff("-f", "lavfi", "-i", "testsrc=size=1920x1080:rate=60:duration=3", "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
           "-c:v", "libx264", "-preset", "ultrafast", "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", "120", "-c:a", "aac",
           "-b:a", a["bitrate"], "-ar", str(a["sample_rate"]), "-ac", "2", "-movflags", "+faststart", str(self.t / "final.mp4"))

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, clip):
        final = str(self.t / "final.mp4")
        before = ES.probe(final)["dur"]
        res = ES.append_clip(final, clip, self.spec, str(self.t / "w"))
        after = ES.probe(final)
        self.assertEqual((after["w"], after["h"]), (1920, 1080))
        self.assertAlmostEqual(after["fps"], 60, places=1)
        self.assertTrue(after["audio"])
        self.assertAlmostEqual(after["dur"], before + res["end_screen_s"], delta=0.35)
        self.assertGreater(res["end_screen_s"], 1.5)
        self.assertAlmostEqual(res["music_video_s"], before, delta=0.05)     # the music-timed part is unchanged

    def test_clip_without_audio_and_other_size(self):
        c = str(self.t / "clip.mp4")
        ff("-f", "lavfi", "-i", "smptebars=size=640x360:rate=25:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", c)
        self.check(c)

    def test_clip_with_audio_and_vertical_size(self):
        c = str(self.t / "clip.mp4")
        ff("-f", "lavfi", "-i", "color=c=blue:size=720x1280:rate=30:duration=2", "-f", "lavfi", "-i", "sine=frequency=880:duration=2",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", c)
        self.check(c)

    def test_join_after_a_renderer_made_video_keeps_the_picture(self):
        """The renderer concatenates MPEG-TS segments, so its MP4 has a 1/90000 video time base. Before 26 Dec 2026 the end
        screen (1/15360) was stream-copied onto it: all its frames landed within a few milliseconds (sound only)."""
        ts = str(self.t / "seg.ts")
        ff("-f", "lavfi", "-i", "testsrc=size=1920x1080:rate=60:duration=3", "-c:v", "libx264", "-preset", "ultrafast",
           "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", "120", "-f", "mpegts", ts)
        final = str(self.t / "final.mp4")
        ff("-i", ts, "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
           "-c:a", "aac", "-ar", "44100", "-ac", "2", "-t", "3", "-movflags", "+faststart", final)
        self.assertEqual(ES.video_stream(final)["timescale"], 90000)
        c = str(self.t / "clip.mp4")
        ff("-f", "lavfi", "-i", "smptebars=size=1920x1080:rate=30:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", c)
        ES.append_clip(final, c, self.spec, str(self.t / "w"))
        v = ES.video_stream(final)
        self.assertAlmostEqual(v["dur"], 5.0, delta=0.1)          # the PICTURE, not only the file, is longer
        self.assertEqual(v["frames"], 300)

    def test_apply_with_listing_skips_cleanly(self):
        tpl = str(ROOT / "config" / "master_rendering_template.json")
        self.assertTrue(ES.apply(str(self.t / "final.mp4"), "Messi", tpl, str(self.t / "w"), {}).startswith("skipped"))
        self.assertTrue(ES.apply(str(self.t / "final.mp4"), "Messi", tpl, str(self.t / "w"), {"Messi": []}).startswith("skipped"))


if __name__ == "__main__":
    unittest.main()
