#!/usr/bin/env python3
"""
classify_shots.py - label the pipeline's contact-sheet rows with the MASTER TEMPLATE's shot types and write
the catalog that script_planner.py reads (--catalog).

Input  (made by the existing stages): <shots-dir>/<src>_rows.json   rows: {id, s, e, shot_start, shot_end, motion}
                                      <shots-dir>/<src>_sheet_<kk>.jpg   8 rows per sheet (rows[kk*8:(kk+1)*8])
Output: JSON list [{source_video_file, start, end, shot_type, quality, event, role, view, moment}] (contiguous rows of one
        camera shot with the same type, event and role are merged).
Workflow v2 (permanent; added 29 Nov 2026): detailed labelling. Every row also gets a view (wide / medium / close), a replay
flag and a short description of what happens; shot_events.py then groups the rows into numbered moments (goal_1 with its
live shot, replays and own celebration; skill_4; chance_2 ...). Replays without graphics are no longer rejected.
Target player (v2, 1 Dec 2026): when identify found the player (analysis/identity.json), every row also says whether its
main player is that player (yes / no / unsure / none), judged from shirt name, number, captions and kit, never from a face.
script_planner.py then removes other players' footage (shot_events.target_filter).

Gemini only LABELS. Every answer is validated here: unknown ids are ignored, unknown types become
"unclassified", quality is clamped to 1-5, and rows Gemini did not answer stay unlabelled (they are dropped,
never guessed). The model chain is the repository's own router (autonomy/gemini_router.py: real model ids are
discovered from the API, tiers, cooldowns, circuit breaker).

Exit codes: 0 catalog written (may be empty: planner then runs content-blind and says so), 2 bad input.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shot_events as se  # noqa: E402
import timeline_core as core  # noqa: E402

log = logging.getLogger("classify_shots")
PER_SHEET = 8          # must equal `per` in pipeline/shots2.py

GUIDE = {
    "wide": "broad stadium/pitch view, players small (use for open play seen from far away)",
    "close_skill": "tight or medium-close on the featured player dribbling / doing skills",
    "semi_close": "medium shot, featured player clearly visible with the ball, less tight than close_skill",
    "duel_1v1": "featured player against one defender",
    "run_making": "featured player running or carrying the ball at pace, off-ball runs",
    "ball_receive_pass": "receiving or playing a pass",
    "good_pass_chance": "key pass or chance creation",
    "goal": "the ball visibly goes into the net or the net moves; only the moment of a goal (rare: in most reels under 15% of rows)",
    "penalty_goal": "a penalty kick being scored",
    "near_miss_shot": "shot saved, blocked or off target",
    "face": "close-up of a face",
    "celebration": "players celebrating, hugging, running to the corner flag (after a goal or at the end)",
    "bus_arrival": "team coach/bus driving in or parked, fans around it, players arriving at the stadium by vehicle",
    "player_exit_bus_or_tunnel": "a player stepping off the bus, walking from the bus into the stadium, or walking out of the tunnel to the pitch",
    "dressing_room": "inside the locker room: shirts on pegs, players sitting or getting ready, boots, team talk",
    "fans_crowd": "fans, supporters, a crowd",
    "player_portrait": "posed or portrait shot of one person",
    "stylized_atmosphere": "aerial view, crest, artistic stadium atmosphere",
    "trophy_ceremony": "trophy, medals, ceremony",
    "training": "training or warm-up",
    "after_match": "post-match scenes",
    "tunnel_entry": "a player walking INTO or inside the tunnel, heading to the dressing room",
}


def taxonomy(template: dict) -> list[str]:
    enum = template["timeline_schema"]["properties"]["timeline"]["items"]["properties"]["shot_type"]["enum"]
    return [t for t in enum if t != "unclassified"]


def target_lines(target: dict | None, src: str | None) -> str:
    """The TARGET PLAYER block of the labelling prompt (empty when no target player is known)."""
    if not target or not target.get("player"):
        return ""
    cues = []
    if target.get("shirt_names"):
        cues.append("shirt name " + " or ".join(target["shirt_names"]))
    if target.get("numbers"):
        cues.append("shirt number " + " or ".join(target["numbers"]))
    kit = (target.get("kits") or {}).get(src or "")
    return (
        "TARGET PLAYER: " + target["player"] + (" (" + ", ".join(cues) + ")" if cues else "")
        + (f"; his team's kit in this video: {kit}" if kit else "") + ".\n"
        "- target: \"yes\" if the row's main player is the target player, shown by a visible cue: his shirt name or number, "
        "a caption naming him, or he is the same player in the same continuous shot as a frame where such a cue is visible; "
        "\"no\" if the main player is clearly someone else (another shirt name or number, or the other team's kit) or the goal, "
        "chance or skill is clearly another player's; \"unsure\" if a player is in focus but no cue shows who it is; \"none\" "
        "if no single player is in focus (crowd, stadium, bus from outside, empty pitch). Never decide from a face.\n"
    )


def build_prompt(ids: list[str], types: list[str], target: dict | None = None, src: str | None = None) -> str:
    lines = "\n".join(f"- {t}: {GUIDE.get(t, t.replace('_', ' '))}" for t in types)
    tl = target_lines(target, src)
    return (
        "You label football (soccer) highlight footage. The image is a contact sheet. Each ROW is one clip window: "
        "the left column shows the row id (yellow), its time range, duration and a motion number; the four pictures "
        "are frames from that window in time order. The rows are in time order (top row = earliest).\n"
        "Label EVERY row with exactly one shot_type from this list:\n" + lines + "\n"
        "- reject: referee, bench or staff close-ups, graphics overlays, scoreboards, black or blurred "
        "frames, anything unusable\n"
        "This footage comes from highlight compilations: most rows are open play, so label dribbling, ball control, passes, "
        "runs and 1v1 duels with the matching skill type and keep \"goal\" for the moment the ball is in the net. "
        "Phone-quality or shaky bus, tunnel and dressing-room scenes are still valuable: label them, with a low quality number.\n"
        "Also give quality 1-5 (5 = sharp, steady, clearly framed; 1 = blurry, shaky, obstructed). "
        "Judge only what is visible. Do not identify anyone by face. If unsure use \"reject\" with quality 1.\n"
        "Also give for every row:\n"
        "- view: \"wide\" (players small, much of the pitch), \"medium\", or \"close\" (one or two players fill the frame).\n"
        "- replay: true if the row replays an earlier moment (slow motion, another camera angle of the same action, a replay "
        "logo just before it), else false. A replay without graphics overlays is usable: label what it shows and set replay true.\n"
        "- same_moment: true if the row shows the SAME moment as the row directly above it (the same goal from another angle, "
        "its replay, its celebration, the same dribble continuing), false if a new moment starts. false for the top row.\n"
        "- moment: what happens, at most 12 words, no names (example: \"left-foot curler into the top corner, keeper dives\").\n"
        + tl +
        "Return JSON only, exactly: {\"rows\":[{\"id\":\"<row id>\",\"shot_type\":\"<type>\",\"quality\":<1-5>,"
        "\"view\":\"wide|medium|close\",\"replay\":false,\"same_moment\":false,\"moment\":\"<text>\""
        + (",\"target\":\"yes|no|unsure|none\"" if tl else "") + "}]} "
        "with exactly these ids, once each: " + json.dumps(ids)
    )


def _flag(v: object) -> bool:
    return v is True or str(v).strip().lower() in ("true", "yes", "1")


def parse_answer(text: str | None, ids: list[str], types: set[str]) -> dict[str, tuple[str, int, dict]]:
    """Validate a model answer. Returns {row_id: (shot_type, quality, info)} for rows that were answered sensibly.
    info (v2) = {view, replay, same_prev, moment}; a missing or odd value is simply left out (old-style answers still work)."""
    if not text:
        return {}
    try:
        data = json.loads(re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip())
        items = data["rows"] if isinstance(data, dict) else data
    except (ValueError, KeyError, TypeError):
        return {}
    out: dict[str, tuple[str, int, dict]] = {}
    for it in items if isinstance(items, list) else []:
        try:
            rid = str(it["id"])
            if rid not in ids or rid in out:
                continue
            typ = str(it.get("shot_type", "reject"))
            typ = typ if typ in types or typ == "reject" else "unclassified"
            q = max(1, min(5, int(round(float(it.get("quality", 3))))))
            view = str(it.get("view", "")).strip().lower()
            info = {"view": view if view in se.VIEWS else None, "replay": _flag(it.get("replay")),
                    "same_prev": _flag(it.get("same_moment")) and rid != ids[0], "moment": se.clean_text(it.get("moment"))}
            tg = str(it.get("target", "")).strip().lower()
            if tg in se.TARGETS:
                info["target"] = tg
            out[rid] = (typ, q, info)
        except (KeyError, TypeError, ValueError):
            continue
    return out


def classify_sheet(ask: Callable[..., Any], sheet: Path, ids: list[str], types: list[str],
                   why: list[str] | None = None, target: dict | None = None,
                   src: str | None = None) -> dict[str, tuple[str, int, dict]]:
    """Ask for one sheet (2 attempts). `why` collects a short reason for every failed attempt."""
    prompt = build_prompt(ids, types, target, src)
    for attempt in (1, 2):
        try:
            text, model = ask("vision", prompt, images=[str(sheet)], json_mode=True, timeout=120)
        except Exception as exc:  # never let one sheet kill the run
            log.warning("sheet %s attempt %d failed: %s", sheet.name, attempt, type(exc).__name__)
            if why is not None:
                why.append(type(exc).__name__)
            continue
        got = parse_answer(text, ids, set(types))
        if got:
            return got
        if why is not None:
            why.append("all_models_failed" if text is None else "unusable_answer")
        log.warning("sheet %s attempt %d: no usable answer", sheet.name, attempt)
    return {}


def usable(labels: dict, min_quality: int) -> dict:
    return {k: v for k, v in labels.items() if v[0] != "reject" and v[1] >= min_quality}


def merge_rows(rows: list[dict], labels: dict[str, tuple], min_quality: int,
               events: dict[str, tuple[str, str]] | None = None, targets: dict[str, str | None] | None = None) -> list[dict]:
    """Rows -> catalog segments. Contiguous rows of one camera shot with the same type, event, role and target answer are
    merged (quality = minimum). v2: each segment carries event, role, view, moment and target when known. Rows of other
    players (target "no") stay in the catalog file, marked; the planner removes them (shot_events.target_filter)."""
    segs: list[dict] = []
    events = events or {}
    targets = targets or {}
    for r in sorted(rows, key=lambda r: (r["src"], r["s"])):
        lab = labels.get(r["id"])
        if not lab or lab[0] == "reject" or lab[1] < min_quality:
            continue
        typ, q = lab[0], lab[1]
        info = lab[2] if len(lab) > 2 else {}
        ev, role = events.get(r["id"], (None, None))
        tg = targets.get(r["id"])
        last = segs[-1] if segs else None
        if (last and last["source_video_file"] == f"{r['src']}.mp4" and last["shot_type"] == typ
                and last["_shot"] == r["shot_start"] and abs(r["s"] - last["end"]) <= 0.06
                and last.get("event") == ev and last.get("role") == role and last.get("target") == tg):
            last["end"] = round(r["e"], 3)
            last["quality"] = min(last["quality"], q)
            if not last.get("view") and info.get("view"):
                last["view"] = info["view"]
            if not last.get("moment") and info.get("moment"):
                last["moment"] = info["moment"]
        else:
            seg = {"source_video_file": f"{r['src']}.mp4", "start": round(r["s"], 3), "end": round(r["e"], 3),
                   "shot_type": typ, "quality": q, "_shot": r["shot_start"]}
            for k, v in (("event", ev), ("role", role), ("view", info.get("view")), ("moment", info.get("moment")), ("target", tg)):
                if v:
                    seg[k] = v
            segs.append(seg)
    for s in segs:
        shot = s.pop("_shot", None)
        if shot is not None:
            s["shot"] = round(float(shot), 2)          # v4 (testing): id of the camera shot (its start time); planner and repair use it
    return segs


def run(shots_dir: Path, srcs: list[str], template: dict, ask: Callable[..., Any],
        min_quality: int = 3, workers: int = 3, retry_rounds: int = 0,
        sleep: Callable[[float], Any] | None = None,
        wait_hint: Callable[[], float | None] | None = None, target: dict | None = None) -> tuple[list[dict], dict]:
    """Label every sheet. Sheets that got (almost) no answer are asked again after a wait, up to `retry_rounds`
    times, so a short Gemini quota or busy spell does not leave the whole catalog empty."""
    types = taxonomy(template)
    jobs, all_rows = [], []
    for src in srcs:
        rp = shots_dir / f"{src}_rows.json"
        if not rp.exists():
            log.warning("no rows file for %s", src)
            continue
        rows = json.loads(rp.read_text(encoding="utf-8"))
        all_rows += rows
        for k in range(0, len(rows), PER_SHEET):
            sheet = shots_dir / f"{src}_sheet_{k // PER_SHEET:02d}.jpg"
            chunk = rows[k:k + PER_SHEET]
            if sheet.exists():
                jobs.append((sheet, [r["id"] for r in chunk], src))
            else:
                log.warning("missing sheet %s", sheet.name)
    labels: dict[str, tuple[str, int]] = {}
    why: list[str] = []
    got_by_sheet: dict[Path, int] = {}

    def weak(j: tuple[Path, list[str]]) -> bool:
        return got_by_sheet.get(j[0], 0) < max(1, len(j[1]) // 2)

    def label_jobs(todo: list, nworkers: int) -> None:
        with ThreadPoolExecutor(max_workers=max(1, nworkers)) as ex:
            for j, res in zip(todo, ex.map(lambda j: classify_sheet(ask, j[0], j[1], types, why, target, j[2]), todo)):
                if len(res) > got_by_sheet.get(j[0], 0):
                    got_by_sheet[j[0]] = len(res)
                    labels.update(res)

    label_jobs(jobs, workers)
    pending = [j for j in jobs if weak(j)]
    rounds_used = 0
    while pending and rounds_used < retry_rounds:
        hint = wait_hint() if wait_hint else 0.0
        if hint is None:          # no AI tier exists at all (no key, blocked): waiting cannot help
            break
        rounds_used += 1
        wait = min(240.0, max(30.0, hint + 5.0))      # long enough to outlast a 15 min circuit-breaker cooldown over a few rounds
        log.warning("%d sheet(s) unanswered: waiting %.0fs, retry round %d/%d", len(pending), wait, rounds_used, retry_rounds)
        (sleep or time.sleep)(wait)
        label_jobs(pending, min(2, workers))
        pending = [j for j in jobs if weak(j)]
    ev_stats: dict = {}
    tmap: dict | None = {} if target and target.get("player") else None
    events = se.assign(all_rows, usable(labels, min_quality), srcs, ask,
                       set(template["constraints"].get("skill_types", [])), ev_stats, tmap)
    segs = merge_rows(all_rows, labels, min_quality, events, tmap)
    if tmap is not None:
        tsec: dict[str, float] = {}
        for g in segs:
            k = g.get("target") or "no_answer"
            tsec[k] = round(tsec.get(k, 0.0) + g["end"] - g["start"], 1)
        ev_stats["target"] = {"player": target["player"], "seconds": dict(sorted(tsec.items()))}
    seconds: dict[str, float] = {}
    for s in segs:
        seconds[s["shot_type"]] = round(seconds.get(s["shot_type"], 0.0) + s["end"] - s["start"], 1)
    rejected = sum(1 for v in labels.values() if v[0] == "reject")
    lowq = sum(1 for v in labels.values() if v[0] != "reject" and v[1] < min_quality)
    row_s = round(sum(r["e"] - r["s"] for r in all_rows), 1)
    stats = {"rows": len(all_rows), "labelled": len(labels), "sheets": len(jobs), "segments": len(segs),
             "rejected_rows": rejected, "too_low_quality_rows": lowq, "row_seconds": row_s,
             "seconds_by_type": dict(sorted(seconds.items())),
             "sheets_unanswered": len(pending), "retry_rounds": rounds_used, "fail_reasons": dict(Counter(why)), **ev_stats}
    return segs, stats


def load_target(path: str | None) -> dict | None:
    """The target player from identify (analysis/identity.json "target"), or None when unknown or unreadable."""
    try:
        t = json.loads(Path(path).read_text(encoding="utf-8")).get("target") if path else None
    except (OSError, ValueError, AttributeError):
        return None
    return t if isinstance(t, dict) and t.get("player") else None


def _router_module() -> Any:
    sys.path.insert(0, str(HERE.parent / "autonomy"))
    try:
        import gemini_router as G  # type: ignore
        return G
    except Exception as exc:  # noqa: BLE001
        log.warning("gemini_router unavailable (%s)", type(exc).__name__)
        return None


def _router_ask() -> Callable[..., Any] | None:
    G = _router_module()
    return G.ask if G else None


def event_summary(events: list[str], top: int = 8) -> list[str]:
    """Router events without their time stamp, counted: '14 x model: quota/rate limit (429) -> next tier'."""
    c = Counter(re.sub(r"^\d\d:\d\d:\d\d ", "", e)[:110] for e in events)
    return [f"{n} x {msg}" for msg, n in c.most_common(top)]


def main(argv: list[str] | None = None, ask: Callable[..., Any] | None = None,
         sleep: Callable[[float], Any] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--template", default="config/master_rendering_template.json")
    ap.add_argument("--shots-dir", default="/home/claude/work/shots")
    ap.add_argument("--sources", nargs="+", required=True, help="source stems, e.g. s01 s02")
    ap.add_argument("--out", default="/home/claude/work/analysis/shot_catalog.json")
    ap.add_argument("--min-quality", type=int, default=2)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--retry-rounds", type=int, default=5, help="waits and asks again for unanswered sheets (router only)")
    ap.add_argument("--identity", default=None, help="identify result with the target player (default: identity.json next to --out)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stderr)
    try:
        tpl = core.load_template(args.template)
    except core.PlanError as exc:
        log.error("%s", exc)
        return 2
    G = None
    if ask is None:
        G = _router_module()
        ask = G.ask if G else None
    target = load_target(args.identity or str(Path(args.out).with_name("identity.json")))
    log.info("Target player: %s", f"{target['player']} (numbers {target.get('numbers') or '-'}, shirt names "
             f"{target.get('shirt_names') or '-'})" if target else "unknown, rows are not checked for the player")
    rounds = args.retry_rounds if (G is not None or sleep is not None) else 0      # an injected asker (tests) never waits unless it brings its own sleep
    if ask is None:
        segs, stats = [], {"rows": 0, "labelled": 0, "sheets": 0, "segments": 0, "seconds_by_type": {}}
        log.warning("No AI available: writing an EMPTY catalog (planner will be content-blind)")
    else:
        segs, stats = run(Path(args.shots_dir), args.sources, tpl, ask, args.min_quality, args.workers,   # CLI default is 2 (phone-quality intro scenes count)
                          retry_rounds=rounds, sleep=sleep, wait_hint=getattr(G, "wait_hint", None), target=target)
        if G is not None and getattr(G, "EVENTS", None):
            stats["ai_events"] = event_summary(list(G.EVENTS))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(segs, indent=1), encoding="utf-8")
    print("CATALOG " + json.dumps(stats), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
