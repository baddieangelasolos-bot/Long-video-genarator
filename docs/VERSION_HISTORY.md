# Version history and change records

The owner and the code count versions in two ways. This page keeps both in one place.

- **Workflow versions** (owner naming): v1 was everything up to 28 Nov 2026 and is retired. **v2 is the current, permanent version** (since 14 Dec 2026), on `main`.
- **Master path versions** (v3, v3.1, v4, v5, v5.1, v5.2): the numbered steps the code went through. They are all part of the current version; workflow v2 is master path v5.2 plus the detailed labelling and target-player changes.

## Summary

| Version | Date | What changed | State |
|---|---|---|---|
| old render path | up to 9 Nov 2026 | first complete pipeline (beat grid, style, grading, old renderer); still in the code as `MASTER_RENDER=0`, not used by default | kept, not default |
| master path v3 | Nov 2026 (date not recorded) | skills lead the main part, intro scenes, celebration only after goals, no repeated footage, footage and plan report | in current version |
| v3.1 | Nov 2026 (date not recorded) | labelling that survives a busy Gemini, honest mails, log mail after every run | in current version |
| v4 | Nov 2026 (date not recorded) | brain rule: only the best models plan, otherwise stop and wait; halt mail with the time to run again | in current version |
| v5 | 26 Nov 2026 | whole master template in the brain prompt, 17-model fallback chain, Dhaka time in mails | in current version |
| v5.1 | 28 Nov 2026 | `gemini-4-hydrogen` is the primary model | in current version |
| v5.2 | 28 Nov 2026 | three fixes from the 27 Nov run logs (API version, audio ceiling, QA audio rule) | in current version |
| workflow v2, detailed labelling | 29 Nov 2026 | numbered moments (goal_1 with its replays and own celebration), view / replay / description per window | **current** |
| workflow v2, target player only | 1 Dec 2026 | only the target player's clips are used | **current** |
| workflow v2 permanent | 14 Dec 2026 | owner decision: the current version stays; earlier versions are retired | **current** |
| docs reorganised | 18 Dec 2026 | docs folder sorted, this history and the template page added, no code changed | - |
| claude folder added | 20 Dec 2026 | `claude/` (rules, handover, autonomy, access, blueprint, knowledge, update protocol, rebuilding prompt, start prompts) and `CLAUDE.md`, so a new Claude chat can continue the work; no code changed | - |
| end screen | 23 Dec 2026 | the player's end screen clip from the Drive folder `End screen` is added after the music-timed video (outside the music time): Ronaldo, Neymar, Messi, Lamine Yamal, others use `Default or other player`; Apps Script change (paste and redeploy) | **current** |
| watermark | 26 Dec 2026 | the owner's green-screen watermark image (Drive folder `Watermark`) is keyed and blended (Overlay, 70 percent) on every clip, except the end screen; Apps Script change (the workflow deploys it) | **current** |
| watermark placement and key fix | 27 Dec 2026 | the 26 Dec version stretched the whole image over the frame (huge lettering in the middle) and kept its soft shadow as dark green; now 169 px wide at the bottom centre like the owner's CapCut project, shadow black, no green left | **current** |
| no box, any watermark, render report | 27 Dec 2026 | the pale box around the lettering (RGB round trip of the patch) is gone; transparent PNG, blue screen and video watermarks work; read-only report on every video (MediaInfo, PySceneDetect) | **current** |
| Apps Script auto-deploy | 23 Dec 2026 | `apps-script/Code.gs` is the one copy; workflow `Deploy to Google Apps Script` (clasp) updates the Apps Script project and its web app deployment; the copy moved from `docs/Code_v2_upload.gs` | **current** |
| claude folder updated | 23 Dec 2026 | end screen, Apps Script copy rule, short-reply and context rules, arrival-clip change; no code changed by this entry | - |
| arrival clips stay on "unsure" | 22 Dec 2026 | bus, tunnel and dressing-room clips are no longer dropped when Gemini cannot confirm the target player; only "no" removes them | **current** |
| end screen picture fix | 26 Dec 2026 | the end screen was joined with a different video time base, so only its sound played (runs of 24 and 25 Dec); the join now matches it and checks the picture length | **current** |
| fallback chains, Groq and Kilo | 26 Dec 2026 | a chain per step over Gemini, Groq and Kilo ([FALLBACK_CHAINS.md](FALLBACK_CHAINS.md)); Gemini Helium is the brain's first model; Helium and Hydrogen are last for labelling; manual workflow `model-check` | **current** |
| claude folder updated | 28 Dec 2026 | handover for a new chat: the glitch (a dissolve inside a source clip) is diagnosed, not yet fixed | docs only |
| glitch fix (source dissolves) | 29 Dec 2026 | a cross-dissolve or fade inside a source clip is cut out before labelling, so no clip can flash the next scene | in current version |
| push method | 29 Dec 2026 | owner rule: git with his GitHub token first, the Make bridge as backup; docs and claude folder updated, no code changed | - |
| claude folder | 30 Dec 2026 | MAP.md and TODO.md added, shorter reading order, context rules; no code changed | - |
| random pick + Drive names | 2 Jan 2027 | code draws at random among equal clips (`scripts/random_pick.py`, candidates in `build/candidates.log`); Drive name is `player + song`, numbered if taken, branch name added off `main`; old branches removed, previous `main` kept as `v1-retired` | **current** |
| claude folder | 2 Jan 2027 | migration: handover, to-do and docs brought up to date; "I wanna migrate" starts the migration automatically | - |
| v7 effects test | 2 Jan 2027 | 12 transition effects chosen by the owner, drawn by code, set in `config/effects.txt` | **testing**, branch `v7-effects-testing` only |

