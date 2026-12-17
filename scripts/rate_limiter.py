"""rate_limiter.py - v3 (testing, 14 Dec 2026): paces the brain's Gemini calls so no model is pushed over its free-tier limits.

Why: in the 14 Dec run Hydrogen answered 429 (quota), so the plan came from the last model of the chain. Limits are per Google
project and per model: requests per minute (RPM), input tokens per minute (TPM) and requests per day (RPD, reset at midnight
Pacific time). config/gemini_limits.json holds the owner's real numbers (AI Studio rate-limit page, read on 15 Dec 2026).

What it does, per model (the sliding window is 60 s; only 80 percent of RPM and TPM is used, because Google's counters are not exact):
  * waits until a call fits inside RPM and TPM (never longer than max_wait_s; a longer wait means: skip the model for now),
  * refuses a model whose limit is 0 (not in the free tier) without a call,
  * there is NO cap on calls per run (owner, 15 Dec 2026: the brain may use a model as often as it needs while Google serves it);
    run_max in the config is optional and off. The daily count (RPD) cannot be seen from inside one run: Google's own 429
    answer still ends a model for the day (script_planner / brain_guard).
"""
from __future__ import annotations

import json
import math
import os
import time
from collections import deque
from pathlib import Path
from typing import Callable

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "gemini_limits.json"
SAFETY = 0.8                   # use at most 80 % of RPM / TPM
WINDOW_S = 60.0
CHARS_PER_TOKEN = 3.5          # a safe (low) estimate for English text and JSON: more tokens than the usual 4 chars
MAX_WAIT_S = 70.0                # a wait longer than this means: skip the model for now, a later pass asks again
FALLBACK = {"rpm": 3, "tpm": None, "rpd": None, "run_max": None, "source": "built-in fallback"}


def estimate_tokens(*texts: str) -> int:
    return int(math.ceil(sum(len(t or "") for t in texts) / CHARS_PER_TOKEN))


def load_limits(path: str | Path | None = None) -> tuple[dict, dict]:
    """(default, {model: limits}) from the JSON file (GEMINI_LIMITS_FILE overrides the path); built-in fallback if unreadable."""
    p = Path(path or os.environ.get("GEMINI_LIMITS_FILE") or CONFIG_PATH)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return {**FALLBACK, **(data.get("default") or {})}, dict(data.get("models") or {})
    except (OSError, ValueError, AttributeError):
        return dict(FALLBACK), {}


class RateLimiter:
    def __init__(self, default: dict | None = None, models: dict | None = None,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep):
        self.default = {**FALLBACK, **(default or {})}
        self.models = models or {}
        self.clock, self.sleep = clock, sleep
        self._win: dict[str, deque] = {}       # model -> deque[(time, tokens)]
        self.calls: dict[str, int] = {}        # model -> calls made in this run
        self.waited_s = 0.0

    @classmethod
    def from_config(cls, path: str | Path | None = None, **kw) -> "RateLimiter":
        default, models = load_limits(path)
        return cls(default, models, **kw)

    def limit_for(self, model: str) -> dict:
        return {**self.default, **self.models.get(model, {})}

    def _trim(self, model: str, now: float) -> deque:
        w = self._win.setdefault(model, deque())
        while w and now - w[0][0] >= WINDOW_S:
            w.popleft()
        return w

    def wait_needed(self, model: str, tokens: int = 0) -> float:
        """Seconds to wait before a call of about `tokens` input tokens fits inside RPM and TPM (0 = now)."""
        lim, now = self.limit_for(model), self.clock()
        w = self._trim(model, now)
        eff_rpm = max(1, int(lim["rpm"] * SAFETY)) if lim.get("rpm") else None
        eff_tpm = lim["tpm"] * SAFETY if lim.get("tpm") else None
        items = list(w)
        need = 0.0
        if eff_rpm is not None and len(items) >= eff_rpm:
            need = max(need, items[len(items) - eff_rpm][0] + WINDOW_S - now)
        if eff_tpm is not None and tokens <= eff_tpm:          # a prompt above the limit alone can never fit: not enforced
            used = sum(t for _, t in items)
            i = 0
            while used + tokens > eff_tpm and i < len(items):
                used -= items[i][1]
                need = max(need, items[i][0] + WINDOW_S - now)
                i += 1
        return max(0.0, need + (0.5 if need > 0 else 0.0))

    def acquire(self, model: str, tokens: int = 0, max_wait_s: float = MAX_WAIT_S) -> tuple[bool, float, str]:
        """Wait for a free slot and count the call. Returns (ok, seconds waited, reason). ok=False: do not call this model now;
        reason starts with 'not available' (limit 0), 'run budget' (only when run_max is set) or 'would wait' (over max_wait_s)."""
        lim = self.limit_for(model)
        if lim.get("rpm") == 0:
            return False, 0.0, "not available: the AI Studio limit of this model is 0 (not in the free tier)"
        if lim.get("run_max") and self.calls.get(model, 0) >= lim["run_max"]:
            return False, 0.0, f"run budget used ({lim['run_max']} calls this run, to protect the daily limit of {lim.get('rpd', '?')} requests)"
        need = self.wait_needed(model, tokens)
        if need > max_wait_s:
            return False, need, f"would wait {need:.0f} s for the per-minute limit ({lim.get('rpm')} RPM, {lim.get('tpm') or 'no'} TPM)"
        if need > 0:
            self.sleep(need)
            self.waited_s += need
        now = self.clock()
        self._trim(model, now).append((now, tokens))
        self.calls[model] = self.calls.get(model, 0) + 1
        return True, need, ""

    def summary(self) -> dict:
        return {"calls": dict(self.calls), "waited_s": round(self.waited_s, 1)}
