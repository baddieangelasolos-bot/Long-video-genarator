"""
shot_events.py - workflow v2 (permanent): detailed labelling.
Groups the labelled clip windows into numbered MOMENTS (events) so the brain knows which shots belong together:
goal_1 = that goal's live shot, its replays from other angles and its own celebration; skill_4 = one dribble seen
wide and close; chance_2 = one near miss; bus_arrival_1 = one arrival scene.

Grouping, per source video:
  1. Gemini (router role "json", text only, one call per source) groups the rows from their labels and short
     descriptions. Its answer is validated: unknown ids are ignored, every id is used once, a group longer than
     MAX_GROUP_SPAN_S is split again.
  2. Rows Gemini did not place (or every row, when Gemini fails) are grouped by rules: the same camera shot is one
     moment; the labeller's same_moment flag joins a row to the row above it; a celebration, reaction or replay up to
     GOAL_FOLLOW_S after a goal joins that goal.
Names and numbers are given by code (never by the model), in source order then time order: goal_1, goal_2, ...
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable

GOAL_FOLLOW_S = 60.0        # celebration / replay / reaction this long after a goal's last part belongs to that goal
MAX_GROUP_SPAN_S = 180.0    # a Gemini group longer than this is not trusted as one moment
VIEWS = ("wide", "medium", "close")
ROLES = ("live", "replay", "celebration", "reaction")
TARGETS = ("yes", "no", "unsure", "none")     # v2 target player: is the row's main player the target player?
EVENT_RE = re.compile(r"^[a-z_]+_\d+$")
GOAL_TYPES = ("goal", "penalty_goal")


def clean_text(s: Any, n: int = 80) -> str:
    """One short line, safe inside the planner's `|`-separated catalog lines."""
    return re.sub(r"\s+", " ", str(s or "")).replace("|", "/").strip()[:n]


def _row_line(r: dict, lab: tuple) -> str:
    typ, _q, info = lab
    return (f"{r['id']} | {r['s']:.1f}-{r['e']:.1f} | {typ} | {info.get('view') or '-'} | "
            f"{'replay' if info.get('replay') else 'live'} | {clean_text(info.get('moment'), 60)}")


def group_prompt(src: str, rows: list[dict], labels: dict) -> str:
    return (
        f"These are labelled clip windows from ONE football highlight video ({src}.mp4), in time order. "
        "Group them into MOMENTS. One moment is one action or event: one goal, one dribble or skill move, one chance, "
        "one arrival or dressing-room scene. A goal's moment holds its live shot, its replays from other angles, the "
        "players' reactions and the celebration that follows it, even when other rows come in between. Rows of "
        "different goals are never in the same moment. Every row belongs to exactly one moment.\n"
        "ROWS (id | start-end seconds | shot_type | view | live or replay | what happens):\n"
        + "\n".join(_row_line(r, labels[r["id"]]) for r in rows)
        + "\nReturn JSON only, exactly: {\"moments\": [[\"<row id>\", ...], ...]}, moments in time order, every row id once."
    )


def parse_groups(text: str | None, rows: list[dict]) -> list[list[str]]:
    """Validated groups of row ids (unknown or repeated ids dropped, over-long groups split by the rules later)."""
    if not text:
        return []
    try:
        data = json.loads(re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip())
        groups = data["moments"] if isinstance(data, dict) else data
    except (ValueError, KeyError, TypeError):
        return []
    by_id = {r["id"]: r for r in rows}
    used: set[str] = set()
    out: list[list[str]] = []
    for g in groups if isinstance(groups, list) else []:
        if not isinstance(g, list):
            continue
        ids = [str(i) for i in g if str(i) in by_id and str(i) not in used]
        if not ids:
            continue
        span = max(by_id[i]["e"] for i in ids) - min(by_id[i]["s"] for i in ids)
        if span > MAX_GROUP_SPAN_S:
            continue                      # not one moment: those rows are grouped by the rules instead
        used.update(ids)
        out.append(sorted(ids, key=lambda i: by_id[i]["s"]))
    return out


def rule_groups(rows: list[dict], labels: dict) -> list[list[str]]:
    """Deterministic grouping (used for rows Gemini did not place, or all rows when Gemini fails)."""
    groups: list[list[str]] = []
    goal_g, goal_end = None, -1e9
    prev = None
    for r in sorted(rows, key=lambda r: r["s"]):
        typ, _q, info = labels[r["id"]]
        gap = r["s"] - prev["e"] if prev else 1e9
        live_goal = typ in GOAL_TYPES and not info.get("replay")
        follows_goal = (goal_g is not None and r["s"] - goal_end <= GOAL_FOLLOW_S and not live_goal
                        and (typ in ("celebration", "face") or (info.get("replay") and typ in GOAL_TYPES)))
        if prev and r.get("shot_start") == prev.get("shot_start") and gap <= 1.0:
            target = len(groups) - 1                                  # same camera shot = same moment
        elif follows_goal:
            target = goal_g
        elif prev and info.get("same_prev") and gap <= 3.0:
            target = len(groups) - 1                                  # the labeller said: same moment as the row above
        else:
            groups.append([])
            target = len(groups) - 1
        groups[target].append(r["id"])
        if live_goal and target == len(groups) - 1:
            goal_g = target
        if target == goal_g:
            goal_end = max(goal_end, r["e"])
        prev = r
    return [g for g in groups if g]


