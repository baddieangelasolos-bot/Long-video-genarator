# Blueprint of the repository

For the rules the brain follows see `docs/RENDERING_TEMPLATE.md`; for every change record see `docs/VERSION_HISTORY.md`; for the step-by-step usage see `docs/HOW_IT_WORKS.md`. This page is the map.

## 1. What a run does (workflow `ingest-drive`, file `.github/workflows/ingest_drive.yml`)
Started by hand (`workflow_dispatch`; inputs `tag`, `files_json`, `purge_all`; only the repository owner can start it; one run at a time; job limit 360 minutes). `autonomy/run_pipeline.py` runs these stages under the Mechanic:

| Stage | Code | What happens |
|---|---|---|
| prepare | `run_pipeline.py` | work folders `/home/claude/work/{src,shots,analysis,build}` |
| fetch | `autonomy/fetch_drive.py` | asks the Apps Script web app what is in the Drive folders, downloads clips (newest 12), the newest music and the optional reference, byte-exact; renames clips `s01.mp4`, `s02.mp4` ... |
| inventory | `pipeline/inventory.py` | length, size, fps of every file |
| identify | `autonomy/ai_director.py` | Gemini reads visible text cues (never faces): player, club, shirt number and name, kit colours. Backups: file names, `autonomy/overrides.json` |
| scan | `pipeline/fullscan.py`, `scripts/dup_scan.py` | frame-to-frame differences (`full_<s>.npy`), frame hashes (`hash_<s>.npz`), dissolve data (`gradual_<s>.npz`), repeated footage found and excluded |
| plan | `pipeline/shots.py`, `shots2.py`, `scripts/classify_shots.py`, `scripts/shot_events.py` | cut each source into camera shots (dissolves and fades left out) and 8-row contact sheets; Gemini vision labels every window (type, quality, view, replay, description, target player yes/no/unsure/none); windows are grouped into numbered moments (`goal_1` ...) -> `analysis/shot_catalog.json` |
| master_plan | `scripts/script_planner.py --strict-brain` | removes other players' footage, then **the brain** (Gemini, model chain, whole master template in the prompt) writes `build/timeline.json`; `timeline_core.py`, `plan_repair.py`, `comp_rules.py` repair and validate it; no valid plan = the run stops (exit 5) and no video is made |
| master_render | `scripts/render_video.py` | FFmpeg renders every clip frame-exactly (`-ss` before `-i`, re-encode), joins them, adds the music (limiter, fade) -> `build/<Player>_Highlights.mp4` |
| qa | `pipeline/qa.py` | frame count, cut checks, audio level |
| verify_output | `run_pipeline.py` | size, fps and length must match the plan |
| watermark_prep (optional) | `autonomy/watermark_overlay.py` | downloads the green-screen image of Drive `Watermark`, keys it, writes `build/watermark/watermark_blend.png`+`.json`; `master_render` (`render_video.py --watermark`) blends it (Overlay 70 percent) inside every clip's own encode, boxes only; the end screen never gets it |
| end_screen (optional) | `autonomy/end_screen.py` | adds the player's end screen clip (Drive `End screen/<player>`, default folder for other players) after the music-timed video, outside the music time |
| export | `autonomy/drive_export.py` | uploads to Drive `outputs` through the Apps Script as `player + song` (2, 3... if taken; branch name added off `main`) |
| after every run | `autonomy/email_logs.py` | mails `pipeline-logs.zip` (secrets removed) |

## 2. Folder map
| Path | Contents |
|---|---|
| `config/master_rendering_template.json` | **the owner's master rendering template** (rules, limits, schema, pacing, render settings). Changed only when the owner says so. |
| `scripts/` | master path: `script_planner.py` (brain), `timeline_core.py` (rules, validate, repair), `plan_repair.py`, `comp_rules.py`, `brain_guard.py` (quota and error reading, halt mail), `classify_shots.py`, `shot_events.py` (moments, target-player filter), `catalog_tools.py`, `dup_scan.py`, `plan_report.py`, `label_health.py`, `offline_planner.py` (no-AI fallback), `render_video.py` |
| `autonomy/` | runner side: `run_pipeline.py`, `mechanic.py` (self-healing), `gemini_router.py` (model tiers, cooldowns), `free_providers.py`, `model_check.py`, `fetch_drive.py`, `end_screen.py`, `drive_export.py`, `ai_director.py`, `email_logs.py`, `trigger_ingest.py`, `overrides.json` (optional player/club/number/shirt name), and old-path pieces (`ai_planner.py`, `apply_known_good.py`, `finalize.py`, `make_cards.py`, `goals.json`) |
| `pipeline/` | scanning and cutting (`fullscan.py`, `cutq.py`, `shots.py`, `shots2.py`), `qa.py`, and the old render path (`beatgrid.py`, `edl.py`, `render.py`, `assemble.py`, `grade_fit.py`, `measure_grade.py`, `watermark.py`, `analyze_reference.py`, `ai_router.py`, `style_profile.json`, `config.json`) used only with `MASTER_RENDER=0` |
| `known_good/` | a stored plan for one old input set (old path only) |
| `security/` | secret scanner (`scan_secrets.py`), report, allowlists, remediation |
| `.github/workflows/` | `ingest_drive.yml` (the video), `deploy_apps_script.yml` (Apps Script auto-deploy), `security-guard.yml` (scan on push and weekly), `security-remediate.yml` (owner-only clean-up), `claude-control.yml` (owner-only file commands for automation) |
| `tests/` | unit and end-to-end tests; Gemini is mocked |
| `docs/` | all documents (`docs/README.md`) |
| `apps-script/` | `Code.gs` = the one copy of the Google Apps Script (tests read it); `pick_deployment.py`; a push that changes it runs the workflow `Deploy to Google Apps Script` (clasp) which updates the real project |
| `claude/` | this briefing for Claude |

