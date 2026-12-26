# Handover: the state of the project

Written 20 Dec 2026, updated 26 Dec 2026 (end screen fix, fallback chains). If the repo says something newer (`git log`, `docs/VERSION_HISTORY.md`), trust the repo and tell the owner. The owner updates this file by saying "update the claude folder" (UPDATE_PROTOCOL.md).

## The project in four lines
- **Long Video Generator**: turns football clips and one music track from the owner's Google Drive into one long highlight video (1920x1080, 60 fps, length = the audible music), fully automatically on GitHub Actions (workflow `ingest-drive`). Gemini labels the footage and plans the edit under the owner's master rendering template; FFmpeg renders; the result goes back to Drive and the owner gets mails.
- Repository: `baddieangelasolos-bot/Long-video-genarator` (public). Default branch `main`.
- The owner starts runs by hand: GitHub > Actions > ingest-drive > Run workflow (there is a "Use workflow from" branch picker). A run takes 45 to 75 minutes.
- The last real video: run #74 (25 Dec), player LAMINE YAMAL, 2 min 27 s plus end screen, planned by `gemini-4-hydrogen`; success, but its end screen had no picture (fixed since).

## Versions and branches (the facts)
| Branch | Commit | What it is | Rule |
|---|---|---|---|
| `main` | `fab76cb` (22 Dec) plus the end screen commit after it (`git log` is the truth) | **workflow v2, permanent**. Docs reorganised (`docs/README.md` is the index). | The owner's version. Change it only when approved. |
| `v4-testing` | `f405e76` | main + two fixes: (1) no ghost frames from cross-dissolves inside source clips (gradual-transition detector in `pipeline/fullscan.py`, `cutq.py`, `shots.py`); (2) no stutter between neighbouring clips of one camera shot (catalog `shot` id, `plan_repair.join_same_shot_stutters`, `W-STUTTER`). 11 tests in `tests/test_v4_testing.py`. | The owner tests it by running the workflow from this branch and decides about merging, personally or by telling you. **Never merge it on your own.** |
| `v3-testing` | `fd56514` | a separate test version: bus/tunnel clips kept when the target player is "unsure"; Gemini 4 Hydrogen reserved for the brain and the Mechanic (labelling uses other models); a rate limiter for the brain with the owner's real limits and no cap on calls per run. | The owner does not want it merged into `main`. Leave it alone unless asked. |
| `v1-stable` | `d11a254` | retired old version | Ignore. |

## Why v4-testing exists (so you can explain it in one breath)
The owner's screen recording of the run #58 video showed (1) ghost frames at about 2:29: a cross-dissolve that is part of the source clip sat inside one cut, because the cut detector (`pipeline/cutq.py`) saw only hard cuts; (2) a stutter at about 2:20: two neighbouring windows of one continuous wide shot placed back to back with a small skip in between. Claude was sure about the first and matched the second from the recording only; run #58's own logs were never seen. If the owner's tests show another kind of timing error, ask for the run's `pipeline-logs.zip`.

## Done on `main` since 20 Dec (owner decisions)
- 22 Dec: bus, tunnel and dressing-room clips stay when the target player is "unsure" (the outro part of `v3-testing`; only "no" removes them). `v3-testing` itself is unchanged and still not to be merged.
- 23 Dec: **end screen**: the player's clip from the Drive folder `End screen` (subfolders Ronaldo, Neymar, Messi, Lamine Yamal, `Default or other player`) is added after the music-timed video. Stage `end_screen`, `autonomy/end_screen.py`. The Apps Script update is done (see below). Not verified: that `shareResourceFolders` was run and that each player folder has a clip; the first real run's log line `end screen:` shows it. Not run for real yet; the first real run's log line `end screen:` shows the result.

