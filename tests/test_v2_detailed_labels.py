"""
Workflow v2 (permanent; added 29 Nov 2026): detailed labelling.
Every labelled window gets a view, a replay flag and a short description, and the windows are grouped into numbered
moments (goal_1 with its live shot, replays, reactions and own celebration; skill_1; chance_1 ...). The brain sees them.
Run: python -m unittest tests.test_v2_detailed_labels
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import classify_shots as cs        # noqa: E402
import comp_rules                  # noqa: E402
import plan_report                 # noqa: E402
import script_planner as sp        # noqa: E402
import shot_events as se           # noqa: E402
import timeline_core as core       # noqa: E402

TEMPLATE = ROOT / "config" / "master_rendering_template.json"
SKILLS = {"close_skill", "semi_close", "duel_1v1", "run_making", "ball_receive_pass", "good_pass_chance"}

# id, start, camera shot, type, view, replay, same_moment, what happens.  Sheet 0 = rows 0-7, sheet 1 = rows 8-11.
SCENE = [
    ("00", 0, 0, "close_skill", "close", False, False, "step-over past the full back"),
    ("01", 4, 0, "close_skill", "close", False, True, "step-over continues"),
    ("02", 10, 10, "wide", "wide", False, False, "build-up across midfield"),
    ("03", 14, 14, "goal", "wide", False, False, "curler into the top corner"),
    ("04", 18, 18, "celebration", "medium", False, True, "runs to the corner flag"),
    ("05", 22, 22, "face", "close", False, True, "shouts at the crowd"),
    ("06", 26, 26, "fans_crowd", "wide", False, False, "fans jumping"),
    ("07", 30, 30, "goal", "close", True, False, "replay of the curler"),
    ("08", 34, 34, "goal", "wide", True, True, "replay from behind the goal"),
    ("09", 40, 40, "duel_1v1", "medium", False, False, "beats his man on the left"),
    ("10", 44, 44, "goal", "wide", False, False, "tap-in at the near post"),
    ("11", 48, 48, "celebration", "medium", False, True, "team hug"),
]


def rows_for(src="s01"):
    return [{"id": f"{src}-{i}", "src": src, "s": float(s) + 0.1, "e": float(s) + 4.1, "shot_start": float(sh),
             "shot_end": float(sh) + 4.0, "motion": 5.0} for i, s, sh, *_ in SCENE]


def answer_rows(ids):
    by = {f"s01-{r[0]}": r for r in SCENE}
    out = []
    for i in ids:
        r = by.get(i) or by[f"s01-{i.split('-')[1]}"]
        out.append({"id": i, "shot_type": r[3], "quality": 4, "view": r[4], "replay": r[5], "same_moment": r[6], "moment": r[7]})
    return {"rows": out}


def labels_for(src="s01"):
    lab = {}
    for i, _s, _sh, typ, view, rep, same, what in SCENE:
        lab[f"{src}-{i}"] = (typ, 4, {"view": view, "replay": rep, "same_prev": same, "moment": what})
    return lab


class TestParse(unittest.TestCase):
    def test_v2_fields_are_read_and_checked(self):
        ids = ["s01-00", "s01-01"]
        text = json.dumps({"rows": [
            {"id": "s01-00", "shot_type": "goal", "quality": 5, "view": "WIDE", "replay": "true", "same_moment": True,
             "moment": "header | from a corner\nnear post"},
            {"id": "s01-01", "shot_type": "celebration", "quality": 4, "view": "drone", "replay": False, "same_moment": "yes"}]})
        got = cs.parse_answer(text, ids, {"goal", "celebration"})
        typ, q, info = got["s01-00"]
        self.assertEqual((typ, q, info["view"], info["replay"]), ("goal", 5, "wide", True))
        self.assertFalse(info["same_prev"])                       # the top row of a sheet has no row above it
        self.assertEqual(info["moment"], "header / from a corner near post")
        self.assertIsNone(got["s01-01"][2]["view"])                # unknown view left out
        self.assertTrue(got["s01-01"][2]["same_prev"])

    def test_old_style_answer_still_works(self):
        got = cs.parse_answer(json.dumps({"rows": [{"id": "a", "shot_type": "wide", "quality": 3}]}), ["a"], {"wide"})
        self.assertEqual(got["a"][:2], ("wide", 3))
        self.assertEqual(got["a"][2], {"view": None, "replay": False, "same_prev": False, "moment": ""})

    def test_prompt_keeps_replays_and_asks_for_detail(self):
        p = cs.build_prompt(["s01-00"], ["goal", "celebration"])
        self.assertNotIn("replays or graphics", p)
        for word in ("view", "replay", "same_moment", "moment"):
            self.assertIn(word, p)
        self.assertTrue(p.endswith('["s01-00"]'))                  # ids stay last (the labelling tests read them from there)


class TestGrouping(unittest.TestCase):
    def test_rules_link_replays_reactions_and_celebration_to_their_goal(self):
        ev = se.assign(rows_for(), labels_for(), ["s01"], None, SKILLS)
        name = {k.split("-")[1]: v for k, v in ev.items()}
        self.assertEqual(name["00"], ("skill_1", "live"))
        self.assertEqual(name["01"], ("skill_1", "live"))          # same camera shot
        self.assertEqual(name["02"], ("play_1", "live"))
        self.assertEqual(name["03"], ("goal_1", "live"))
        self.assertEqual(name["04"], ("goal_1", "celebration"))
        self.assertEqual(name["05"], ("goal_1", "reaction"))
        self.assertEqual(name["06"], ("fans_crowd_1", "live"))
        self.assertEqual(name["07"], ("goal_1", "replay"))         # after the fans shot, still goal 1
        self.assertEqual(name["08"], ("goal_1", "replay"))         # across the sheet boundary
        self.assertEqual(name["09"], ("skill_2", "live"))
        self.assertEqual(name["10"], ("goal_2", "live"))
        self.assertEqual(name["11"], ("goal_2", "celebration"))

    def test_gemini_groups_are_used_and_numbers_run_across_sources(self):
        rows = rows_for("s01") + rows_for("s02")
        lab = {**labels_for("s01"), **labels_for("s02")}
        prompts = []

        def ask(role, prompt, images=(), json_mode=False, timeout=0):
            prompts.append((role, prompt))
            src = "s02" if "s02.mp4" in prompt else "s01"
            g = [["00", "01"], ["02"], ["03", "04", "05", "07", "08"], ["06"], ["09"], ["10", "11"]]
            return json.dumps({"moments": [[f"{src}-{i}" for i in x] for x in g]}), "fake"
        stats = {}
        ev = se.assign(rows, lab, ["s01", "s02"], ask, SKILLS, stats)
        self.assertEqual([r for r, _ in prompts], ["json", "json"])
        self.assertIn("curler into the top corner", prompts[0][1])
        self.assertEqual(ev["s02-03"], ("goal_3", "live"))
        self.assertEqual(ev["s02-11"], ("goal_4", "celebration"))
        self.assertEqual(stats["event_grouping"], {"gemini": 2, "rules": 0})
        self.assertEqual(stats["events"]["goal"], 4)

    def test_bad_gemini_answers_fall_back_to_the_rules(self):
        expected = se.assign(rows_for(), labels_for(), ["s01"], None, SKILLS)
        for ask in (lambda *a, **k: ("not json", "x"), lambda *a, **k: (None, None),
                    lambda *a, **k: (json.dumps({"moments": [["s01-00"], ["zzz"]]}), "x")):
            stats = {}
            self.assertEqual(se.assign(rows_for(), labels_for(), ["s01"], ask, SKILLS, stats), expected)
            self.assertEqual(stats["event_grouping"], {"gemini": 0, "rules": 1})

        def boom(*a, **k):
            raise RuntimeError("down")
        self.assertEqual(se.assign(rows_for(), labels_for(), ["s01"], boom, SKILLS), expected)

    def test_a_group_spanning_minutes_is_not_trusted(self):
        rows = rows_for()
        rows[-1].update(s=400.0, e=404.1, shot_start=400.0)
        text = json.dumps({"moments": [[r["id"] for r in rows]]})
        self.assertEqual(se.parse_groups(text, rows), [])


class TestCatalog(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        (self.d / "s01_rows.json").write_text(json.dumps(rows_for()))
        for k in range(0, len(SCENE), cs.PER_SHEET):
            (self.d / f"s01_sheet_{k // cs.PER_SHEET:02d}.jpg").write_bytes(b"x")
        self.tpl = core.load_template(TEMPLATE)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _run(self):
        def ask(role, prompt, images=(), json_mode=False, timeout=0):
            if role == "vision":
                return json.dumps(answer_rows(json.loads(prompt[prompt.rindex("["):]))), "fake"
            return None, None                                         # grouping by the rules
        return cs.run(self.d, ["s01"], self.tpl, ask, min_quality=2)

    def test_catalog_carries_events_roles_views_and_keeps_replays(self):
        segs, stats = self._run()
        by_start = {round(g["start"]): g for g in segs}
        self.assertEqual((by_start[14]["event"], by_start[14]["role"], by_start[14]["view"]), ("goal_1", "live", "wide"))
        self.assertEqual((by_start[18]["event"], by_start[18]["role"]), ("goal_1", "celebration"))
        self.assertEqual((by_start[30]["event"], by_start[30]["role"], by_start[30]["view"]), ("goal_1", "replay", "close"))
        self.assertEqual(by_start[44]["event"], "goal_2")
        self.assertEqual(by_start[0]["end"], 8.1)                    # one camera shot, one event: still merged
        self.assertEqual(by_start[14]["moment"], "curler into the top corner")
        self.assertEqual(stats["events"]["goal"], 2)

    def test_planner_reads_the_detail_and_shows_it_to_the_brain(self):
        segs, _ = self._run()
        segs.append({"source_video_file": "s01.mp4", "start": 60.0, "end": 64.0, "shot_type": "wide", "quality": 3,
                     "event": "x; DROP", "role": "boss", "view": "drone", "moment": "a|b"})
        p = self.d / "cat.json"
        p.write_text(json.dumps(segs))
        c = {"template": self.tpl, "sources": {"s01.mp4": {"duration": 120.0, "fps": 60.0}}, "target_s": 60.0, "catalog": []}
        cat = sp.load_catalog(str(p), c)
        odd = cat[-1]
        self.assertNotIn("event", odd)
        self.assertNotIn("role", odd)
        self.assertNotIn("view", odd)
        self.assertEqual(odd["moment"], "a/b")
        c["catalog"] = cat
        _, user = sp.build_prompt(c)
        self.assertIn("EVENTS (v2 detailed labelling)", user)
        self.assertIn("EVENT RULES", user)
        self.assertIn("goal_1 (s01.mp4): live wide goal 14.1-18.1 | celebration medium celebration 18.1-22.1", user)
        self.assertIn("s01.mp4|30.1|34.1|goal|4|goal_1|replay|close|replay of the curler", user)
        c["catalog"] = [{k: v for k, v in g.items() if k in ("source_video_file", "start", "end", "shot_type", "quality")}
                        for g in cat]
        _, user = sp.build_prompt(c)                                # a v1 catalog keeps the v1 prompt
        self.assertNotIn("EVENTS (v2", user)
        self.assertIn("CATALOG (file|start|end|shot_type|quality).", user)

    def test_warnings_for_wrong_celebration_and_same_view_twice_never_errors(self):
        segs, _ = self._run()
        c = {"template": self.tpl, "catalog": segs, "dups": []}

        def shot(i, typ, a, d=2.0):
            return {"shot_id": f"S{i:03d}", "section": "main", "shot_type": typ, "source_video_file": "s01.mp4",
                    "trim_start": a, "duration": d, "speed_multiplier": 1.0}
        good = [shot(1, "goal", 14.5), shot(2, "goal", 30.5), shot(3, "celebration", 18.5)]
        errs, warns = comp_rules.check(good, c, strict=False)
        self.assertFalse([w for w in warns if w.startswith("W-EVENT")])
        bad = [shot(1, "goal", 44.5), shot(2, "celebration", 18.5), shot(3, "goal", 14.5), shot(4, "goal", 34.5)]
        errs, warns = comp_rules.check(bad, c, strict=False)
        self.assertFalse([e for e in errs if "EVENT" in e])
        self.assertTrue(any("W-EVENT S002: celebration of goal_1 follows goal_2" in w for w in warns), warns)
        self.assertTrue(any("W-EVENT S004: goal_1 is shown twice from the wide view" in w for w in warns), warns)

    def test_report_lists_moments_and_the_version(self):
        segs, stats = self._run()
        c = {"template": self.tpl, "sources": {"s01.mp4": {"duration": 120.0, "fps": 60.0}}, "target_s": 60.0, "catalog": segs}
        tl = [{"shot_id": "S001", "section": "main", "shot_type": "goal", "source_video_file": "s01.mp4",
               "trim_start": 14.5, "duration": 2.0, "speed_multiplier": 1.0, "transition": "hard_cut"}]
        txt = plan_report.text(plan_report.build(c, tl, "gemini:x"), stats)
        self.assertIn("MOMENTS FOUND: ", txt)
        self.assertIn("goal x2", txt)
        self.assertIn("  goal_1 (s01.mp4): live wide goal", txt)
        self.assertIn("GOALS/CHANCES USED: goal_1: live wide", txt)
        self.assertTrue(txt.rstrip().endswith(plan_report.WORKFLOW_VERSION))


if __name__ == "__main__":
    unittest.main()
