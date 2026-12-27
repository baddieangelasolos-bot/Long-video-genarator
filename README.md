# Long Video Generator

Turns football clips and one music track from Google Drive into a long highlight video, fully automatically.
Everything runs on GitHub Actions: the runner downloads the footage, Gemini labels the shots and plans the edit under
the owner's master rendering template, FFmpeg renders the video, and the result is uploaded to Drive with report
mails. No video, footage or log is ever stored in this repository.

**Output**: 1920x1080, 60 fps, H.264 (CRF 18, preset slow), 2:1 letterbox bars, length = the audible part of the music
(the last run made a 171.5 s video). File name `<Player>_Highlights.mp4` in the Drive `outputs` folder.

## Current version

**v2 is the permanent version** (owner decision, 14 Dec 2026). It is what `main` holds: detailed labelling, numbered
moments (`goal_1` with its replays and its own celebration) and only the target player's clips. Earlier versions are
retired and not maintained; there is no undo path. Every change from now on goes into `main`. The old branch `v1-stable`
is an unused snapshot.

Details: [docs/VERSION_HISTORY.md](docs/VERSION_HISTORY.md). The rulebook the brain follows is [docs/RENDERING_TEMPLATE.md](docs/RENDERING_TEMPLATE.md) (the file itself is `config/master_rendering_template.json`).

## Run it

1. Put the footage in Drive (folders are created by the Apps Script setup):
   - `resources/source video`: the clips (all of them are used, the newest 12 if there are more)
   - `resources/audio file`: the music (the newest file is used)
   - `resources/reference videos`: optional style reference (the newest file)
2. GitHub > **Actions** > **ingest-drive** > **Run workflow** (keep the defaults).
3. Wait for the mails. The 27 Nov 2026 run took 47.7 minutes for about 30 minutes of footage.

Only the repository owner can start a run. One run at a time: a second run waits; a third replaces the waiting one.
The video always uses the files that are in the Drive folders at the moment the run starts.

## What a run does

| Stage | What happens |
|---|---|
| prepare | work folders on the runner |
| fetch | downloads the clips, the music and the optional reference from Drive |
| inventory | reads length, size and frame rate of every file |
| identify | Gemini reads visible text cues (never faces) for the player and club name, and the player's shirt number, shirt name and kit colours; file names and `autonomy/overrides.json` are the backups |
| scan | full scan of every clip; repeated footage (inside or across files) is found and excluded |
| plan | cuts the clips into windows and contact sheets; **labelling**: Gemini tags every window (shot type, quality; v2 also view, replay, a short description, and whether its main player is the target player) and groups the windows into numbered moments |
| master_plan | other players' footage is removed first; then **the brain**: Gemini writes the edit plan (`timeline.json`) with the whole master template in the prompt; code repairs and validates it. If no model can make a valid plan, the run stops and no video is made |
| master_render | FFmpeg renders every clip, joins them without re-encoding, adds the music with a -1 dB limiter and a fade |
| qa | frame count, cut checks, audio level, contact sheets |
| verify_output | size, frame rate and length must match the plan |
| export | uploads the video to Drive `outputs` |

After every run a last step mails the logs (`pipeline-logs.zip`, secrets removed).

## The mails

| Subject starts with `[Video pipeline]` and then | Meaning |
|---|---|
| `SUCCESS` / `SUCCESS WITH WARNINGS` | video made; warnings list what could not be fixed |
| `Footage and plan report` | footage found per type, moments found (v2), what each part of the video used, what was missing |
| `Suggestions after this run (nothing applied)` | ideas only; nothing is changed automatically |
| `HALTED: Gemini brain unavailable - run again after <time>` | no model could plan; the time is in Dhaka time, then UTC and Pacific |
| `HALTED: needs you` | for example: not enough source footage for the music length |
| `CRASHED` / `FAILED - logs attached` | a bug or an outside failure; the logs are attached |
| `Run logs attached (...)` | the full logs of the run, with the planning brain and labelling summary at the top |

## AI models

Each step has its own ordered chain over Gemini, Groq and Kilo Gateway; a busy or rate-limited model is skipped. The current
lists are in [docs/FALLBACK_CHAINS.md](docs/FALLBACK_CHAINS.md).

- **Brain** (the edit plan): Gemini only, `gemini-4-helium` first. Every answer must pass the template rules.
- **Other steps** (identify, labelling, moment grouping, the Mechanic): `autonomy/gemini_router.py`.
- Free-tier quotas are per account or project; Gemini's reset at midnight Pacific time (14:00 Dhaka in winter, 13:00 in summer).

