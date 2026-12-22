"""Bus / tunnel clips stay when Gemini is "unsure" about the target player (taken from v3-testing, 22 Dec 2026).
Run: python -m unittest tests.test_outro_tunnel"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shot_events as se              # noqa: E402
import timeline_core as core          # noqa: E402

TEMPLATE = ROOT / "config" / "master_rendering_template.json"


def seg(a, b, typ, target):
    return {"source_video_file": "s01.mp4", "start": a, "end": b, "shot_type": typ, "quality": 4, "target": target}


class TestArrivalClipsStay(unittest.TestCase):
    def test_unsure_bus_tunnel_and_dressing_room_clips_are_kept_but_other_players_are_not(self):
        tpl = core.load_template(TEMPLATE)
        cat = [seg(0, 40, "close_skill", "yes"),
               seg(40, 46, "player_exit_bus_or_tunnel", "unsure"), seg(46, 52, "tunnel_entry", "unsure"),
               seg(52, 56, "bus_arrival", "unsure"), seg(56, 60, "dressing_room", "unsure"),
               seg(60, 64, "player_exit_bus_or_tunnel", "no"), seg(64, 68, "tunnel_entry", "no"),
               seg(68, 72, "goal", "unsure"), seg(72, 76, "celebration", "unsure"), seg(76, 80, "player_portrait", "unsure")]
        out, rep = se.target_filter(cat, tpl, {"intro": 10.0, "main": 40.0, "outro": 10.0})
        kept = [(g["start"], g["shot_type"]) for g in out]
        self.assertEqual(kept, [(0, "close_skill"), (40, "player_exit_bus_or_tunnel"), (46, "tunnel_entry"),
                                (52, "bus_arrival"), (56, "dressing_room")])
        self.assertEqual((rep["other_players_s"], rep["unsure_removed_s"]), (8, 12))

    def test_confirm_types_no_longer_hold_the_arrival_types(self):
        for t in ("player_exit_bus_or_tunnel", "tunnel_entry", "bus_arrival", "dressing_room"):
            self.assertNotIn(t, se.CONFIRM_TYPES)
        for t in ("goal", "penalty_goal", "celebration", "face", "player_portrait", "unclassified"):
            self.assertIn(t, se.CONFIRM_TYPES)


if __name__ == "__main__":
    unittest.main()
