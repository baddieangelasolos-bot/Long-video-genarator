"""
Run: python -m unittest tests.test_random_pick
The draw among equal clips (scripts/random_pick.py): only equal clips, goals move as a whole, a rule-breaking swap is undone.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import random_pick as rp  # noqa: E402


def seg(src, start, typ, q=5, event=None, role="live", target="yes"):
    g = {"source_video_file": src, "start": start, "end": start + 4.0, "shot_type": typ, "quality": q, "role": role,
         "target": target}
    return {**g, "event": event} if event else g


def shot(n, section, g):
    return {"shot_id": f"S{n:03d}", "section": section, "shot_type": g["shot_type"], "source_video_file": g["source_video_file"],
            "trim_start": g["start"] + 1.0, "duration": 2.0, "speed_multiplier": 1.0}


def no_rules(plan, ctx):
    return [], []


class Draw(unittest.TestCase):
    def test_only_equal_clips_are_drawn(self):
        cat = [seg("a", 0, "face", 5), seg("a", 10, "face", 4), seg("a", 20, "face", 3), seg("a", 30, "face", 5, target="unsure"),
               seg("a", 40, "wide", 5)]
        got = set()
        for seed in range(40):
            plan = {"timeline": [shot(1, "intro", cat[0])]}
            rp.apply(plan, {"catalog": cat}, seed=seed, check=no_rules)
            got.add(plan["timeline"][0]["trim_start"])
        self.assertEqual(got, {1.0, 11.0})        # the 4, not the 3, the unsure one or another type; place in the segment kept

    def test_candidates_are_named_by_section_and_scene(self):
        cat = [{**seg("a", 0, "bus_arrival"), "moment": "bus pulls in"}, seg("b", 0, "bus_arrival"),
               seg("c", 0, "player_exit_bus_or_tunnel")]
        plan = {"timeline": [shot(1, "intro", cat[0]), shot(2, "intro", cat[2])]}
        text = "\n".join(rp.apply(plan, {"catalog": cat}, seed=1, check=no_rules)["candidate_list"])
        self.assertIn("intro clip 1: intro bus coming scene (2 candidates)", text)
        self.assertIn("intro bus coming scene candidate 1: a 0.0-4.0 bus pulls in", text)
        self.assertIn("intro bus coming scene candidate 2: b 0.0-4.0", text)
        self.assertIn("intro clip 2: intro coming out of bus or tunnel clip: only one choice", text)

    def test_goal_moves_only_as_a_whole(self):
        cat = [seg("a", 0, "goal", event="goal_1"), seg("a", 5, "celebration", event="goal_1", role="celebration"),
               seg("b", 0, "goal", event="goal_2"), seg("b", 5, "celebration", event="goal_2", role="celebration"),
               seg("c", 0, "goal", event="goal_3")]                        # goal_3 has no celebration: not a choice
        got = set()
        for seed in range(30):
            plan = {"timeline": [shot(1, "main", cat[0]), shot(2, "main", cat[1])]}
            rp.apply(plan, {"catalog": cat}, seed=seed, check=no_rules)
            got.add(tuple(s["source_video_file"] for s in plan["timeline"]))
        self.assertEqual(got, {("a", "a"), ("b", "b")})

    def test_a_swap_that_breaks_a_rule_is_undone(self):
        cat = [seg("a", 0, "face"), seg("b", 0, "face")]

        def no_b(plan, ctx):
            return (["E-TEST: b"], []) if any(s["source_video_file"] == "b" for s in plan["timeline"]) else ([], [])

        for seed in range(20):
            plan = {"timeline": [shot(1, "outro", cat[0])]}
            report = rp.apply(plan, {"catalog": cat}, seed=seed, check=no_b)
            self.assertEqual((plan["timeline"][0]["source_video_file"], report["changed"]), ("a", 0))

    def test_no_clip_is_used_twice(self):
        cat = [seg("a", i * 10, "face") for i in range(3)]
        for seed in range(30):
            plan = {"timeline": [shot(1, "main", cat[0]), shot(2, "main", cat[1])]}
            rp.apply(plan, {"catalog": cat}, seed=seed, check=no_rules)
            self.assertEqual(len({s["trim_start"] for s in plan["timeline"]}), 2)


if __name__ == "__main__":
    unittest.main()