## How to add a record

When something changes, add one row to the summary and one section below: the date, what changed, why (the run or log that showed the problem), the files touched and the test that covers it.

## Records

### v3 rules (skills lead, intro scenes, celebration after goals, no repeats, report)
- **Skills lead main**: `skill_types` (close_skill, semi_close, duel_1v1, run_making, ball_receive_pass, good_pass_chance) must fill at least `skill_share_min_of_main` = 0.5 of main (target about 65 percent). Goals never fill main. Checked by `comp_rules` (C-SKILL); an error for Gemini plans only when the footage allows it, a warning for the offline planner.
- **Intro scenes**: `intro_scene_types` (bus_arrival, player_exit_bus_or_tunnel, dressing_room) are used before fans, celebration or training; the intro opens with the bus when bus footage exists (C-INTRO). Quality 2 (phone footage) is accepted for these.
- **Celebration in main**: allowed only directly after its goal or penalty_goal, same source, within 25 s, 1.2 to 3.0 s, at most one per goal (E-CELEB). Repair drops any other main-part celebration. A goal with no celebration after it gets none.
- **Goals** are built from 2 to 3 short parts in order from one segment, then the optional celebration (M15).
- **No repeated footage** (G7, E-DUP): `dup_scan.py` compares 256-bit frame hashes (2 per second, written by `fullscan.py` as `hash_<src>.npz`) across and inside files. The first copy is kept; later copies go to `analysis/dup_ranges.json` and are cut out of the catalog. Thresholds: `MAX_BITS`, `MIN_RUN`, `SAME_FILE_GAP_S` in `scripts/dup_scan.py`. If the scan fails the run continues and a notice says repeats were not checked.
- **Overlap check** compares each window with the furthest end so far, so a long window that swallows two later ones is caught (E-OVERLAP).
- **Catalog changes**: quality floor 2 on the command line, shots from 1.4 s (was 2.6 s), sharper labelling guide. The prompt sample is balanced round-robin over shot types (up to 360 lines) and carries SUPPLY and MUST lines.
- **Report (G8)**: `plan_report.py` writes the mail "[Video pipeline] Footage and plan report" (footage by type, labelling stats, repeated footage, what each section used, main mix, MISSING / SHORT lines) and the same text goes into the final mail and the notices.