## Setup

See [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md). In short:

| Repository secret | Needed for |
|---|---|
| `GEMINI_API_KEY` | labelling and the brain (required) |
| `GROQ_API_KEY`, `KILO_API_KEY` | optional extra free models for every step except the brain |
| `APPS_SCRIPT_URL`, `WEBHOOK_TOKEN` | status mails and the Drive upload ([apps-script/Code.gs](apps-script/Code.gs), deployed as a web app) |
| `MAIL_USER`, `MAIL_APP_PASSWORD`, `MAIL_TO` | the log mail after every run (Gmail app password) |
| `BUILTIN_FILES_JSON` | optional fixed file list (only with `USE_BUILTIN_FILES=1`) |

## Repository layout

| Path | Contents |
|---|---|
| `.github/workflows/ingest_drive.yml` | the video workflow |
| `.github/workflows/model_check.yml` | started by hand: tests the free models with your keys |
| `.github/workflows/security-guard.yml`, `security-remediate.yml` | secret scan on every push and weekly; owner-only clean-up |
| `.github/workflows/claude-control.yml` | owner-only file commands (INSPECT, MOVE, DELETE) for automation |
| `config/master_rendering_template.json` | the owner's master rendering template: rules, schema, pacing. Changed only when the owner says so |
| `scripts/` | master path: labelling (`classify_shots.py`, `shot_events.py`), brain (`script_planner.py`, `brain_guard.py`), rules and checks (`timeline_core.py`, `comp_rules.py`, `plan_repair.py`), repeated footage (`dup_scan.py`), reports (`plan_report.py`, `label_health.py`), renderer (`render_video.py`) |
| `autonomy/` | the supervisor (`run_pipeline.py`, `mechanic.py`), Drive fetch and export, Gemini router, mails |
| `pipeline/` | scanning, contact sheets and QA (`fullscan.py`, `shots.py`, `shots2.py`, `qa.py`) and the old render path |
| `security/` | the secret scanner and its report |
| `known_good/` | a saved plan for one old input set (old path only) |
| `tests/` | unit and end-to-end tests (Gemini is mocked) |
| `docs/` | all documents, start with [docs/README.md](docs/README.md) |

## Tests

```bash
pip install -r requirements.txt        # plus FFmpeg
python -m unittest tests.test_v2_detailed_labels tests.test_v52_fixes tests.test_brain_rule tests.test_v31_labelling \
       tests.test_repair_regression tests.test_v3_rules tests.test_email_logs tests.test_fallback_chains tests.test_render_report
PYTHONPATH=autonomy python tests/test_router_video.py
python -m unittest tests.test_pipeline   # renders real test videos; the beat-snap test needs librosa
```

## Documents

| File | About |
|---|---|
| [claude/START_HERE.md](claude/START_HERE.md) | the briefing for a new Claude chat: rules, handover, blueprint, access, update protocol |
| [docs/README.md](docs/README.md) | index of every document (start here) |
| [docs/RENDERING_TEMPLATE.md](docs/RENDERING_TEMPLATE.md) | the master rendering template: the rules, limits and pacing the brain and the renderer follow |
| [docs/VERSION_HISTORY.md](docs/VERSION_HISTORY.md) | every version and change record (v3 to v5.2, workflow v2, today's state) |
| [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) | the master path in detail: files, steps, usage |
| [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md) | Apps Script, secrets, Drive folders, first run, reading the mails |
| [docs/STATUS.md](docs/STATUS.md) | what works today, what was verified on real runs, what is open |
| [docs/BRIDGE_BATCH.md](docs/BRIDGE_BATCH.md) | how code changes are pushed through the Make bridge |
| [docs/archive/](docs/archive/) | old notes kept for history (old render path rules, relay setup, trigger rules, outdated copies) |

## Limits

- The brain only reads text: the labels and short descriptions. Only the labelling step looks at pictures.
- Moments are grouped inside one source video; the same goal in two different files gets two numbers.
- The target player is recognised only by shirt name, number, captions and kit, never by face. A clip without such a cue is
  "unsure": goals and celebrations then need a confirmation from another shot of the same moment, or they are not used.
- Gemini free-tier quotas limit how many videos a day are possible.
- The old render path (`MASTER_RENDER=0`) still exists but is not used by default.
