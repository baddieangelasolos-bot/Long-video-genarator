# How the workflow works (master path): files, steps and usage

> Start with [README.md](README.md) (index of all docs). The rulebook the brain follows is in [RENDERING_TEMPLATE.md](RENDERING_TEMPLATE.md). Every change since v3 is recorded in [VERSION_HISTORY.md](VERSION_HISTORY.md). The current version is workflow v2 (permanent), on `main`.

## What each file does
| File | Role |
|---|---|
| `config/master_rendering_template.json` | Permanent rulebook + schema + measured pacing from the reference edit. The only place numbers live. |
| `scripts/timeline_core.py` | The sandbox: probes media, computes section budgets, validates, repairs. Shared by planner and renderer. |
| `scripts/script_planner.py` | Gemini fills the timeline with the whole master template in the prompt. v5: the brain is the whole 17-name chain (see v5). Every answer is repaired + validated. In the workflow (`--strict-brain`) there is no offline fallback: see v4. |
| `scripts/brain_guard.py` | v4: reads Gemini errors, computes when a model is usable again, builds the BRAIN UNAVAILABLE report. |
| `scripts/classify_shots.py` | Gemini labels the pipeline's contact-sheet rows with the template's shot types and writes `analysis/shot_catalog.json`. Workflow v2: also view, replay flag and a short description per row. |
| `scripts/shot_events.py` | Workflow v2: groups the labelled rows into numbered moments (`goal_1` with its live shot, replays, reactions and own celebration; `skill_n`, `chance_n` ...). |
| `scripts/plan_repair.py` | The content-aware repair steps of `timeline_core.repair()`: a shot that contradicts the catalog is relabelled, moved inside its segment or dropped. |
| `scripts/label_health.py` | Turns the labelling statistics and the plan report into notices, unsolved problems and suggestions for the mails. |
| `scripts/comp_rules.py`, `catalog_tools.py`, `dup_scan.py`, `offline_planner.py`, `plan_report.py` | v3: composition rules, balanced prompt sample, repeated-footage scan, no-AI planner, footage and plan report mail. |
| `scripts/render_video.py` | Validates again, renders 1920x1080 / 60 fps / CRF 18 / slow, optional beat snap, verifies the MP4. |

## Run locally
```bash
pip install -r requirements.txt            # plus: apt install ffmpeg
export GEMINI_API_KEY=...                   # never commit it
python scripts/script_planner.py --sources-dir work/src --music work/music.m4a \
       [--catalog work/shot_catalog.json] --out work/timeline.json
python scripts/render_video.py  --sources-dir work/src --music work/music.m4a \
       --timeline work/timeline.json --out work/final.mp4 [--beat-snap] [--no-letterbox]
python -m unittest discover -s tests -p test_pipeline.py        # 39 tests, Gemini mocked (needs librosa for the beat-snap test)
python -m unittest discover -s tests -p test_repair_regression.py   # 5
python -m unittest discover -s tests -p test_v3_rules.py            # 14
python -m unittest tests.test_v31_labelling tests.test_email_logs tests.test_brain_rule tests.test_v52_fixes tests.test_v2_detailed_labels   # 16, 5, 36, 4, 11
PYTHONPATH=autonomy python tests/test_router_video.py              # 6
```
Exit codes (both scripts): `0` ok, `2` setup/input error, `3` needs more source video (planner), `4` no valid plan / render failed.

## How it runs in the normal "Run workflow" (wired into `autonomy/run_pipeline.py`)
The master path is ON by default when `config/master_rendering_template.json` exists. `MASTER_RENDER=0` restores the old path.
```
prepare > fetch > inventory > identify > scan > plan > master_plan > watermark_prep > master_render > qa > verify_output > end_screen > export
```
- `end_screen` (optional): adds the player's end screen clip after the music-timed video, see `autonomy/end_screen.py` and [VERSION_HISTORY.md](VERSION_HISTORY.md).
- `plan`: `shots.py` + `shots2.py` (cuts and contact sheets), then `classify_shots.py` (Gemini labels, repo router with real model ids).
- `master_plan`: `script_planner.py --strict-brain` (brain chain, validated, no offline fallback). Exit 3 becomes a HALTED mail "NEEDS MORE SOURCE VIDEO"; exit 5 becomes a HALTED mail "Gemini brain unavailable - run again after <time>" (v4).
- `watermark_prep` (optional): downloads and keys the green-screen watermark image of the Drive folder `Watermark` (`autonomy/watermark_overlay.py`); `master_render` then blends it on every clip (Overlay 70 percent). Missing image = no watermark and a notice.
- `master_render`: `render_video.py --no-beats`, writes `build/<Player>_Highlights.mp4` and `pipeline/edl.json` (for `qa.py`); config fps is set to 60.
- Skipped in master mode: beat grid, style, style_ai, known-good replay, edl, watermark, cards, grade, old render, assemble.
- The old `_guard` min-clip / wide-share checks are replaced by the template validator (the owner template allows a 0.6 s opener).
- `ref.mp4` is never used as footage. Encoder overrides are `LVG_RENDER_PRESET` / `LVG_RENDER_CRF` only (tests); the workflow's `RENDER_PRESET` is ignored here.
- Not in the new renderer: logo masking and per-source colour grading. No text is ever drawn.

- If Gemini labelled fewer than 90% of the shots and the labelled plan cannot be built, the run continues with a content-blind plan and the mail says so, instead of falsely asking for more footage.
- The render step logs `clip n/N done` lines, so the Actions log never looks frozen.

## Shot catalog
Without labels the planner is **content-blind**: structure and pacing follow the template but scene choice is random.
`classify_shots.py` writes `[{"source_video_file","start","end","shot_type","quality"}]` (quality 2 or better since v3, contiguous
same-type rows merged). If Gemini is unreachable the run continues content-blind and the mail says so.
Workflow v2 adds optional fields per segment: `event` (for example `goal_1`), `role` (live, replay, celebration, reaction),
`view` (wide, medium, close) and `moment` (a short description). The planner reads a v1 catalog unchanged.

## Security
Read-only token, `GEMINI_API_KEY` only in the pipeline step, owner-only job, public repo never uploads the MP4 or raw logs.

## Where to read more
- The rulebook and limits the brain follows: [RENDERING_TEMPLATE.md](RENDERING_TEMPLATE.md)
- What changed in which version (v3 to v5.2 and workflow v2): [VERSION_HISTORY.md](VERSION_HISTORY.md)
- Setting it up, secrets, Drive folders, reading the mails: [SETUP_GUIDE.md](SETUP_GUIDE.md)
- What works today and what is open: [STATUS.md](STATUS.md)
