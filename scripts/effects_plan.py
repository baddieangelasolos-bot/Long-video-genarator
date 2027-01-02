#!/usr/bin/env python3
"""
effects_plan.py (v7-effects-testing) - which cut gets which transition effect.

CODE finds the places (intro end, end of each goal, cut into a close-up, ...) from the accepted timeline and the shot labels.
config/effects.txt, edited by the owner, says for every place who picks: fixed / random / brain / off. Only the "brain" places
ask Gemini (one call a run); if that fails, the pick is random. The timeline itself is never changed.
Writes build/effects.json, which render_video.py --effects reads.
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from transitions import EFFECTS  # noqa: E402

PLACES = ("intro_to_main", "main_to_outro", "after_first_goal", "after_other_goals",
          "before_close_up", "inside_intro", "other_cuts")
MODES = ("fixed", "random", "brain", "off")
LIMITS = {"max_per_video": 10, "min_gap_seconds": 8}
GOAL_TYPES = ("goal", "penalty_goal")


def read_config(path) -> tuple[dict, list[str]]:
    """{place: (mode, [effects])} plus the limits. A typo never stops a run: that entry becomes a plain cut and is reported."""
    cfg = {p: ("off", []) for p in PLACES}
    cfg.update(LIMITS)
    warn: list[str] = []
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return cfg, [f"{path} not found: no effects"]
    for n, raw in enumerate(lines, 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        key, eq, val = line.partition("=")
        key, val = key.strip().lower(), val.strip().lower().replace("-", "_")
        if key in LIMITS and eq:
            if val.isdigit():
                cfg[key] = int(val)
            else:
                warn.append(f"effects.txt line {n}: {key} needs a number")
            continue
        words = [w for w in re.split(r"[\s,:]+", val) if w]
        if key not in PLACES or not eq or not words or words[0] not in MODES:
            warn.append(f"effects.txt line {n} not understood: {raw.strip()[:60]}")
            continue
        mode, names = words[0], [w for w in words[1:] if w in EFFECTS]
        bad = [w for w in words[1:] if w not in EFFECTS]
        if bad:
            warn.append(f"effects.txt line {n}: unknown effect {', '.join(bad)}")
        if mode != "off" and not names:
            warn.append(f"effects.txt line {n}: no usable effect, {key} stays a plain cut")
            mode = "off"
        cfg[key] = (mode, names[:1] if mode == "fixed" else names)
    return cfg, warn


def _stem(name) -> str:
    return Path(str(name)).stem.lower()


def shot_info(shot: dict, catalog: list) -> dict:
    """The shot labels (event, view, moment) of the catalog row that overlaps the timeline clip the most."""
    a = float(shot["trim_start"])
    b = a + float(shot["duration"]) * float(shot.get("speed_multiplier", 1))
    best, overlap = {}, 0.0
    for row in catalog:
        try:
            if _stem(row["source_video_file"]) != _stem(shot["source_video_file"]):
                continue
            o = min(b, float(row["end"])) - max(a, float(row["start"]))
        except (KeyError, TypeError, ValueError):
            continue
        if o > overlap:
            best, overlap = row, o
    return best


def find_places(shots: list, catalog: list) -> list[tuple[int, str]]:
    """[(i, place)] for the cut after shot i. Every cut has exactly one place."""
    info = [shot_info(s, catalog) for s in shots]
    sec = [s.get("section") for s in shots]
    typ = [s.get("shot_type") for s in shots]
    place: dict[int, str] = {}
    n = len(shots)
    for i in range(n - 1):
        if sec[i] == "intro" and sec[i + 1] == "main":
            place[i] = "intro_to_main"
        elif sec[i] != "outro" and sec[i + 1] == "outro":
            place[i] = "main_to_outro"

    def goal_key(j):
        ev = str(info[j].get("event", ""))
        if ev.startswith(("goal_", "penalty_goal_")):
            return ev
        return "goal" if typ[j] in GOAL_TYPES else None

    goals, j = 0, 0
    while j < n:
        key = goal_key(j) if sec[j] == "main" else None
        if not key:
            j += 1
            continue
        while j + 1 < n and sec[j + 1] == "main":
            nxt = goal_key(j + 1)
            same = nxt == key or (key == "goal" and nxt == "goal")
            if not (same or (typ[j + 1] == "celebration" and not info[j + 1].get("event"))):
                break
            j += 1
        goals += 1
        if j < n - 1:
            place.setdefault(j, "after_first_goal" if goals == 1 else "after_other_goals")
        j += 1

    def close(j):
        view = info[j].get("view")
        return view == "close" if view else (typ[j] == "face" or "close" in str(typ[j]))

    for i in range(n - 1):
        if i in place:
            continue
        if sec[i] == "intro" and sec[i + 1] == "intro":
            place[i] = "inside_intro"
        elif sec[i + 1] == "main" and close(i + 1) and not close(i):
            place[i] = "before_close_up"
        else:
            place[i] = "other_cuts"
    return sorted(place.items())


def _describe(shot: dict, row: dict) -> str:
    bits = [shot.get("section"), shot.get("shot_type"), row.get("view"), row.get("event"), row.get("role"), row.get("moment")]
    return " ".join(str(b) for b in bits if b)[:110]


def brain_pick(asks: list, shots: list, catalog: list) -> tuple[dict, str | None]:
    """One Gemini call for every 'brain' cut. asks = [(i, place, [names])]. Returns ({i: name}, model)."""
    sys.path.insert(0, str(ROOT / "autonomy"))
    import gemini_router as G
    cuts = [{"cut": i, "place": p, "before": _describe(shots[i], shot_info(shots[i], catalog)),
             "after": _describe(shots[i + 1], shot_info(shots[i + 1], catalog)), "allowed": names} for i, p, names in asks]
    about = {n: EFFECTS[n].about for n in sorted({n for _, _, names in asks for n in names})}
    prompt = ("You are the editor of a football highlight video. For each cut pick ONE transition effect from its 'allowed' list "
              "that suits what the two clips show. Do not use the same effect on two cuts in a row if another one fits.\n"
              f"Effects: {json.dumps(about)}\nCuts: {json.dumps(cuts, ensure_ascii=False)}\n"
              'Answer with JSON only: {"picks": {"<cut number>": "<effect name>"}}')
    txt, model = G.ask("reason", prompt, json_mode=True, timeout=120)
    if not txt:
        return {}, None
    picks = json.loads(G.json_text(txt)).get("picks", {})
    allowed = {i: names for i, _, names in asks}
    return {int(i): n for i, n in picks.items() if str(i).isdigit() and n in allowed.get(int(i), [])}, model


def plan(timeline_path, catalog_path, config_path, out_path, ask=brain_pick, seed=None) -> dict:
    rng = random.Random(seed)
    shots = json.loads(Path(timeline_path).read_text(encoding="utf-8"))["timeline"]
    try:
        catalog = json.loads(Path(catalog_path).read_text(encoding="utf-8"))
        catalog = catalog if isinstance(catalog, list) else []
    except (OSError, ValueError):
        catalog = []
    cfg, warn = read_config(config_path)
    if not catalog:
        warn.append("no shot labels: goal and close-up places are found from the shot types only")
    times, t = [], 0.0
    for s in shots:
        t += float(s["duration"])
        times.append(round(t, 2))
    queues: dict[str, list] = {p: [] for p in PLACES}
    for i, p in find_places(shots, catalog):
        if cfg[p][0] != "off":
            queues[p].append(i)
    for p in ("before_close_up", "inside_intro", "other_cuts"):
        rng.shuffle(queues[p])                       # spread over the video instead of always the earliest
    chosen: dict[int, str] = {}

    def take(i, place, forced=False):
        if len(chosen) >= cfg["max_per_video"]:
            return False
        if not forced and any(abs(times[i] - times[j]) < cfg["min_gap_seconds"] for j in chosen):
            return False
        chosen[i] = place
        return True

    for p in ("intro_to_main", "main_to_outro", "after_first_goal"):
        for i in queues[p]:
            take(i, p, forced=p != "after_first_goal")
    turns = [queues[p] for p in ("after_other_goals", "before_close_up", "inside_intro", "other_cuts")]
    names_of = ("after_other_goals", "before_close_up", "inside_intro", "other_cuts")
    while any(turns) and len(chosen) < cfg["max_per_video"]:
        for p, q in zip(names_of, turns):
            while q and not take(q.pop(0), p):
                pass
    order = sorted(chosen)
    asks = [(i, chosen[i], cfg[chosen[i]][1]) for i in order if cfg[chosen[i]][0] == "brain"]
    picks, model = {}, None
    if asks:
        try:
            picks, model = ask(asks, shots, catalog)
        except Exception as e:  # noqa: BLE001 - an effect must never stop a video
            warn.append(f"brain pick failed ({type(e).__name__}): picked at random instead")
        if len(picks) < len(asks) and model is None and not any("brain pick" in w for w in warn):
            warn.append("no model answered the effect pick: picked at random instead")
    cuts, last = [], None
    for i in order:
        mode, names = cfg[chosen[i]]
        if mode == "brain" and i in picks:
            name = picks[i]
        else:
            name = rng.choice([n for n in names if n != last] or names)
            mode = "random (brain unavailable)" if mode == "brain" else mode
        last = name
        cuts.append({"i": i, "shot_id": shots[i].get("shot_id"), "at_s": times[i], "place": chosen[i],
                     "effect": name, "mode": mode})
    out = {"cuts": cuts, "warnings": warn, "brain_model": model}
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out
