"""
random_pick.py (v5-testing, owner's idea, 30 Dec 2026): the brain tends to choose the same clips run after run. After its plan is
accepted, CODE draws, for every place in intro, main and outro, one of the catalog clips that are EQUAL to the chosen one (the
chosen one takes part in the draw). Parts of one action (a goal with its celebration, a skill shown in parts) are swapped only as
a whole. A swap that adds any error or warning of timeline_core.validate is undone. Nothing is remembered between runs.
Equal = same shot type, role and target-player mark, same quality tier (4 and 5 count as equal) and long enough.
"""
from __future__ import annotations

import logging
import random
from collections import Counter

import shot_events as se
import timeline_core as core

TOP_TIER = 4                                                # quality 4 and 5 are equal (agreed with the owner)
ACTIONS = ("goal", "penalty", "chance", "skill", "play")    # event families whose parts stay together
FINISHES = ("goal", "penalty_goal")
CELEBRATION_REACH_S = 35.0                                  # goal part start -> its celebration's start

SCENES = {  # what the owner calls each kind of clip (v6-testing labels)
    "bus_arrival": "bus coming scene", "player_exit_bus_or_tunnel": "coming out of bus or tunnel clip",
    "tunnel_entry": "tunnel entry clip", "dressing_room": "dressing room scene", "training": "training scene",
    "warmup": "warm-up scene", "trophy_ceremony": "trophy scene", "fans_crowd": "fans scene", "after_match": "after-match scene",
    "player_portrait": "player portrait scene", "celebration": "celebration clip", "face": "face close-up clip",
    "wide": "wide play clip", "semi_close": "semi close-up clip", "duel_1v1": "1v1 duel clip",
    "ball_receive_pass": "receiving the ball clip", "run_making": "running clip", "good_pass_chance": "good pass chance clip",
    "near_miss_shot": "near miss clip", "goal": "goal clip", "penalty_goal": "penalty goal clip", "close_skill": "close skill clip"}

log = logging.getLogger("random_pick")


def label(section: str, shot_types: list[str]) -> str:
    """'intro bus coming scene'; a whole action names its parts: 'main goal clip + celebration clip'."""
    names = [SCENES.get(t, t.replace("_", " ")) for t in shot_types]
    return f"{section} " + " + ".join(n for i, n in enumerate(names) if not i or n != names[i - 1])


def _describe(parts: list[dict]) -> str:
    return "; ".join(f"{g['source_video_file']} {g['start']:.1f}-{g['end']:.1f} {str(g.get('moment') or '')[:90]}".strip()
                     for g in parts)


def _length(s: dict) -> float:
    return s["duration"] * s["speed_multiplier"]


def _tier(g: dict) -> int:
    return min(int(g.get("quality", 3)), TOP_TIER)


def _family(event: str | None) -> str:
    return (event or "").rsplit("_", 1)[0]


def _fits(g: dict, old: dict, s: dict) -> bool:
    return (g["shot_type"] == old["shot_type"] and g.get("role") == old.get("role") and g.get("target") == old.get("target")
            and _tier(g) == _tier(old) and g["end"] - g["start"] >= _length(s) - 0.001)


def units(shots: list[dict], segs: list) -> list[list[int]]:
    """Places that are swapped together. Only neighbours in the video can belong together: a goal's last two build-up parts, the
    finish and its celebration; or up to three parts in a row of one skill or chance. Every other place is drawn on its own."""
    runs: list[list[int]] = []
    for i, (s, g) in enumerate(zip(shots, segs)):
        event = g.get("event") if g else None
        p = shots[i - 1] if i else None
        same = p and _family(event) in ACTIONS and segs[i - 1] and segs[i - 1].get("event") == event
        celebration = (p and s["section"] == p["section"] == "main" and s["shot_type"] == "celebration"
                       and p["shot_type"] in FINISHES + ("celebration",) and p["source_video_file"] == s["source_video_file"]
                       and 0 <= s["trim_start"] - p["trim_start"] <= CELEBRATION_REACH_S)
        if same or celebration:
            runs[-1].append(i)
        else:
            runs.append([i])
    out: list[list[int]] = []
    for run in runs:
        finish = next((n for n, i in enumerate(run) if shots[i]["shot_type"] in FINISHES), None)
        if finish is None:
            out += [run] if len(run) <= 3 else [[i] for i in run]
            continue
        lo, hi = max(0, finish - 2), finish + 1
        while hi < len(run) and shots[run[hi]]["shot_type"] in FINISHES + ("celebration",):
            hi += 1
        out += [[i] for i in run[:lo]] + [run[lo:hi]] + [[i] for i in run[hi:]]
    return out


def _whole_action(unit: list[int], shots: list[dict], segs: list, parts: list[dict]) -> list[dict] | None:
    """One segment of another event for every part, in the same time order, built around the finish. None if it cannot."""
    anchor = next((n for n, i in enumerate(unit) if shots[i]["shot_type"] in FINISHES), 0)
    parts = sorted(parts, key=lambda g: g["start"])
    first = next((g for g in parts if _fits(g, segs[unit[anchor]], shots[unit[anchor]])), None)
    if not first:
        return None
    chosen: list = [None] * len(unit)
    chosen[anchor] = first
    for n in range(anchor - 1, -1, -1):
        chosen[n] = next((g for g in reversed(parts) if g["end"] <= chosen[n + 1]["start"] + 0.05
                          and _fits(g, segs[unit[n]], shots[unit[n]])), None)
        if not chosen[n]:
            return None
    for n in range(anchor + 1, len(unit)):
        chosen[n] = next((g for g in parts if g["start"] >= chosen[n - 1]["end"] - 0.05
                          and _fits(g, segs[unit[n]], shots[unit[n]])), None)
        if not chosen[n]:
            return None
    return chosen


