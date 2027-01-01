# Handover: the state of the project

Written 2 Jan 2027. **Current tasks and progress: [TODO.md](TODO.md).** If the repo says something newer (`git log`, `docs/VERSION_HISTORY.md`), trust the repo and tell the owner.

## Last job (2 Jan 2027)
- The random draw among equal clips and the named candidates are on `main`.
- Drive name: `player + song.mp4`, `2`, `3`... after the song if taken, branch name last for any branch but `main`.
- Branches now: `main`, `v1-retired` (the previous `main`), `v5-testing` (kept as it is; it still uses the old file names). The others were deleted on his order.

## The project in four lines
- **Long Video Generator**: turns football clips and one music track from the owner's Google Drive into one long highlight video (1920x1080, 60 fps, length = the audible music), fully automatically on GitHub Actions (workflow `ingest-drive`). Gemini labels the footage and plans the edit under the owner's master rendering template; FFmpeg renders; the result goes back to Drive and the owner gets mails.
- Repository: `baddieangelasolos-bot/Long-video-genarator` (public). Default branch `main`.
- The owner starts runs by hand: GitHub > Actions > ingest-drive > Run workflow. A run takes roughly 30 to 75 minutes.
- The run mails carry `pipeline-logs.zip` (timeline, shot rows, build log).

## Versions and branches
| Branch | Commit | What it is | Rule |
|---|---|---|---|
| `main` | `60cf342` plus the glitch fix of 29 Dec (`git log` is the truth) | workflow v2, permanent, with the changes below | Change only when he asks. |
| `v1-retired` | `f60fbcc` | `main` before 2 Jan 2027 | Keep. |
| `v5-testing` | `b087788` | random draw, before the candidate names and Drive names | Keep as it is. |

## Done on `main`, 26 to 27 Dec
- **End screen fix** (video time base). The 27 Dec run added the end screen; he has not commented on it.
- **Fallback chains** with Groq and Kilo (`docs/FALLBACK_CHAINS.md`); `gemini-4-helium` first for the brain. A further planner order was only SUGGESTED: do not apply it unless he says so.
- **Watermark**: small, bottom centre, no green, no pale box; any picture or video in the Drive folder `Watermark` is used the same way. He wants only the centre mark, not the top-right text of his CapCut recording. He has not yet said whether he is happy with it.
- **Render report** stage (read-only; MediaInfo, PySceneDetect) and skills in `claude/skills/`. The box fix and these went out in `60cf342`; the Apps Script deploy succeeded and a run on it succeeded.

## Open items
0. Random draw is on `main`; he has not reviewed a full video yet.
1. Glitch fix: not yet seen on a full run.
2. The render report of the 27 Dec run said 363 cuts and **318 very short shots** (from 27.37 s, clip 12 = `s07` from 61.6 s). Not checked: it may be a real flicker in that footage or false alarms of the report. On a short real sample the counter was right. Look at the footage before changing anything.
3. Seen once in that run's log: the three Groq models skipped one request as bigger than 8K tokens/minute (expected for long requests), and `kilo:upstage/solar-mini-4-5-free` answered without `choices` (`KeyError`); the next tier was used.
4. The GitHub token was pasted in chat several times: he should revoke it and give a fresh one. Remind once, briefly.
5. The end screen subfolder `Default or other player` was empty (26 Dec): other players get no end screen until a clip is there.
6. Known and harmless: `tests.test_pipeline` has one failing test (beat snap needs `librosa`); `python tests/test_fetch.py` fails in the Claude sandbox on unchanged code too.

## The owner's real Gemini limits
See KNOWLEDGE.md (Hydrogen about 20 requests a day; Helium's limit is not known).

## Where things are
`claude/BLUEPRINT.md` (repo map), `docs/README.md` (all docs), `config/master_rendering_template.json` (the template), `docs/VERSION_HISTORY.md` (change records), `docs/STATUS.md` (what was verified on real runs).
