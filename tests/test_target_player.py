"""
Workflow v2 (permanent; added 1 Dec 2026): only the target player's clips.
identify reads the player's shirt number, shirt name and kit (text and kit cues, never a face); labelling answers per window
whether its main player is the target; moments spread a confirmation; the planner removes other players' footage before the
brain sees the catalog, and a window outside the catalog cannot be planned, not even as 'unclassified'.
Run: python -m unittest tests.test_target_player
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import classify_shots as cs        # noqa: E402
import plan_report                 # noqa: E402
import script_planner as sp        # noqa: E402
import shot_events as se           # noqa: E402
import timeline_core as core       # noqa: E402

TEMPLATE = ROOT / "config" / "master_rendering_template.json"
SKILLS = {"close_skill", "semi_close", "duel_1v1", "run_making", "ball_receive_pass", "good_pass_chance"}
TARGET = {"player": "CRISTIANO RONALDO", "numbers": ["7"], "shirt_names": ["RONALDO"],
          "kits": {"s01": "yellow shirt, blue shorts (AL NASSR)"}}

# id, start, camera shot, type, replay, same_moment, target
SCENE = [
    ("00", 0, 0, "close_skill", False, False, "yes"),       # skill_1: number 7 visible
    ("01", 4, 4, "close_skill", True, True, "unsure"),      # its replay: no cue -> yes through the moment
    ("02", 10, 10, "goal", False, False, "no"),             # goal by number 9
    ("03", 14, 14, "celebration", False, True, "unsure"),   # that goal's celebration -> no through the moment
    ("04", 18, 18, "goal", True, False, "unsure"),          # its replay -> no
    ("05", 30, 30, "duel_1v1", False, False, "unsure"),     # nobody can tell
    ("06", 36, 36, "fans_crowd", False, False, "none"),
    ("07", 40, 40, "goal", False, False, "yes"),            # goal_2: his
    ("08", 44, 44, "celebration", False, True, "unsure"),   # -> yes
]


def rows():
    return [{"id": f"s01-{i}", "src": "s01", "s": float(s), "e": float(s) + 4.0, "shot_start": float(sh),
             "shot_end": float(sh) + 4.0, "motion": 5.0} for i, s, sh, *_ in SCENE]


def labels():
    return {f"s01-{i}": (typ, 4, {"view": "wide", "replay": rep, "same_prev": same, "moment": "", "target": tg})
            for i, _s, _sh, typ, rep, same, tg in SCENE}


class TestIdentify(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.mkdtemp()
        for k in ("WORK_DIR", "PIPE_DIR", "SRC_DIR"):
            os.environ.setdefault(k, d)
        sys.path.insert(0, str(ROOT / "autonomy"))
        import ai_director
        cls.ad = ai_director

    def test_prompt_asks_for_number_name_and_kit_and_never_a_face(self):
        p = self.ad.ID_PROMPT.format(n=12, fname="x")
        self.assertIn("NEVER guess a person from a face or body", p)
        for k in ('"shirt_number"', '"shirt_name"', '"kit"'):
            self.assertIn(k, p)

    def test_profile_takes_cues_only_from_the_named_player(self):
        detail = [{"src": "s01", "player": "CRISTIANO RONALDO", "club": "AL NASSR", "number": "7", "shirt_name": "RONALDO",
                   "kit": "yellow shirt, blue shorts"},
                  {"src": "s02", "player": "", "club": "AL NASSR", "number": "9", "shirt_name": "TALISCA", "kit": "white"},
                  {"src": "s03", "player": "CRISTIANO RONALDO", "club": "JUVENTUS", "number": "7", "shirt_name": "",
                   "kit": "black and white stripes"}]
        t = self.ad.target_profile("CRISTIANO RONALDO", "gemini", detail, {})
        self.assertEqual((t["numbers"], t["shirt_names"]), (["7"], ["RONALDO"]))
        self.assertEqual(t["kits"], {"s01": "yellow shirt, blue shorts (AL NASSR)", "s03": "black and white stripes (JUVENTUS)"})
        self.assertIsNone(self.ad.target_profile("HIGHLIGHTS", "neutral", detail, {}))
        self.assertEqual(self.ad.target_profile("CRISTIANO RONALDO", "o", detail, {"number": "#7"})["numbers"], ["7"])
        self.assertEqual([self.ad.clean_number(v) for v in ("7", "#10", "UNKNOWN", "100", None)], ["7", "10", "", "", ""])


class TestLabelling(unittest.TestCase):
    def test_prompt_has_the_target_block_only_when_known(self):
        p = cs.build_prompt(["s01-00"], ["goal"], TARGET, "s01")
        self.assertIn("TARGET PLAYER: CRISTIANO RONALDO (shirt name RONALDO, shirt number 7); his team's kit in this video: "
                      "yellow shirt, blue shorts (AL NASSR).", p)
        self.assertIn("Never decide from a face.", p)
        self.assertIn('"target":"yes|no|unsure|none"', p)
        self.assertTrue(p.endswith('["s01-00"]'))
        self.assertNotIn("TARGET PLAYER", cs.build_prompt(["s01-00"], ["goal"]))

    def test_answer_target_is_read_and_checked(self):
        text = json.dumps({"rows": [{"id": "a", "shot_type": "goal", "quality": 4, "target": "NO"},
                                    {"id": "b", "shot_type": "goal", "quality": 4, "target": "maybe"}]})
        got = cs.parse_answer(text, ["a", "b"], {"goal"})
        self.assertEqual(got["a"][2]["target"], "no")
        self.assertNotIn("target", got["b"][2])

    def test_moments_spread_a_confirmation_and_a_rejection(self):
        tmap = {}
        ev = se.assign(rows(), labels(), ["s01"], None, SKILLS, None, tmap)
        t = {k.split("-")[1]: v for k, v in tmap.items()}
        self.assertEqual(ev["s01-01"][0], ev["s01-00"][0])
        self.assertEqual((ev["s01-02"], ev["s01-03"]), (("other_goal_1", "live"), ("other_goal_1", "celebration")))
        self.assertEqual(ev["s01-07"], ("goal_1", "live"))      # his first goal keeps the number 1
        self.assertEqual((t["00"], t["01"]), ("yes", "yes"))
        self.assertEqual((t["02"], t["03"], t["04"]), ("no", "no", "no"))
        self.assertEqual((t["05"], t["06"]), ("unsure", "none"))
        self.assertEqual((t["07"], t["08"]), ("yes", "yes"))

    def test_run_marks_the_catalog_and_counts_seconds(self):
        d = Path(tempfile.mkdtemp())
        try:
            (d / "s01_rows.json").write_text(json.dumps(rows()))
            for k in range(0, len(SCENE), cs.PER_SHEET):
                (d / f"s01_sheet_{k // cs.PER_SHEET:02d}.jpg").write_bytes(b"x")
            by = {f"s01-{r[0]}": r for r in SCENE}
            prompts = []

            def ask(role, prompt, images=(), json_mode=False, timeout=0):
                if role != "vision":
                    return None, None
                prompts.append(prompt)
                ids = json.loads(prompt[prompt.rindex("["):])
                return json.dumps({"rows": [{"id": i, "shot_type": by[i][3], "quality": 4, "replay": by[i][4],
                                             "same_moment": by[i][5], "target": by[i][6]} for i in ids]}), "fake"
            segs, stats = cs.run(d, ["s01"], core.load_template(TEMPLATE), ask, min_quality=2, target=TARGET)
            self.assertIn("TARGET PLAYER: CRISTIANO RONALDO", prompts[0])
            tg = {round(g["start"]): g.get("target") for g in segs}
            self.assertEqual((tg[10], tg[14], tg[40], tg[44]), ("no", "no", "yes", "yes"))   # marked, removed by the planner
            self.assertEqual(stats["target"]["player"], "CRISTIANO RONALDO")
            self.assertEqual(stats["target"]["seconds"]["no"], 12.0)
            out = d / "identity.json"                      # main() finds identity.json next to --out
            out.write_text(json.dumps({"player": "X", "target": TARGET}))
            self.assertEqual(cs.load_target(str(out))["numbers"], ["7"])
            self.assertIsNone(cs.load_target(str(d / "missing.json")))
        finally:
            shutil.rmtree(d, ignore_errors=True)


def seg(a, b, typ, target, **kw):
    return {"source_video_file": "s01.mp4", "start": a, "end": b, "shot_type": typ, "quality": 4, "target": target, **kw}


class TestPlannerFilter(unittest.TestCase):
    def setUp(self):
        self.tpl = core.load_template(TEMPLATE)
        self.bud = {"intro": 10.0, "main": 40.0, "outro": 10.0}         # skill need = 0.5 x 40 x 1.5 = 30 s

    def test_other_players_and_unconfirmed_goals_are_removed(self):
        cat = [seg(0, 40, "close_skill", "yes"), seg(40, 50, "close_skill", "unsure"), seg(50, 54, "goal", "no"),
               seg(54, 58, "goal", "unsure"), seg(58, 62, "goal", "yes"), seg(62, 66, "celebration", "unsure"),
               seg(66, 70, "fans_crowd", "none"), seg(70, 74, "wide", "unsure"), seg(74, 78, "unclassified", "unsure")]
        out, rep = se.target_filter(cat, self.tpl, self.bud)
        kept = [(g["start"], g["shot_type"]) for g in out]
        self.assertEqual(kept, [(0, "close_skill"), (58, "goal"), (66, "fans_crowd"), (70, "wide")])
        self.assertEqual(rep["skills"], "strict")
        self.assertEqual((rep["other_players_s"], rep["unsure_removed_s"]), (4, 22))
        self.assertIn("TARGET PLAYER ONLY: removed 4s of other players", se.target_text(rep))

    def test_unconfirmed_skills_stay_when_confirmed_ones_are_too_few(self):
        cat = [seg(0, 10, "close_skill", "yes"), seg(10, 40, "duel_1v1", "unsure"), seg(40, 44, "duel_1v1", "no"),
               seg(44, 48, "face", "unsure")]
        out, rep = se.target_filter(cat, self.tpl, self.bud)
        self.assertEqual([(g["start"], g["shot_type"]) for g in out], [(0, "close_skill"), (10, "duel_1v1")])
        self.assertEqual(rep["skills"], "relaxed")
        self.assertIn("30s unconfirmed skill footage kept because only 10s", se.target_text(rep))

    def test_a_catalog_without_target_answers_is_unchanged(self):
        cat = [{"source_video_file": "s01.mp4", "start": 0, "end": 5, "shot_type": "goal", "quality": 4}]
        self.assertEqual(se.target_filter(cat, self.tpl, self.bud), (cat, None))

    def test_brain_sees_the_rule_and_the_target_column(self):
        cat = [seg(0, 40, "close_skill", "yes", event="skill_1", role="live", view="close", moment="step-over"),
               seg(58, 62, "goal", "yes", event="goal_1", role="live", view="wide")]
        c = {"template": self.tpl, "sources": {"s01.mp4": {"duration": 120.0, "fps": 60.0}}, "target_s": 60.0, "catalog": cat}
        _, user = sp.build_prompt(c)
        self.assertIn("TARGET PLAYER ONLY", user)
        self.assertIn("CATALOG (file|start|end|shot_type|quality|event|role|view|target|what happens)", user)
        self.assertIn("s01.mp4|0|40|close_skill|4|skill_1|live|close|yes|step-over", user)

    def test_planner_keeps_the_target_field(self):
        d = Path(tempfile.mkdtemp())
        try:
            p = d / "c.json"
            p.write_text(json.dumps([seg(0, 5, "goal", "yes"), seg(5, 9, "goal", "boss")]))
            c = {"template": self.tpl, "sources": {"s01.mp4": {"duration": 120.0, "fps": 60.0}}}
            cat = sp.load_catalog(str(p), c)
            self.assertEqual(cat[0]["target"], "yes")
            self.assertNotIn("target", cat[1])
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TestValidator(unittest.TestCase):
    def test_unclassified_cannot_escape_the_catalog_in_target_mode(self):
        tpl = core.load_template(TEMPLATE)
        shot = {"shot_id": "S001", "section": "main", "shot_type": "unclassified", "source_video_file": "s01.mp4",
                "trim_start": 80.0, "duration": 2.0, "speed_multiplier": 1.0, "transition": "hard_cut"}
        src = {"s01.mp4": {"duration": 120.0, "fps": 60.0}}
        with_target = {"template": tpl, "sources": src, "target_s": 2.0, "catalog": [seg(0, 40, "close_skill", "yes")]}
        errs, _ = core.validate({"timeline": [dict(shot)]}, with_target)
        self.assertTrue(any("outside the catalog (target player only)" in e for e in errs), errs)
        inside = dict(shot, trim_start=10.0)
        errs, _ = core.validate({"timeline": [inside]}, with_target)
        self.assertFalse(any("outside the catalog" in e for e in errs), errs)
        v1 = {"template": tpl, "sources": src, "target_s": 2.0,
              "catalog": [{k: v for k, v in seg(0, 40, "close_skill", "yes").items() if k != "target"}]}
        errs, _ = core.validate({"timeline": [dict(shot)]}, v1)
        self.assertFalse(any("outside the catalog" in e for e in errs), errs)


class TestReport(unittest.TestCase):
    def test_report_says_what_was_removed_or_that_the_player_is_unknown(self):
        tpl = core.load_template(TEMPLATE)
        cat = [seg(0, 40, "close_skill", "yes")]
        out, rep = se.target_filter(cat + [seg(40, 44, "goal", "no")], tpl, {"intro": 10.0, "main": 40.0, "outro": 10.0})
        c = {"template": tpl, "sources": {"s01.mp4": {"duration": 120.0, "fps": 60.0}}, "target_s": 60.0, "catalog": out,
             "target_report": rep}
        self.assertIn("TARGET PLAYER ONLY: removed 4s of other players", plan_report.text(plan_report.build(c, [], "x")))
        c2 = dict(c, catalog=[{k: v for k, v in g.items() if k != "target"} for g in out], target_report=None)
        self.assertIn("TARGET PLAYER: unknown", plan_report.text(plan_report.build(c2, [], "x")))


if __name__ == "__main__":
    unittest.main()
