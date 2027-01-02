# Status (29 Dec 2026)

**Branch `v7-effects-testing` (2 Jan 2027)**: transition effects ([EFFECTS.md](EFFECTS.md)); waiting for the owner's test run; `main` is unchanged.

**Version**: workflow v2 is the permanent version (owner decision, 14 Dec 2026): detailed labelling and target player only, on `main`. Earlier versions are retired.
Default path: the master path (`MASTER_RENDER=1`), see [HOW_IT_WORKS.md](HOW_IT_WORKS.md); the rules it follows are in [RENDERING_TEMPLATE.md](RENDERING_TEMPLATE.md); the version records are in [VERSION_HISTORY.md](VERSION_HISTORY.md).

## Verified on a real run (GitHub Actions, real Gemini, Drive, mail)
27 Nov 2026, v5 code (before v5.1, v5.2 and workflow v2): full success.
- 4 source videos (about 30 minutes of footage); labelling 363 of 363 windows.
- Brain: `gemini-3.8-flash` timed out (504 after 178 s); slot 2 `gemini-3.6-flash` made a valid plan (54 shots, 171.5 s).
- Render 608 s, 1920x1080 at 60 fps; exported to Drive; whole run 47.7 minutes.
- Problems found in its logs, fixed in v5.2: the brain asked Google's v1 API and skipped 3 models; the audio ended at 0.0 dB instead of -1 dB; the QA audio warning fired on normal music.
- Still advisory: QA found 3 clip boundaries without a visible cut (not investigated).
Earlier test runs halted or failed; their fixes are the v4 and v5 records in [VERSION_HISTORY.md](VERSION_HISTORY.md).

## Pushed after the last real run (unit tests pass, not yet run for real)
- v5.1 (28 Nov): `gemini-4-hydrogen` first in the brain chain and in every router role.
- v5.2 (28 Nov): brain on the v1beta API, limiter keeps its -1 dB ceiling, QA flags only real full-scale audio.
- Workflow v2 (29 Nov): detailed labelling and numbered moments (goal_1 with its replays and own celebration).
- Workflow v2 (1 Dec): only the target player's clips: identify reads his shirt number, name and kit; labelling answers per window whether he is the main player; other players' footage is removed before the brain plans. Since 22 Dec: bus, tunnel and dressing-room clips stay when the answer is "unsure" (only "no" removes them).
- End screen (23 Dec): the player's clip from the Drive folder `End screen` is added after the music-timed video. The Apps Script update ran for real (workflow `Deploy to Google Apps Script`, 23 Dec, success); the end screen itself has not run on a real video yet.
- Watermark (fixed 27 Dec): the image of the Drive folder `Watermark` is keyed and blended (Overlay 70 percent), small at the bottom centre, on every clip except the end screen. Checked on a short sample rendered from real footage with the real renderer against the owner's CapCut recording; not yet seen in a full run.
- Glitch fix (29 Dec): dissolves and fades inside source clips are cut out before labelling. Checked on the real sources and short samples; not yet run on a full video.

## Known and open
- **Timing problems seen in the video of run #58 (18 Dec 2026, plan by `gemini-flash-lite-latest`)**, found in the owner's screen recording: (1) ghost frames at about 2:29: a cross-dissolve that is part of the source clip ended up inside one cut, because the cut detector (`pipeline/cutq.py`) only sees hard cuts; (2) a jump at about 2:20: two windows of the same continuous wide shot were placed back to back, and no rule forbids that (`E-OVERLAP` only stops overlapping windows, `W-EVENT` is a warning and ignores the same shot). Cause and proposed fixes were sent to the owner; nothing is changed until the owner approves. **Update 29 Dec 2026: (1) is fixed on `main`; (2) the stutter is not fixed.**
- The owner's latest video (before 1 Dec) showed goals, skills and clips of other players: fixed by the 1 Dec change, not yet checked on a real run.
- Labelling, identify and the brain share the Gemini free-tier quota of one Google project. Since 26 Dec 2026 Helium and Hydrogen are the last tiers for identify and labelling, so their quota stays for the brain (not yet seen on a real run).
- Not yet checked by the owner on a full video (27 Dec 2026): the corrected watermark, and the end screen fix (the 27 Dec run used it).
- The brain reads only text; moments are grouped per source video only.
- `tests/test_pipeline.py` has one test that needs librosa (not installed); the workflow renders with `--no-beats`.
- The video's look is judged only by the owner watching it.

## History: old render path status (written 9 Nov 2026, v3)
Written: dynamic sources from the Drive folders (fetch_drive.py), identify + Gemini reference video (ai_director.py, style.json), adaptive fps, quality renderer (render.py), planner shortens video when footage is short, overrides.json, drive_export preflight, email_logs.py.
Verified locally (synthetic media, mock Gemini): all unit suites (autopatch 21, export 7, export_url 6, router_video 6, gs_v2 16, gs_list 6, fetch 11) and a FULL end-to-end run (identify, style_ai, beat, scan, plan, edl, watermark, cards, grade, render, assemble, qa, verify_output): 1920x1080, 30 fps, 1185 frames = 39.5 s, audio aligned. Also: no reference + no AI run completes with default style and a SHORTER VIDEO notice; fps selection checked (60 fps set -> 60, MAX_FPS cap, override).
NOT verified: anything on real GitHub Actions, real Gemini (incl. Files API), real Apps Script deployment, real Drive upload/download (gdown on folder-shared files), real email, real footage planner behaviour, render time on the runner (estimate only), the visual quality of the output by eye.
Hand steps still open: run the workflow `Deploy to Google Apps Script` (apps-script/Code.gs -> Apps Script); run shareResourceFolders once, then testListSources; add the email-logs step and check timeout-minutes in ingest_drive.yml; make sure no RELAY_FILES_JSON is passed.
Known-good plan v2 signature starts 431f4be849035dfe (only replays for the exact old three-file set).