### v3.1 (labelling that survives a busy Gemini, honest mails)
- **Why**: a run labelled 0 of 197 windows (Gemini quota or busy) and still mailed SUCCESS with random scenes. The router cools a failing model for 1 to 15 minutes, so one busy spell could leave every remaining sheet without an answer.
- `classify_shots.py` now asks again for unanswered sheets after a wait (up to 5 rounds, 30 to 240 s, based on `gemini_router.wait_hint()`), counts why sheets failed (`fail_reasons`) and adds the router events of its own process (`ai_events`) to the CATALOG line. `gemini_router.ask` retries a failed model listing once.
- `label_health.py` judges the result: 0 labels or under 50 percent labelled = unsolved problem (mail status SUCCESS WITH WARNINGS), under 90 percent = notice. It also turns the footage report (shortages, repeated footage) into suggestions, so the "Suggestions after this run" mail is no longer empty in the master path.
- `plan_report.py` starts with a WARNING and marks the USED lines `[unverified]` when labelling failed.
- Test: `python -m unittest discover -s tests -p test_v31_labelling.py` (16).
- **Log mail after every run**: `autonomy/email_logs.py` (already the last workflow step, `if: always()`) now mails `pipeline-logs.zip` after every run, not only failures. Subject `[Video pipeline] Run logs attached (SUCCESS | SUCCESS WITH WARNINGS)` or `FAILED - logs attached`. The body lists the key lines (warnings, router failovers, labelling stats, plan report). The zip holds `build.log` (full output of every stage), `alerts.log` (every mail), `analysis/*.json`, `build/timeline.json`, the render report and `shots/*_rows.json`; secrets are replaced by `***`. Needs the `MAIL_USER` and `MAIL_APP_PASSWORD` secrets (the step prints "secrets missing" otherwise). `EMAIL_LOGS_ALWAYS=0` restores failures-only. Test: `tests/test_email_logs.py` (5).