def candidates(unit: list[int], shots: list[dict], segs: list, cat: list[dict]) -> list[list[dict]]:
    """Every equal choice for these places (the brain's own choice included), in catalog order."""
    mine = [segs[i] for i in unit]
    taken = {id(g) for n, g in enumerate(segs) if g and n not in unit}
    busy = {g.get("event") for n, g in enumerate(segs) if g and n not in unit} - {None}
    if len(unit) == 1:
        found = [[g] for g in cat if id(g) not in taken and (g.get("event") not in busy or g.get("event") == mine[0].get("event")) and _fits(g, mine[0], shots[unit[0]])]
    else:
        events: dict[str, list[dict]] = {}
        for g in cat:
            e = g.get("event")
            if e and e not in busy and _family(e) == _family(mine[0].get("event")) and id(g) not in taken:
                events.setdefault((e, g["source_video_file"]), []).append(g)
        found = [c for parts in events.values() if (c := _whole_action(unit, shots, segs, parts))]
    found = [c for c in found if [id(g) for g in c] != [id(g) for g in mine]]
    return sorted([mine] + found, key=lambda c: (c[0]["source_video_file"], c[0]["start"]))


def _move(s: dict, old: dict, new: dict) -> None:
    """Put the window at the same relative place in the new segment (a window at the end of a goal stays at the end)."""
    need = _length(s)
    slack = old["end"] - old["start"] - need
    rel = min(1.0, max(0.0, (s["trim_start"] - old["start"]) / slack)) if slack > 0.05 else 0.0
    s["source_video_file"] = new["source_video_file"]
    s["trim_start"] = round(new["start"] + rel * max(0.0, new["end"] - new["start"] - need), 3)


def _codes(result: tuple) -> Counter:
    errors, warnings = result
    return Counter(m.split()[0].rstrip(":") for m in [*errors, *warnings])


def apply(plan: dict, ctx: dict, seed: int | None = None, check=None) -> dict:
    """Changes plan['timeline'] in place and returns what was drawn (kept in timeline.json and in the log)."""
    check = check or core.validate
    cat, shots = ctx.get("catalog") or [], plan["timeline"]
    seed = random.SystemRandom().randrange(1 << 31) if seed is None else seed
    report = {"seed": seed, "places": len(shots), "places_with_equals": 0, "changed": 0, "picks": [],
              "candidate_list": []}
    if not cat:
        return report
    rng = random.Random(seed)
    segs = [se.segment_at(cat, s["source_video_file"], s["shot_type"], s["trim_start"], s["trim_start"] + _length(s))
            for s in shots]
    number, count = {}, Counter()
    for i, s in enumerate(shots):
        count[s["section"]] += 1
        number[i] = count[s["section"]]
    baseline = _codes(check(plan, ctx))
    for unit in units(shots, segs):
        if not all(segs[i] for i in unit):
            continue
        options = candidates(unit, shots, segs, cat)
        first = unit[0]
        section, clip = shots[first]["section"], number[first]
        name = label(section, [shots[i]["shot_type"] for i in unit])
        head = f"{section} clip {clip}: {name}"
        if len(options) < 2:
            report["candidate_list"] += [f"{head}: only one choice", f"  {_describe([segs[i] for i in unit])}"]
            continue
        brain = next(k for k, c in enumerate(options) if all(g is segs[i] for g, i in zip(c, unit)))
        used, refused = brain, set()
        report["places_with_equals"] += len(unit)
        for k in rng.sample(range(len(options)), len(options)):
            new = options[k]
            if all(g is segs[i] for g, i in zip(new, unit)):
                break                                       # the draw fell on the brain's own choice
            before = [dict(shots[i]) for i in unit]
            for i, g in zip(unit, new):
                _move(shots[i], segs[i], g)
            codes = _codes(check(plan, ctx))
            if codes - baseline:                            # breaks a rule: undo and draw again
                for i, old in zip(unit, before):
                    shots[i].update(old)
                refused.add(k)
                continue
            baseline, used = codes, k
            for i, g, old in zip(unit, new, before):
                segs[i] = g
                report["changed"] += 1
                report["picks"].append({"shot_id": shots[i]["shot_id"], "section": shots[i]["section"], "clip": number[i],
                                        "label": f"{name} candidate {k + 1}", "candidate": k + 1, "of": len(options),
                                        "from": f"{old['source_video_file']}@{old['trim_start']}",
                                        "to": f"{shots[i]['source_video_file']}@{shots[i]['trim_start']}"})
                log.info("PICK %s clip %d: %s candidate %d of %d, %s (brain had %s)", shots[i]["section"], number[i], name,
                         k + 1, len(options), report["picks"][-1]["to"], report["picks"][-1]["from"])
            break
        report["candidate_list"].append(f"{head} ({len(options)} candidates)")
        for k, parts in enumerate(options):
            marks = ["USED"] * (k == used) + ["brain's pick"] * (k == brain) + ["refused by a rule"] * (k in refused)
            report["candidate_list"].append(f"  {name} candidate {k + 1}: {_describe(parts)}"
                                            + (f"  [{', '.join(marks)}]" if marks else ""))
    log.info("Random pick: %d of %d places had equal clips, %d changed (seed %d)",
             report["places_with_equals"], report["places"], report["changed"], seed)
    return report
