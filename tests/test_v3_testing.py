"""
v3 (testing, 14 Dec 2026). Run: python -m unittest tests.test_v3_testing
1. bus / tunnel clips are no longer dropped only because Gemini could not read a name or number ("unsure");
2. gemini-4-hydrogen is kept for the brain and the Mechanic: identify, style, labelling and grouping never use it;
3. the brain's rate limiter: per-minute pacing, per-run budget, long waits skip the model, the config file is complete.
Gemini is mocked everywhere.
"""
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rate_limiter as rl             # noqa: E402
import script_planner as sp           # noqa: E402
import shot_events as se              # noqa: E402
import timeline_core as core          # noqa: E402
import test_pipeline as tp            # noqa: E402  (fixtures only: ctx(), good_plan(), FakeClient)

TEMPLATE = ROOT / "config" / "master_rendering_template.json"
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


def setUpModule():
    tp.setUpModule()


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
        self.assertEqual((rep["other_players_s"], rep["unsure_removed_s"]), (8, 12))     # goals, celebrations, portraits still need a yes

    def test_confirm_types_no_longer_hold_the_arrival_types(self):
        for t in ("player_exit_bus_or_tunnel", "tunnel_entry", "bus_arrival", "dressing_room"):
            self.assertNotIn(t, se.CONFIRM_TYPES)
        for t in ("goal", "penalty_goal", "celebration", "face", "player_portrait", "unclassified"):
            self.assertIn(t, se.CONFIRM_TYPES)