## 3. Data that moves between stages
- `analysis/identity.json`: player, club, `target` (numbers, shirt names, kit per source).
- `analysis/shot_catalog.json`: a list of segments `{source_video_file, start, end, shot_type, quality, event, role, view, moment, target}` (v2). Contiguous rows of one camera shot with the same type, event, role and target merge. A window the brain plans must sit inside one segment of the same type (`E-CATALOG`).
- `build/timeline.json`: `_planner` (model used, slot, every attempt, repairs, warnings), `_report`, `timeline` (the shots: `shot_id, section, shot_type, source_video_file, trim_start, duration, speed_multiplier, transition`).
- `shots/<s>_rows.json` and `<s>_sheet_NN.jpg`: the labelling input.
- Logs: `build.log` (every stage), `alerts.log` (every mail).

## 4. Models
Full lists: `docs/FALLBACK_CHAINS.md` (keep it current with the code). Render report after the end screen: `autonomy/render_report.py` (read-only).
- **Brain** (`script_planner.MODEL_FALLBACK_CHAIN`, 18 names, Gemini only): `gemini-4-helium`, `gemini-4-hydrogen`, `gemini-3.8-flash`, then the older order. Names the key does not serve are skipped. Per request 180 s; the whole planning step has a 45-minute budget.
- **Router** (`autonomy/gemini_router.py`, `CHAINS`, one per step): `identify`, `vision` (labelling and the old path), `json` (moment grouping), `reason` (the Mechanic), `video` (reference video, Gemini only). Groq and Kilo entries (`groq:...`, `kilo:...`) are served by `autonomy/free_providers.py` and used only when their key is set.
- Workflow `model-check` (manual, `autonomy/model_check.py`) lists and tests the free models with the real keys.

## 5. Secrets and switches
Repository secrets: `GEMINI_API_KEY` (required), `GROQ_API_KEY` and `KILO_API_KEY` (optional free models; the workflows also accept a few other spellings), `APPS_SCRIPT_URL` and `WEBHOOK_TOKEN` (status mails and Drive upload), `MAIL_USER`, `MAIL_APP_PASSWORD`, `MAIL_TO` (the log mail), `BUILTIN_FILES_JSON` (optional). Runner switches: `MASTER_RENDER` (default 1), `USE_AI`, `PLANNER_BUDGET_MIN`, `GEMINI_API_VERSION`, `GEMINI_MAX_TIERS`, `ALLOW_OFFLINE_PLANNER`, `EMAIL_LOGS_ALWAYS`, `FETCH_MAX_SOURCES` (see `docs/SETUP_GUIDE.md`).

## 6. Drive layout
`resources/source video` (clips), `resources/audio file` (music), `resources/reference videos` (optional), `outputs` (the finished `<Player>_Highlights.mp4`).

## 7. Mails (subjects start with `[Video pipeline]`)
`SUCCESS` or `SUCCESS WITH WARNINGS`; `Footage and plan report`; `Suggestions after this run (nothing applied)`; `HALTED: Gemini brain unavailable - run again after <time>`; `HALTED: needs you`; `CRASHED` / `FAILED - logs attached`; `Run logs attached (...)` (with `pipeline-logs.zip`).

## 8. Tests (where to look)
`test_pipeline` (end to end with real FFmpeg, Gemini mocked), `test_brain_rule` (chain, quota, halt, router, log mail), `test_repair_regression`, `test_v3_rules` (composition rules), `test_v31_labelling`, `test_v2_detailed_labels` and `test_target_player` (moments and the target player), `test_v52_fixes` (audio ceiling), `test_email_logs`, `test_dissolve`, `test_router_video.py`, `test_fetch`, `test_export*`, `test_autopatch`, `test_gs_v2.js` and `test_gs_list.js` (Apps Script).

## 9. Conventions
Python 3, type hints, small pure functions with a docstring that says why. Rules live in the template or in named constants, never as magic numbers in the middle of code. Every rule has an id (`E-` error, `W-` warning, `C-` composition). Every change has a test and a record in `docs/VERSION_HISTORY.md`.

After the brain's plan is accepted, `scripts/random_pick.py` draws at random among equal clips (same scene, role, player mark and quality tier); every candidate is listed in `build/candidates.log`, the draws are `PICK` lines in the build log and `_planner.random_pick` in `timeline.json`.
