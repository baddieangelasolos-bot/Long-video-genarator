# Handover: the state of the project

Written 28 Dec 2026 (chat migration in the middle of the glitch fix). If the repo says something newer (`git log`, `docs/VERSION_HISTORY.md`), trust the repo and tell the owner.

## START HERE: the unfinished job (the glitch)
The owner sent a screen recording (28 Dec): a very short clip (about 0.3 s, a green "GAME" backdrop) flashes up just before the trophy clip. In his words: "That very short appearance of that clip before the trophy clip is the problem." He calls such stray clips a **glitch**. He asked for a fix that keeps everything else exactly the same, does not hurt quality, is tested and is checked on samples. **No fix has been made yet.**

**Cause (verified on the real source file):**
- Run of 27 Dec 23:19 UTC (workflow on `60cf342`; mail "[Video pipeline] SUCCESS..." with `pipeline-logs.zip`), planned by `gemini-3.8-flash`, 38 clips, 87.0 s plus end screen.
- Its clip 1 (counting from 0; output 2.8 to 6.2 s) is `s01.mp4` from 4.9 to 8.3 s.
- The source has its own quick dissolve to the next scene at about 8.0 s. The cut detector on `main` (`pipeline/cutq.py`, hard cuts only) treats `s01` 4.8 to 11.77 s as one shot, so the clip ran past the dissolve.
- The dissolve detector on `v4-testing` (`f405e76`: `pipeline/fullscan.py`, `cutq.py`, `shots.py`) **does find it**: zone 7.72 to 8.32 s, run on the real sources on a GitHub runner.

**Next steps:**
1. Check by eye the other zones it finds. Two more clips of that video touch one: clip 10 (`s04` 35.8-37.8, zone 35.37-36.0, first 0.2 s) and clip 26 (`s04` 281.0-284.8, zone 281.97-282.68, in the middle). Neither has been looked at. Zones per source: `s01` 1, `s04` 27, `s06` 2, `s07` 1; usable footage after splitting: `s01` 82.7 -> 81.9 s, `s04` 411.4 -> 393.1, `s06` 85.0 -> 83.8, `s07` 536.5 -> 535.6. So `s04` needs a check for false alarms.
2. Bring only the dissolve detector (those three `pipeline/` files, plus its tests from `tests/test_v4_testing.py`) to `main`. Not the stutter-join part of `v4-testing`: he did not ask for it. Compare the files with `main` first.
3. Run all tests, render samples of the affected windows from the real source, show him, then push one commit and update this folder.

How to analyse real sources: KNOWLEDGE.md, "Working on the real footage". The temporary branches used were deleted.

## The project in four lines
- **Long Video Generator**: turns football clips and one music track from the owner's Google Drive into one long highlight video (1920x1080, 60 fps, length = the audible music), fully automatically on GitHub Actions (workflow `ingest-drive`). Gemini labels the footage and plans the edit under the owner's master rendering template; FFmpeg renders; the result goes back to Drive and the owner gets mails.
- Repository: `baddieangelasolos-bot/Long-video-genarator` (public). Default branch `main`.
- The owner starts runs by hand: GitHub > Actions > ingest-drive > Run workflow. A run takes roughly 30 to 75 minutes.
- The run mails carry `pipeline-logs.zip` (timeline, shot rows, build log).

## Versions and branches
| Branch | Commit | What it is | Rule |
|---|---|---|---|
| `main` | `60cf342` plus this folder update (`git log` is the truth) | workflow v2, permanent, with the changes below | Change only when he asks. |
| `v4-testing` | `f405e76` | (1) dissolve detector (the glitch fix above); (2) no stutter between neighbouring clips of one camera shot | Do not merge as a whole on your own. |
| `v3-testing` | `fd56514` | separate test version | He does not want it merged. |
| `v1-stable` | `d11a254` | retired | Ignore. |

## Done on `main`, 26 to 27 Dec
- **End screen fix** (video time base). The 27 Dec run added the end screen; he has not commented on it.
- **Fallback chains** with Groq and Kilo (`docs/FALLBACK_CHAINS.md`); `gemini-4-helium` first for the brain. A further planner order was only SUGGESTED: do not apply it unless he says so.
- **Watermark**: small, bottom centre, no green, no pale box; any picture or video in the Drive folder `Watermark` is used the same way. He wants only the centre mark, not the top-right text of his CapCut recording. He has not yet said whether he is happy with it.
- **Render report** stage (read-only; MediaInfo, PySceneDetect) and skills in `claude/skills/`. The box fix and these went out in `60cf342`; the Apps Script deploy succeeded and a run on it succeeded.

## Open items
1. The glitch (top of this file).
2. The render report of the 27 Dec run said 363 cuts and **318 very short shots** (from 27.37 s, clip 12 = `s07` from 61.6 s). Not checked: it may be a real flicker in that footage or false alarms of the report. On a short real sample the counter was right. Look at the footage before changing anything.
3. Seen once in that run's log: the three Groq models skipped one request as bigger than 8K tokens/minute (expected for long requests), and `kilo:upstage/solar-mini-4-5-free` answered without `choices` (`KeyError`); the next tier was used.
4. The GitHub token was pasted in chat several times: he should revoke it and give a fresh one. Remind once, briefly.
5. The end screen subfolder `Default or other player` was empty (26 Dec): other players get no end screen until a clip is there.
6. Known and harmless: `tests.test_pipeline` has one failing test (beat snap needs `librosa`); `python tests/test_fetch.py` fails in the Claude sandbox on unchanged code too.

## The owner's real Gemini limits
See KNOWLEDGE.md (Hydrogen about 20 requests a day; Helium's limit is not known).

## Where things are
`claude/BLUEPRINT.md` (repo map), `docs/README.md` (all docs), `config/master_rendering_template.json` (the template), `docs/VERSION_HISTORY.md` (change records), `docs/STATUS.md` (what was verified on real runs).