class TestHydrogenReserved(unittest.TestCase):
    def setUp(self):
        import gemini_router
        self.g = gemini_router
        self.ids = ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-pro", "gemma-4-31b-it"]

    def test_labelling_identify_grouping_never_get_hydrogen(self):
        for role in ("vision", "json"):
            tiers = self.g.rank(self.ids, role)
            self.assertNotIn("gemini-4-hydrogen", tiers, role)
            self.assertEqual(tiers[:3], ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"], role)   # the rest keeps its order

    def test_the_mechanic_still_gets_hydrogen_first(self):
        self.assertEqual(self.g.PRIMARY_ROLES, {"reason"})
        self.assertEqual(self.g.rank(self.ids, "reason")[0], "gemini-4-hydrogen")

    def test_the_brain_chain_still_starts_with_hydrogen(self):
        self.assertEqual(sp.MODEL_FALLBACK_CHAIN[:2], ["gemini-4-hydrogen", "gemini-3.8-flash"])


class FakeTime:
    def __init__(self):
        self.t = 1000.0
        self.slept = []

    def clock(self):
        return self.t

    def sleep(self, s):
        self.slept.append(s)
        self.t += s


class TestLimiter(unittest.TestCase):
    def make(self, **models):
        ft = FakeTime()
        return rl.RateLimiter({"rpm": 3, "tpm": None, "rpd": 20, "run_max": 50}, models, clock=ft.clock, sleep=ft.sleep), ft

    def test_per_minute_pacing_uses_80_percent_and_waits_for_the_window(self):
        lim, ft = self.make(m={"rpm": 5, "tpm": None, "run_max": 50})        # 80 % of 5 = 4 calls per 60 s
        for _ in range(4):
            self.assertEqual(lim.acquire("m"), (True, 0.0, ""))
        ok, waited, _ = lim.acquire("m")                                      # the 5th call must wait for the first to leave the window
        self.assertTrue(ok)
        self.assertAlmostEqual(waited, 60.5, places=1)
        self.assertEqual(len(ft.slept), 1)

    def test_tokens_per_minute(self):
        lim, ft = self.make(m={"rpm": 100, "tpm": 100000, "run_max": 50})    # 80 000 usable
        self.assertTrue(lim.acquire("m", 50000)[0])
        self.assertEqual(lim.wait_needed("m", 20000), 0.0)
        self.assertGreater(lim.wait_needed("m", 40000), 0.0)                  # 50k + 40k > 80k
        self.assertEqual(lim.wait_needed("m", 90000), 0.0)                    # above the limit on its own: cannot fit, not enforced

    def test_run_budget_protects_the_daily_quota(self):
        lim, _ = self.make(m={"rpm": 100, "tpm": None, "rpd": 20, "run_max": 2})
        self.assertTrue(lim.acquire("m")[0])
        self.assertTrue(lim.acquire("m")[0])
        ok, _, why = lim.acquire("m")
        self.assertFalse(ok)
        self.assertTrue(why.startswith("run budget"), why)
        self.assertEqual(lim.summary()["calls"], {"m": 2})

    def test_a_long_wait_skips_the_model(self):
        lim, ft = self.make(m={"rpm": 1, "tpm": None, "run_max": 50})
        self.assertTrue(lim.acquire("m")[0])                                  # 80 % of 1 = 1 call per minute
        ok, waited, why = lim.acquire("m", max_wait_s=10.0)
        self.assertFalse(ok)
        self.assertGreater(waited, 10.0)
        self.assertTrue(why.startswith("would wait"), why)
        self.assertEqual(ft.slept, [])

    def test_a_model_with_limit_zero_is_refused_without_a_call(self):
        lim, ft = self.make(m={"rpm": 0, "tpm": 0, "rpd": 0})
        ok, waited, why = lim.acquire("m")
        self.assertEqual((ok, waited), (False, 0.0))
        self.assertTrue(why.startswith("not available"), why)
        self.assertEqual(lim.summary()["calls"], {})

    def test_by_default_there_is_no_cap_on_calls_per_run(self):
        ft = FakeTime()
        lim = rl.RateLimiter.from_config(clock=ft.clock, sleep=ft.sleep)
        calls = sum(lim.acquire("gemini-4-hydrogen", 1000)[0] for _ in range(4))   # 80 % of 5 RPM = 4 calls in a minute
        self.assertEqual(calls, 4)
        self.assertEqual(ft.slept, [])                                              # no run budget stops or slows them

    def test_models_are_counted_separately_and_unknown_models_use_the_default(self):
        lim, _ = self.make(a={"rpm": 1, "run_max": 50})
        self.assertTrue(lim.acquire("a")[0])
        self.assertTrue(lim.acquire("b")[0])
        self.assertEqual(lim.limit_for("zzz")["rpm"], 3)

    def test_config_file_covers_the_brain_chain_and_hydrogen_is_the_tightest(self):
        default, models = rl.load_limits()
        for m in sp.MODEL_FALLBACK_CHAIN:
            lim = {**default, **models.get(m, {})}
            self.assertIsNotNone(lim["rpm"], m)
            self.assertFalse(lim.get("run_max"), m)                            # no cap on calls per run (owner, 15 Dec 2026)
        h = models["gemini-4-hydrogen"]
        self.assertEqual((h["rpm"], h["tpm"], h["rpd"]), (5, 250000, 20))       # the owner's AI Studio numbers
        self.assertEqual((models["gemini-3.5-flash-lite"]["rpm"], models["gemini-3.5-flash-lite"]["rpd"]), (15, 500))
        self.assertEqual((models["gemma-4-31b-it"]["tpm"], models["gemma-4-31b-it"]["rpd"]), (16000, 14400))
        self.assertEqual(models["gemini-2.0-flash-lite"]["rpm"], 0)               # not in the free tier
        for name, v in models.items():
            self.assertIn("source", v, name)
        self.assertEqual(rl.load_limits("/nonexistent.json")[0]["rpm"], rl.FALLBACK["rpm"])


class TestPlannerUsesTheLimiter(unittest.TestCase):
    def run_chain(self, limiter, behave=None):
        c = tp.ctx()
        valid = json.dumps(tp.good_plan(c))
        calls, sleeps = [], []

        def caller(client, model, system, prompt):
            calls.append(model)
            return behave(model, valid) if behave else valid
        plan, rep = sp.plan_with_gemini(c, tp.FakeClient(sp.MODEL_FALLBACK_CHAIN), sp.BRAIN_MODELS, caller=caller,
                                        sleep=sleeps.append, clock=lambda: NOW, limiter=limiter)
        return plan, rep, calls, sleeps

    def test_without_a_limiter_nothing_changes(self):
        plan, rep, calls, _ = self.run_chain(None)
        self.assertEqual((rep["model_used"], calls), ("gemini-4-hydrogen", ["gemini-4-hydrogen"]))
        self.assertNotIn("limiter", rep)

    def test_a_valid_plan_from_hydrogen_counts_one_call(self):
        lim = rl.RateLimiter.from_config()
        plan, rep, calls, _ = self.run_chain(lim)
        self.assertEqual(rep["model_used"], "gemini-4-hydrogen")
        self.assertEqual(rep["limiter"]["calls"], {"gemini-4-hydrogen": 1})

    def test_a_model_whose_run_budget_is_used_up_is_skipped_for_the_next_one(self):
        lim = rl.RateLimiter({"rpm": 100, "tpm": None, "rpd": 20, "run_max": 50},
                             {"gemini-4-hydrogen": {"rpm": 100, "tpm": None, "rpd": 20, "run_max": 1}})
        lim.acquire("gemini-4-hydrogen")                                      # an earlier call already used the budget
        plan, rep, calls, _ = self.run_chain(lim)
        self.assertEqual(calls, ["gemini-3.8-flash"])                         # Hydrogen was never asked
        self.assertEqual(rep["model_used"], "gemini-3.8-flash")
        first = rep["attempts"][0]
        self.assertEqual((first["model"], first["result"], first["state"]), ("gemini-4-hydrogen", "limited", "quota_daily"))
        self.assertIn("run budget", first["message"])

    def test_a_model_with_limit_zero_is_skipped_without_a_call_or_a_retry_pass(self):
        lim = rl.RateLimiter({"rpm": 100, "tpm": None, "rpd": None, "run_max": None}, {"gemini-4-hydrogen": {"rpm": 0, "tpm": 0, "rpd": 0}})
        plan, rep, calls, sleeps = self.run_chain(lim)
        self.assertEqual(calls, ["gemini-3.8-flash"])
        self.assertEqual(sleeps, [])                                           # no waiting pass for a model that cannot be asked
        first = rep["attempts"][0]
        self.assertEqual((first["model"], first["result"], first["state"]), ("gemini-4-hydrogen", "limited", "key_or_model"))
        import brain_guard as bg
        info = bg.summarize(rep["attempts"], sp.BRAIN_MODELS, [], NOW)           # the halt report can read such an attempt
        self.assertIn("gemini-4-hydrogen", info["text"])

    def test_a_wait_longer_than_the_time_left_skips_the_model_for_now(self):
        ft = FakeTime()
        lim = rl.RateLimiter({"rpm": 100, "tpm": None, "rpd": 20, "run_max": 50},
                             {"gemini-4-hydrogen": {"rpm": 1, "tpm": None, "rpd": 20, "run_max": 50}}, clock=ft.clock, sleep=ft.sleep)
        lim.acquire("gemini-4-hydrogen")                                      # the one call per minute is used
        c = tp.ctx()
        valid = json.dumps(tp.good_plan(c))
        calls = []

        def caller(client, model, system, prompt):
            calls.append(model)
            return valid
        plan, rep = sp.plan_with_gemini(c, tp.FakeClient(sp.MODEL_FALLBACK_CHAIN), sp.BRAIN_MODELS, caller=caller, sleep=lambda s: None,
                                        clock=lambda: NOW, limiter=lim, budget_s=30.0)    # only 30 s are left: a 60 s wait does not fit
        self.assertEqual(calls, ["gemini-3.8-flash"])
        first = rep["attempts"][0]
        self.assertEqual((first["model"], first["result"], first["state"]), ("gemini-4-hydrogen", "limited", "quota_minute"))
        self.assertGreater(first["retry_after_s"], 30.0)


if __name__ == "__main__":
    unittest.main()
