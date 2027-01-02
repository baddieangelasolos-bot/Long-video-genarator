# Map: which files to open for which job

Open only the row you need. For a long file: `grep -n` the function first, then print that range.

## How a run flows
```
Drive -> fetch_drive -> inventory -> identify -> scan -> shots + labels -> brain plan -> render -> qa
      -> watermark -> end screen -> upload to Drive -> mail with pipeline-logs.zip
```
`autonomy/run_pipeline.py` runs the stages; `autonomy/mechanic.py` retries failed ones.

## Job -> files
| Job | Read or change | Tests |
|---|---|---|
| Which clips are chosen: repeats, intro, main, outro | `scripts/script_planner.py` (`load_catalog`, `build_prompt`, `MAX_CATALOG_LINES`), `scripts/catalog_tools.py` (`balanced_sample`), `scripts/comp_rules.py` (`check`), `scripts/timeline_core.py` (`validate`, `repair`, `_fit_to_budget`), `scripts/plan_repair.py`, `scripts/random_pick.py` (draw among equal clips) | `test_v3_rules`, `test_repair_regression`, `test_pipeline` |
| Labels, wrong player, moments | `scripts/classify_shots.py` (`merge_rows`), `scripts/shot_events.py`, `autonomy/ai_director.py` | `test_v2_detailed_labels`, `test_v31_labelling`, `test_target_player`, `test_outro_tunnel` |
| Flashes, bad cuts, repeated footage | `pipeline/fullscan.py`, `pipeline/cutq.py` (`cuts`, `dissolves`), `pipeline/shots.py`, `scripts/dup_scan.py` | `test_dissolve` |
| Picture, sound, encoding | `scripts/render_video.py` (`render_clip`), `claude/skills/video-render/SKILL.md` | `test_pipeline` |
| Watermark | `autonomy/watermark_overlay.py` | `test_watermark`, `test_gs_watermark.js` |
| End screen | `autonomy/end_screen.py` | `test_end_screen`, `test_gs_endscreen.js` |
| Models, quota, halt mails | `autonomy/gemini_router.py` (`CHAINS`), `autonomy/free_providers.py`, `script_planner.py` (`MODEL_FALLBACK_CHAIN`), `scripts/brain_guard.py`, `docs/FALLBACK_CHAINS.md` | `test_brain_rule`, `test_fallback_chains` |
| Drive and Apps Script | `autonomy/fetch_drive.py`, `autonomy/drive_export.py` (Drive file name: `drive_title`), `apps-script/Code.gs` (`freeName_`) | `test_drive_name`, `test_gs_*.js`, `test_deploy_workflow` |
| Transition effects (branch `v7-effects-testing`) | `config/effects.txt`, `scripts/transitions.py`, `scripts/effects_plan.py`, `docs/EFFECTS.md` | `test_effects` |
| Mails and reports | `autonomy/email_logs.py`, `autonomy/render_report.py`, `scripts/plan_report.py`, `scripts/label_health.py` | `test_email_logs`, `test_render_report` |
| Rules the brain follows | `config/master_rendering_template.json` (change only if the owner says so), `docs/RENDERING_TEMPLATE.md` | |
| Old render path (rarely needed) | the rest of `pipeline/`, `known_good/` | |

## Reading a run
- Gmail search `filename:pipeline-logs.zip`; download with the message id and file name only (do not open the thread).
- In the zip: `build/timeline.json` (chosen clips), `analysis/shot_catalog.json` (all labelled clips), `shots/<s>_rows.json`, `build.log` (grep it, never print it).

More detail when needed: [BLUEPRINT.md](BLUEPRINT.md).
