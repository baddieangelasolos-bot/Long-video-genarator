"""
Run: python -m unittest tests.test_drive_name
The Drive name: "player + song", the branch name added for any branch but main.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "autonomy"))
from drive_export import drive_title  # noqa: E402


class Title(unittest.TestCase):
    def test_player_and_song(self):
        self.assertEqual(drive_title("lamine yamal", "Blinding Lights.mp3", "main"), ("Lamine Yamal + Blinding Lights", ""))
        self.assertEqual(drive_title("HIGHLIGHTS", "Mr. Brightside", ""), ("Highlights + Mr. Brightside", ""))

    def test_branch_and_unsafe_characters(self):
        self.assertEqual(drive_title("Neymar Jr", "a/b\\c.m4a", "v5-testing"), ("Neymar Jr + a b c", "v5-testing"))


if __name__ == "__main__":
    unittest.main()
