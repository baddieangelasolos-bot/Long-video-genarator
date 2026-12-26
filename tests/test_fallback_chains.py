"""The per-step model chains: docs/FALLBACK_CHAINS.md matches the code, and Groq/Kilo tiers behave.
Run: python -m unittest tests.test_fallback_chains"""
import json
import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "autonomy"))
sys.path.insert(0, str(ROOT / "scripts"))
import free_providers as FP  # noqa: E402
import gemini_router as G  # noqa: E402
import script_planner as SP  # noqa: E402

KEYS = {"GEMINI_API_KEY": "g" * 20, "GROQ_API_KEY": "q" * 20, "KILO_API_KEY": "k" * 20}


class Reply:
    def __init__(self, code, text="", headers=None):
        self.status_code, self.headers, self.text = code, headers or {}, ""
        self.answer = text

    def json(self):
        return {"choices": [{"message": {"content": self.answer}}]}


def documented():
    d = (ROOT / "docs" / "FALLBACK_CHAINS.md").read_text(encoding="utf-8")
    out = {}
    for head, block in re.findall(r"^## (.+?)\n.*?^```\n(.*?)^```", d, flags=re.M | re.S):
        role = "planner" if head.startswith("Planner") else re.search(r"\(`(\w+)`", head).group(1)
        out[role] = [line.split(". ", 1)[1] for line in block.strip().splitlines()]
    return out


class TestDocs(unittest.TestCase):
    def test_docs_list_exactly_the_chains_in_the_code(self):
        self.assertEqual(documented(), {"planner": SP.MODEL_FALLBACK_CHAIN, **G.CHAINS},
                         "a chain changed: update docs/FALLBACK_CHAINS.md in the same commit")

    def test_no_chain_names_a_model_twice(self):
        for role, chain in {"planner": SP.MODEL_FALLBACK_CHAIN, **G.CHAINS}.items():
            self.assertEqual(len(chain), len(set(chain)), role)


class TestFreeTiers(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, KEYS)
        self.env.start()
        G._cool.clear()
        G._cache["ids"] = []                      # no Gemini model listed: only Groq/Kilo tiers remain

    def tearDown(self):
        self.env.stop()
        G._cool.clear()
        G._cache["ids"] = None

    def test_used_only_with_a_key_and_never_for_video(self):
        self.assertIn("groq:qwen/qwen3.8-27b", G.rank([], "vision"))
        self.assertIn("kilo:particle-ai/particle-1:free", G.rank([], "identify"))
        self.assertEqual(G.rank([], "video"), [])
        with mock.patch.dict(os.environ, {"GROQ_API_KEY": "", "KILO_API_KEY": ""}):
            self.assertEqual(G.rank([], "vision"), [])

    def test_fails_over_from_groq_to_kilo_and_reads_the_json(self):
        calls = []

        def post(url, headers=None, json=None, timeout=None):
            calls.append((url, json["model"]))
            if "groq" in url:
                return Reply(429, headers={"Retry-After": "30"})
            return Reply(200, '<think>hm</think>Sure: {"moments": []}')
        with mock.patch.object(FP.requests, "post", post):
            txt, model = G.ask("json", "group these", json_mode=True)
        self.assertEqual(json.loads(txt), {"moments": []})
        self.assertTrue(model.startswith("kilo:"))
        self.assertEqual(calls[0], ("https://api.groq.com/openai/v1/chat/completions", "openai/gpt-oss-120b"))
        self.assertIn("api.kilo.ai", calls[-1][0])

    def test_a_request_too_big_for_groq_is_not_sent_and_does_not_park_the_model(self):
        sent = []

        def post(url, headers=None, json=None, timeout=None):
            sent.append(url)
            return Reply(200, '{"ok": 1}')
        with mock.patch.object(FP.requests, "post", post):
            _, model = G.ask("json", "x" * 30000, json_mode=True)
        self.assertTrue(model.startswith("kilo:"))
        self.assertFalse(any("groq" in u for u in sent))
        self.assertNotIn("groq:openai/gpt-oss-120b", G._cool)

    def test_kilo_ids_keep_their_free_suffix(self):
        self.assertEqual(FP.split("kilo:nvidia/nemotron-3.5-super-vl:free"), ("kilo", "nvidia/nemotron-3.5-super-vl:free"))
        self.assertEqual(FP.split("gemini-4-helium"), (None, "gemini-4-helium"))


if __name__ == "__main__":
    unittest.main()