### v4 (brain rule: only the 3 best models plan, otherwise stop and wait)
- **Owner rule**: the video script and plan are made only by `script_planner.BRAIN_MODELS` = the first 3 models of `MODEL_FALLBACK_CHAIN` (today `gemini-3.8-flash` primary, `gemini-3.6-flash`, `gemini-3.5-flash-lite`). The full 10-name chain and its order are unchanged and kept; identify and shot labelling keep their own router chains (`gemini_router.py`). The master template (`config/master_rendering_template.json`) and the prompt (`build_prompt`) were NOT changed.
- **Patience before giving up**: a busy (5xx, timeout) or rate-limited (429) brain model gets up to 2 more passes, after 20 s then 60 s (longer, max 90 s, if Google's own retry hint says so). A model whose DAILY quota is used up is not asked again.
- **If none of the 3 can plan** (quota, overload, not served for the key, no key): `script_planner.py --strict-brain` writes `analysis/brain_unavailable.json` and exits **5**. `run_pipeline.py` turns that into the HALTED mail `[Video pipeline] HALTED: Gemini brain unavailable - run again after <time>`. No offline video is made. `ALLOW_OFFLINE_PLANNER=1` in the runner environment restores the old offline fallback (the workflow file does not set it).
- **The time in the mail is labelled honestly**: EXACT = Google's retry hint or the documented daily reset at midnight Pacific time (08:00 UTC in winter, 07:00 UTC in summer); SAFE = Google named no quota type (the daily reset is the safe time); SUGGESTION = overload (503, timeout) has no published end time, so about 30 minutes is only a suggestion. The mail shows UTC, Pacific time and a countdown.
- **Log mail names the planner**: `email_logs.py` starts the body with a PLANNING BRAIN block (model that planned the video and its slot, the attempts before it, models not served, player-identification model, labelling result and router events). After a brain halt the subject is `[Video pipeline] BRAIN UNAVAILABLE - run again after <time> - logs attached` and the body starts with the halt report. `build/timeline.json` `_planner` now also holds `model_used`, `brain_models`, `slot`, and each failed attempt carries `http`, `message`, `state`, `at`, `basis`.
- **Limits worth knowing**: identify and labelling use the same Gemini project quota as the planner, so a run that labels many shots on 3.8-flash / 3.6-flash can use up what the planner needs. A run with failed labelling still ends as SUCCESS WITH WARNINGS (content-blind); only the planner is strict.
- Exit codes of `script_planner.py`: 0 ok, 2 setup, 3 needs more source, 4 no valid plan (non-strict), 5 brain unavailable (strict).
- Test: `python -m unittest discover -s tests -p test_brain_rule.py` (29).

### v5 (owner, 26 Nov 2026: master template in the prompt, longer fallback chains, Dhaka time)
- **Master template to the brain**: `build_prompt` now starts the user prompt with `MASTER_TEMPLATE`: the complete `config/master_rendering_template.json` (compact JSON, unchanged), and the system instruction tells the model to follow it. The template file itself was not changed. One line was added to `SECTION_BUDGET_S`: code rejects a section more than 35% off its budget (the v4 test run failed on that).
- **Planner (brain) chain** = `MODEL_FALLBACK_CHAIN`, all 17 names, in order; `BRAIN_MODELS` is the whole chain. The v4 names keep their order; new names: `gemini-4-hydrogen` (slot 4), `gemini-2.5-pro`, `gemini-2.5-flash`, `gemma-4-31b-it`, `gemma-4-26b-a4b-it`, `gemini-flash-latest`, `gemini-flash-lite-latest`. Names the key does not serve are skipped without a call. Every answer must still pass the template rules; if none does, the run stops (exit 5) as in v4.
- **Planner call**: 180 s per request (v4: 75 s, and Google answered 504 DEADLINE_EXCEEDED right at that limit), up to 32768 output tokens. Gemma models get the system text on top of the prompt and no JSON mode; `parse_json` reads the JSON out of their text. The whole planning step has a time budget: `PLANNER_BUDGET_MIN` (default 45); models not reached in time are reported as not tried.
- **Router** (identify, style, labelling, Mechanic consult): up to 16 tiers (`GEMINI_MAX_TIERS`). Order: `USER_PRIORITY` (v4 order kept, `gemini-4-hydrogen` added at slot 4, then 3.1-flash-lite, 2.5-flash-lite, the two Gemma 4 models and the two rolling aliases), then other discovered models newest first, then paid-only models (`PAID_ONLY`: gemini-4-carbon/argon/neon, 3.1-pro, pro-latest, customtools) last. A 429 with `limit: 0` (not in the free tier) cools that model for 6 h. Gemma 4 is allowed (older Gemma, TTS, live, decision, embedding models stay excluded).
- **Dhaka time**: every time in the halt mail and its subject is shown in Dhaka time (UTC+6) first, then UTC and Pacific, e.g. `2026-11-26 13:56 Dhaka (07:56 UTC)`.
- Test: `python -m unittest tests.test_brain_rule` (36).

### v5.1 (owner, 28 Nov 2026: Gemini 4 Hydrogen is the primary)
- `gemini-4-hydrogen` (the strongest free model in the owner's model list) is now slot 1 of the brain chain (`MODEL_FALLBACK_CHAIN`) and tier 1 of every router role (`gemini_router.PRIMARY`): identify, style, labelling and the Mechanic consult (`reason`, where it now comes before the `-pro` models). Every other model keeps its order and moves down one place; `gemini-3.8-flash` is the first fallback. If the key does not serve Hydrogen, or it is busy, the next model takes over as before.

### v5.2 (28 Nov 2026: three fixes from the logs of the 27 Nov run)
- **The 27 Nov run (v5 code, before v5.1) was the first full success of the master path with the brain**: labelling 363 of 363 windows, `gemini-3.8-flash` answered 504 DEADLINE_EXCEEDED at 178 s (the 180 s limit), slot 2 `gemini-3.6-flash` made a valid plan in about 94 s (54 shots, 171.5 s), render 608 s, exported to Drive, run time 47.7 min.
- **Planner API version**: the google-genai SDK 3.x uses Google's v1 API by default. On this key the v1 listing did not include them, so the planner skipped `gemini-3-flash-preview`, `gemini-flash-latest` and `gemini-flash-lite-latest` as "not served", although v1beta (the router's API) serves them and two of them answered labelling sheets in the same run. `script_planner.API_VERSION` is now `v1beta` (environment `GEMINI_API_VERSION` overrides it). The chain, its order, the prompt and the template are unchanged.
- **Audio ceiling**: FFmpeg's `alimiter` has "auto level" on by default, which scales the limited signal back up to full scale, so the template's `limiter` 0.89 (-1 dB) ended at 0.0 dB (QA: 32726 samples at 0 dB). `render_video.concat_and_mux` now sets `level=disabled`; the template value is unchanged. A full-scale test tone now ends at about -0.7 dB after AAC (sandbox FFmpeg 6.1; it was 0.0 dB with auto level on).
- **QA audio rule**: `pipeline/qa.py` flags `audio at full scale (clipping risk)` only when the peak reaches -0.1 dB. The old rule also fired on any sample above -1 dB, which the template's own ceiling plus normal AAC overshoot always produces on loud music.
- Test: `python -m unittest tests.test_v52_fixes` (4; the audio tests render a short clip with the real FFmpeg and run the real `qa.py`).

### v2 (permanent; added 29 Nov 2026): detailed labelling
- **Why**: the brain only reads text (the catalog lines); it never sees pictures. In v1 a line said only "goal" or "celebration", so the brain could not tell which close-up, replay or celebration belongs to which goal.
- **Labelling** (`classify_shots.py`, same number of calls: one per sheet): every row also gets `view` (wide / medium / close), `replay` (true/false), `same_moment` (same moment as the row above) and `moment` (what happens, at most 12 words, no names). Replays without graphics are no longer rejected.
- **Moments** (`shot_events.py`, one text call per source video, router role `json`): Gemini groups the rows into moments; code checks the answer and names them in source and time order: `goal_1`, `goal_2`, `penalty_1`, `chance_1`, `skill_1`, `play_1` (wide open play), `bus_arrival_1` and so on. A goal's moment holds its live shot, its replays, the reactions and its own celebration. Roles: `live`, `replay`, `celebration`, `reaction`. If Gemini fails, rules do it: same camera shot = same moment; the labeller's `same_moment`; a celebration, reaction or replay up to 60 s after a goal joins that goal.
- **Catalog**: each segment also carries `event`, `role`, `view`, `moment`. Rows of one camera shot are merged only when type, event and role match.
- **Brain prompt** (`script_planner.build_prompt`): an EVENTS block lists every goal and chance with its parts, EVENT RULES say how to use them (a goal only from its own parts, live first; a main celebration only of the goal right before it; never two parts of one event from the same view; never mix two goals), and each CATALOG line shows `file|start|end|shot_type|quality|event|role|view|what happens`. A v1 catalog keeps the v1 prompt. The prompt is longer (about 33,000 to at most about 61,000 characters on the 27 Nov footage).
- **Checks**: `comp_rules` adds `W-EVENT` warnings (a celebration of another goal; one event shown twice from the same view). They are warnings only: v2 rejects exactly the plans v1 rejected. The master template is unchanged.
- **Report mail**: MOMENTS FOUND (counts and every goal with its parts), GOALS/CHANCES USED, and the line `Workflow: v2 (permanent) ...`.
- **Quota**: labelling answers are longer (more tokens, same number of requests); grouping adds one small text call per source video (4 in the 27 Nov run).
- Test: `python -m unittest tests.test_v2_detailed_labels` (11). `tests/test_pipeline.py` now expects one grouping call after the labelling call.

### v2 (permanent; added 1 Dec 2026): only the target player's clips
- **Why**: the owner's latest video showed goals, skills and clips of other players. In v1 and the first v2 the labels never said whose clip it was, and every labelled window was usable.
- **Identify** (`autonomy/ai_director.py`): besides the name and club, Gemini reads the named player's shirt number, the name on his shirt and his team's kit colours per source video (text and kit cues only, never a face). `identity.json` gets a `target` profile (player, numbers, shirt names, kit per source). Only sources where the named player is this player add cues. `autonomy/overrides.json` may add `number` and `shirt_name`.
- **Labelling** (`classify_shots.py`, same number of calls): with a known target every row also answers `target`: `yes` (his shirt name or number, a caption, or the same player in the same continuous shot as such a cue), `no` (clearly another player: other name or number, other team's kit, someone else's goal or skill), `unsure`, or `none` (no single player in focus: crowd, stadium, bus). Never from a face. `classify_shots.py --identity` (default: `identity.json` next to `--out`).
- **Moments** (`shot_events.assign`): inside one moment an `unsure` row becomes `yes` when another row is `yes` and none is `no` (a wide goal confirmed by its close-up replay), and `no` in the opposite case (the celebration and replays of a team-mate's goal). Another player's moment is named `other_goal_n`, `other_skill_n` ..., so `goal_1` is always the target player's first goal.
- **Planner** (`shot_events.target_filter`, called in `script_planner.main` before the brain): windows of other players are removed; goals, penalty goals, celebrations, faces, portraits, player exits, tunnel entries and unclassified windows need `yes` (or `none`); skill types and near misses need `yes` too when the confirmed skill footage is at least 1.5 x what the main part needs (strict), otherwise `unsure` skill windows stay usable (relaxed) and the report says so. The brain gets a TARGET PLAYER ONLY line and a `target` column in the catalog.
- **Validator** (`timeline_core.validate`): in target mode an `unclassified` shot must also sit inside a catalog segment (E-CATALOG); before, `unclassified` windows were not checked against the catalog. So a removed window cannot come back.
- **Report mail**: a TARGET PLAYER ONLY line (seconds removed as other players, seconds removed as unconfirmed, confirmed seconds, strict or relaxed), or "TARGET PLAYER: unknown" when identify read no name (then nothing is filtered). The CATALOG log line has `target` seconds per answer.
- **Limit**: a clip with no visible shirt name, number or caption stays `unsure`; goals and celebrations need a confirmation, so goals with no readable cue are not used.
- Test: `python -m unittest tests.test_target_player` (13).

### Docs reorganised (18 Dec 2026)
- New: `docs/README.md` (index), `docs/RENDERING_TEMPLATE.md` (the template the brain and renderer follow, readable), `docs/VERSION_HISTORY.md` (this file).
- `docs/MASTER_TEMPLATE_GUIDE.md` became `docs/HOW_IT_WORKS.md` (architecture and usage); its version sections moved here word for word.
- `STATUS.md` moved to `docs/STATUS.md`. Old and duplicate notes moved to `docs/archive/` (old render path rules, the outdated copies of the setup guide and the rules, the relay setup and the trigger rules).
- No code, workflow or template file was changed.

### Claude folder added (20 Dec 2026)
- New: `claude/START_HERE.md`, `CLAUDE_RULES.md`, `HANDOVER.md`, `AUTONOMOUS.md`, `ACCESS_AND_PUSHING.md`, `BLUEPRINT.md`, `KNOWLEDGE.md`, `UPDATE_PROTOCOL.md`, `REBUILDING_PROMPT.md`, `START_PROMPT.md`, and a root `CLAUDE.md` that points to the folder.
- Purpose: the owner gives a new chat the repository name and a GitHub token and says "read the claude folder"; the new Claude then has the rules, the state and the map. When the owner says "update the claude folder", Claude follows `claude/UPDATE_PROTOCOL.md`.
- No code, workflow or template file was changed.

### Arrival clips stay on "unsure" (22 Dec 2026)
- Owner decision: take an outro change into `main`. The master template and outro numbers were already identical on both branches; the only outro-related difference was this filter.
- `CONFIRM_TYPES` in `scripts/shot_events.py` no longer holds `player_exit_bus_or_tunnel` and `tunnel_entry`. They are now removed only when the target is "no" (another player). Goals, penalty goals, celebrations, faces, portraits and unclassified clips still need a "yes". `tunnel_entry` is an outro clip (the video ends on it), so the outro no longer loses it when Gemini cannot read a name or number.
- Test: `tests/test_outro_tunnel.py` (2 tests). No template, workflow or other test change was taken.

### End screen (23 Dec 2026)
- **Owner request**: the video ends with an end screen clip of its player, added after the music-timed video and not counted in the music time. Drive folder `End screen` (next to `resources`) has the subfolders `Ronaldo`, `Neymar`, `Messi`, `Lamine Yamal` and `Default or other player`. A video of one of the four players uses that player's folder; any other player (or an unknown one) uses the default folder.
- **Code**: new `autonomy/end_screen.py`; new stage `end_screen` in `autonomy/run_pipeline.py` after `verify_output` and before `export` (both paths). It asks Apps Script (`list_sources`, new key `endscreen`), picks the folder from the player name that `identify` found (a folder matches when one of its name parts, 3+ letters, is a name part of the player: `Yamal`, `Lamine Yamal`, `Lionel Messi`, `Neymar Jr`), takes the newest video of that folder, converts it to the video's format (1920x1080, template fps and encoder settings, AAC 44.1 kHz stereo; silent audio when the clip has none; the clip is fitted, never cropped) and joins it after the finished video by stream copy. The music-timed part is not touched; the file is longer than the music by the clip's length. `verify_output` and `qa` run before it, so they still judge the music-timed video.
- **Optional stage**: if the folder, the subfolder or the clip is missing, or the Apps Script is the old one, the stage is skipped with a notice and the video is exported without an end screen. A real error (download, join check) is reported as a warning and the video is exported without it too.
- **Apps Script** (`apps-script/Code.gs`, the repository copy): `list_sources` also returns `endscreen` (player subfolder name -> video files); `shareResourceFolders` also shares the `End screen` folder and its subfolders by link (view only). **Hand steps**: update the Apps Script (see the next record: the workflow does it), run `shareResourceFolders` once.
- **Tests**: `tests/test_end_screen.py` (6, real FFmpeg join), `tests/test_gs_endscreen.js` (4).
- Not verified on a real run.

### Apps Script auto-deploy (23 Dec 2026)
- **Owner request**: update the Apps Script by changing a file in the repo and running a workflow, like the youtube-shorts-workflow repo (its `deploy.yml` uses clasp with the secrets `CLASPRC_JSON` and `SCRIPT_ID`).
- **Files**: `apps-script/Code.gs` (the code; moved from `docs/Code_v2_upload.gs`, all references and the Apps Script tests now read it), `apps-script/pick_deployment.py`, `apps-script/README.md`, `.github/workflows/deploy_apps_script.yml`.
- **Workflow**: on a push to `main` that touches `apps-script/` (or by hand): run the three Apps Script tests, `clasp pull` (keeps the project's own `appsscript.json`), put `Code.gs` back, `clasp push --force`, then `clasp deploy --deploymentId` for the web app deployment (the only versioned deployment, or the optional secret `DEPLOYMENT_ID`) so the `/exec` URL the runner calls runs the new code. Secrets: `CLASPRC_JSON`, `SCRIPT_ID`, optional `DEPLOYMENT_ID`; none is written to the repo.
- **Test**: `tests/test_deploy_workflow.py` (6). Run for real on 23 Dec 2026 after the owner added the secrets: success (all steps). Rules added to `CLAUDE.md` and `claude/CLAUDE_RULES.md`: Claude runs this workflow itself after every Apps Script change; on "I want to migrate" Claude updates `CLAUDE.md` and the other files, pushes, replies "Done" and shows the start prompt.

### Watermark (26 Dec 2026)
- **Owner request**: every video carries his watermark, exactly as he built it in CapCut (screen recording): the image in the Drive folder `Watermark` (next to `resources`) is a green screen with his name; chroma key on the green (intensity 50, shadow 50, feather edge 0, clean up edge 100), blend mode Overlay at 70 percent, over the whole video, not on the end screen. Everything else unchanged. The master template file is not changed (its `text_overlays.watermarks: false` is about text).
- **Code**: new `autonomy/watermark_overlay.py`; new optional stage `watermark_prep` (master path, before `master_render`); `scripts/render_video.py` gets `--watermark` and blends it inside each clip's own encode (no second encode of the video).
- **How**: the newest image of the folder is downloaded; the key colour is the most common colour of the image (must be green); borders that are not the green screen are cut off; the keyed image is scaled to the canvas (stretched when the shape matches within 5 percent, otherwise fitted and centred) and written as `build/watermark/watermark_blend.png` + `.json`. Grey 128 means "nothing": a transparent pixel is exactly neutral for an Overlay blend and a half-transparent pixel equals compositing at that opacity. FFmpeg blends only small boxes around the visible parts (the Overlay formula decides on the video pixel, 70 percent); every pixel outside the boxes stays bit-identical (tested losslessly). The end screen is added after the render, so it has no watermark; the music-timed video keeps its exact length.
- **Safety**: if the folder or image is missing, the image is not green, or the key leaves more than 35 percent of the frame visible, the stage is skipped with a notice and the video is rendered WITHOUT a watermark (SUCCESS WITH WARNINGS). The run log line `watermark:` and the report line `Watermark:` show the key colour, the visible share and where the marks are.
- **Apps Script** (`apps-script/Code.gs`): `list_sources` also returns `watermark` (images of the `Watermark` folder); `shareResourceFolders` also shares that folder. Deployed by the workflow; run `shareResourceFolders` once afterwards if the folder is not link-shared.
- **Tests**: `tests/test_watermark.py` (5, real FFmpeg, lossless comparison, Overlay formula check), `tests/test_gs_watermark.js` (2). Old path (`MASTER_RENDER=0`) has no watermark. Not verified on a real run: the keying thresholds are a close match of CapCut's settings; judge the look on the first video.

### Glitch fix (29 Dec 2026)
- **Owner report**: a very short clip flashes up just before the trophy clip (run of 27 Dec; `s01` about 8.0 s).
- **Cause**: the source's own cross-dissolve. The cut detector saw hard cuts only, so one "shot" held two scenes.
- **Change**: the dissolve detector is now on `main` (`pipeline/fullscan.py`, `cutq.py`, `shots.py`).
- **Checked on the real footage**: the old code reproduces the run's rows exactly; the new one finds 31 zones (29 dissolves or fades, 2 hard cuts with one mixed frame); no new row touches a zone; `s02`, `s03`, `s05` are unchanged. Footage lost: `s04` 18.3 s, `s06` 1.2 s, `s07` 0.9 s, `s01` 0.8 s. Three clips of the 27 Dec plan touched a zone (1, 10, 26); samples rendered before and after. Not yet run in a full workflow run.
- **Test**: `tests/test_dissolve.py` (5).

### v7 effects test (2 Jan 2027, branch `v7-effects-testing`)
- **Owner request**: the transitions of his CapCut screen recording (without Abandoned TV, Glass-cutting, Vertical Flash), with fixed, random or brain-picked placement. Details: [EFFECTS.md](EFFECTS.md).
- **Code**: new `scripts/transitions.py`, `scripts/effects_plan.py`, `config/effects.txt`; new optional stage `effects`; `render_video.py --effects`; `qa.py` and `render_report.py` ignore effect flashes. No Apps Script, workflow or template change.
- **Checked**: `tests/test_effects.py` (9); each effect compared frame by frame with the recording; a 13-clip sample rendered with the real clip renderer. **Not verified on a full GitHub Actions run.**