- 23 Dec: **Apps Script auto-deploy**: `apps-script/Code.gs` (moved from `docs/Code_v2_upload.gs`) is deployed to the real Apps Script project by the workflow `Deploy to Google Apps Script` (clasp, like the youtube-shorts-workflow repo). The owner added the secrets (CLASPRC_JSON, SCRIPT_ID) on 23 Dec and the workflow ran for real: success (run 51271844884, started by hand with the API), so the Apps Script project now holds the end screen code. The owner said all hand steps were done.

- 26 Dec: **watermark**: the owner's green-screen image in the Drive folder `Watermark` is keyed (CapCut: chroma key 50/50/0/100) and blended (Overlay, 70 percent) on every clip, not on the end screen (stage `watermark_prep`, `autonomy/watermark_overlay.py`, `render_video.py --watermark`). Apps Script updated (deployed by the workflow). Not run on a real video; check the log line `watermark:` and the owner's judgement of the look; thresholds `KEY_LO/KEY_HI` in `watermark_overlay.py` are the knobs.

- 26 Dec: **end screen fix** (time base; see KNOWLEDGE.md). Checked on the real clip on a GitHub runner (old join: 4.5 s of picture in a 14.6 s file; new: 14.55 s); not yet seen in a real video.
- 26 Dec: **fallback chains** with Groq and Kilo, one per step (`docs/FALLBACK_CHAINS.md`); `gemini-4-helium` added as the brain's first model, nothing removed; Helium and Hydrogen last for identify and labelling. The owner asked only for a SUGGESTED planner order beyond that: do not apply it unless he says so.

## Open items
1. **The owner is going to test `v4-testing`** (a few runs from the branch) and will report. Expected feedback: whether ghost frames and stutters are gone; any new problem. Do not merge on your own.
2. A GitHub token was pasted in the earlier chat and used for pushes. The owner should revoke it (GitHub > Settings > Developer settings > Fine-grained tokens) and give you a fresh one when needed. Remind once, briefly.
3. Known problems of `main` (workflow v2) that are fixed only in a test branch:
   - (Fixed on `main` on 26 Dec: Hydrogen was tier 1 for labelling too and ran out before the brain asked.)
   - (Fixed on `main` on 22 Dec for tunnel-entry and bus/tunnel exits: they stay on "unsure". Labels still differ from run to run, so a clip typed as `celebration` or `after_match` in one run can still be dropped.)
   - Ghost frames and stutter cuts. Fix: `v4-testing`.
4. Known and harmless: `tests.test_pipeline` has one failing test (beat snap needs `librosa`; the workflow renders with `--no-beats`). QA sometimes reports "clip boundary without a visible cut" (advisory).
5. The end screen subfolder `Default or other player` is EMPTY (26 Dec): other players get no end screen until the owner puts a clip there. The four player folders hold the same clip.
6. `python tests/test_fetch.py` fails in the Claude sandbox on unchanged `main` too (no `music.m4a` in its temp folder); not investigated.

## The owner's real Gemini limits (AI Studio, Free tier, read from the owner's screen recording, 15 Dec 2026)
See KNOWLEDGE.md. In short: Gemini 4 Hydrogen 5 requests/min, 250K tokens/min, **20 requests/day** (its 28-day peak was 26, over the limit); 3.8 Flash, 3.6 Flash and 3 Flash 5 / 250K / 20; 3.5 and 3.1 Flash Lite 15 / 250K / 500; 2.5 Flash Lite 10 / 250K / 20; Gemma 4 30 / 16K / 14,400; Gemini 2 Flash Lite 0.

## What the owner usually asks for
- "Look at these logs / this screenshot / this recording and tell me what went wrong" (then: cause, fix, ask approval).
- "Make a change in branch X" (small, tested, one commit, records in docs).
- "Explain what this does" (short).
- "Update the claude folder" (UPDATE_PROTOCOL.md).

## Where things are
`claude/BLUEPRINT.md` (repo map), `docs/README.md` (all docs), `config/master_rendering_template.json` (the template), `docs/VERSION_HISTORY.md` (all change records), `docs/STATUS.md` (what was verified on real runs).