def kind_of(types: list[str], skill_types: set[str]) -> str:
    ts = set(types)
    if "goal" in ts:
        return "goal"
    if "penalty_goal" in ts:
        return "penalty"
    if "near_miss_shot" in ts:
        return "chance"
    if ts & skill_types:
        return "skill"
    main = max(sorted(ts), key=types.count)
    return {"wide": "play", "unclassified": "scene"}.get(main, main)


def role_of(typ: str, info: dict, kind: str) -> str:
    if typ == "celebration" and kind in ("goal", "penalty"):
        return "celebration"
    if info.get("replay"):
        return "replay"
    if typ == "face" and kind in ("goal", "penalty", "chance"):
        return "reaction"
    return "live"


def assign(rows: list[dict], labels: dict, srcs: list[str], ask: Callable[..., Any] | None,
           skill_types: set[str], stats: dict | None = None,
           targets: dict | None = None) -> dict[str, tuple[str, str]]:
    """{row_id: (event, role)} for every labelled row in `labels`. Never raises; Gemini failures fall back to the rules.
    `targets` (optional dict) is filled with each row's target answer after the moment rule: inside one moment an
    "unsure" row becomes "yes" when another row of it is "yes" and none is "no", and "no" in the opposite case."""
    stats = stats if stats is not None else {}
    how = {"gemini": 0, "rules": 0}
    counters: dict[str, int] = {}
    out: dict[str, tuple[str, str]] = {}
    for src in srcs:
        srows = sorted((r for r in rows if r.get("src") == src and r["id"] in labels), key=lambda r: r["s"])
        if not srows:
            continue
        groups: list[list[str]] = []
        if ask is not None and len(srows) >= 2:
            try:
                text, _model = ask("json", group_prompt(src, srows, labels), json_mode=True, timeout=120)
                groups = parse_groups(text, srows)
            except Exception:  # noqa: BLE001 - grouping is an extra; the rules below always work
                groups = []
        placed = {i for g in groups for i in g}
        left = [r for r in srows if r["id"] not in placed]
        if groups and len(left) <= len(srows) // 2:
            how["gemini"] += 1
        else:
            groups, left = [], srows
            how["rules"] += 1
        groups += rule_groups(left, labels)
        start = {r["id"]: r["s"] for r in srows}
        for g in sorted(groups, key=lambda g: min(start[i] for i in g)):
            types = [labels[i][0] for i in g]
            kind = kind_of(types, skill_types)
            own = [labels[i][2].get("target") for i in g]
            yes, no = "yes" in own, "no" in own
            if targets is not None and no and not yes:
                kind = "other_" + kind               # another player's moment: goal_1 stays the target player's first goal
            counters[kind] = counters.get(kind, 0) + 1
            name = f"{kind}_{counters[kind]}"
            for i, t in zip(g, own):
                out[i] = (name, role_of(labels[i][0], labels[i][2], kind.removeprefix("other_")))
                if targets is not None:
                    if t in (None, "unsure") and yes != no:
                        t = "yes" if yes else "no"
                    targets[i] = t
    stats["event_grouping"] = how
    stats["events"] = dict(sorted(counters.items()))
    return out


# --------------------------------------------------------------------------- #
# Reading events back from the catalog (planner prompt, plan report, warnings)
# --------------------------------------------------------------------------- #
def segment_at(catalog: list[dict], file: str, typ: str, a: float, b: float) -> dict | None:
    """The catalog segment of this type that holds the middle of the window, or None."""
    mid = (a + b) / 2
    for g in catalog:
        if g["source_video_file"] == file and g["shot_type"] == typ and g["start"] - 0.05 <= mid <= g["end"] + 0.05:
            return g
    return None


def describe(catalog: list[dict], kinds: tuple[str, ...] = ("goal", "penalty", "chance"), limit: int = 60) -> list[str]:
    """One line per event of these kinds: 'goal_1 (s01.mp4): live wide 312.0-316.4 | celebration medium 318.0-327.5 - curler'."""
    evs: dict[str, list[dict]] = {}
    for g in catalog:
        e = g.get("event")
        if e and e.rsplit("_", 1)[0] in kinds:
            evs.setdefault(e, []).append(g)
    def order(e: str) -> tuple:
        k, n = e.rsplit("_", 1)
        return (kinds.index(k), int(n))
    lines = []
    for e in sorted(evs, key=order)[:limit]:
        parts = sorted(evs[e], key=lambda g: g["start"])
        files = sorted({g["source_video_file"] for g in parts})
        what = next((g["moment"] for g in parts if g.get("moment")), "")
        lines.append(f"{e} ({', '.join(files)}): "
                     + " | ".join(f"{g.get('role', 'live')} {g.get('view', '-')} {g['shot_type']} {g['start']:.1f}-{g['end']:.1f}"
                                  for g in parts)
                     + (f" - {what}" if what else ""))
    return lines


def counts(catalog: list[dict]) -> dict[str, int]:
    kinds: dict[str, set] = {}
    for g in catalog:
        if g.get("event"):
            kinds.setdefault(g["event"].rsplit("_", 1)[0], set()).add(g["event"])
    return {k: len(v) for k, v in sorted(kinds.items(), key=lambda kv: -len(kv[1]))}


# --------------------------------------------------------------------------- #
# Same camera shot, neighbouring clips (v4, testing): no stutter
# --------------------------------------------------------------------------- #
SAME_SHOT_MIN_SKIP_S = 2.0     # two clips of ONE camera shot placed one after the other must continue or skip at least this much
CONTINUOUS_TOL_S = 0.15        # a skip up to this is a continuous play (no visible jump)


def window_end(s: dict) -> float:
    return s["trim_start"] + s["duration"] * s.get("speed_multiplier", 1.0)


def same_shot_gap(prev: dict, cur: dict, catalog: list[dict]) -> float | None:
    """Seconds skipped between two neighbouring windows of ONE camera shot (negative = backwards), or None when the catalog does not
    say they are one shot (no `shot` field, another source, or windows outside the catalog)."""
    if prev["source_video_file"] != cur["source_video_file"]:
        return None
    ga = segment_at(catalog, prev["source_video_file"], prev["shot_type"], prev["trim_start"], window_end(prev))
    gb = segment_at(catalog, cur["source_video_file"], cur["shot_type"], cur["trim_start"], window_end(cur))
    if not ga or not gb or ga.get("shot") is None or ga.get("shot") != gb.get("shot"):
        return None
    return cur["trim_start"] - window_end(prev)


# --------------------------------------------------------------------------- #
# Target player only (v2, 1 Dec 2026)
# --------------------------------------------------------------------------- #
CONFIRM_TYPES = {"goal", "penalty_goal", "celebration", "face", "player_portrait", "player_exit_bus_or_tunnel",
                 "tunnel_entry", "unclassified"}      # used only when the target player is confirmed


def target_filter(catalog: list[dict], template: dict, budgets: dict) -> tuple[list[dict], dict | None]:
    """Remove footage of other players before the brain sees the catalog (a removed window cannot be planned: E-CATALOG).
    - target "no" (another player): always removed.
    - CONFIRM_TYPES: only "yes" (or "none" = no single player in focus) is kept.
    - skill types and near misses: only "yes" too, when the confirmed skill footage is at least 1.5 x what the main part
      needs (strict); otherwise "unsure" stays usable as well (relaxed) and the report says so.
    A catalog without target answers (no target player known) is returned unchanged with report None."""
    if not any("target" in g for g in catalog):
        return catalog, None
    cons = template["constraints"]
    skills = set(cons.get("skill_types", [])) | {"near_miss_shot"}

    def secs(rows: list[dict]) -> float:
        return round(sum(g["end"] - g["start"] for g in rows), 1)
    keep = [g for g in catalog if g.get("target") != "no"]
    need = round(cons.get("skill_share_min_of_main", 0.5) * budgets.get("main", 0.0) * 1.5, 1)
    sure_skill = secs([g for g in keep if g["shot_type"] in skills and g.get("target") == "yes"])
    strict = sure_skill >= need
    out, gone = [], []
    for g in keep:
        unsure = g.get("target") not in ("yes", "none")
        if unsure and (g["shot_type"] in CONFIRM_TYPES or (g["shot_type"] in skills and strict)):
            gone.append(g)
        else:
            out.append(g)
    return out, {"other_players_s": secs([g for g in catalog if g.get("target") == "no"]), "unsure_removed_s": secs(gone),
                 "confirmed_s": secs([g for g in out if g.get("target") == "yes"]),
                 "unsure_kept_s": secs([g for g in out if g["shot_type"] in skills and g.get("target") not in ("yes", "none")]),
                 "skills": "strict" if strict else "relaxed", "confirmed_skill_s": sure_skill, "skill_need_s": need}


def target_text(rep: dict | None) -> str:
    if not rep:
        return ""
    t = (f"TARGET PLAYER ONLY: removed {rep['other_players_s']:.0f}s of other players and {rep['unsure_removed_s']:.0f}s not "
         f"confirmed; usable: {rep['confirmed_s']:.0f}s confirmed")
    if rep["skills"] == "relaxed":
        t += (f", {rep['unsure_kept_s']:.0f}s unconfirmed skill footage kept because only {rep['confirmed_skill_s']:.0f}s of "
              f"confirmed skill footage was found ({rep['skill_need_s']:.0f}s wanted)")
    return t + "."
