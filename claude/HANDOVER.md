# Handover: the state of the project

Written 2 Jan 2027 (migration). **Current tasks and progress: [TODO.md](TODO.md).** If the repo says something newer (`git log`, `docs/VERSION_HISTORY.md`), trust the repo and tell the owner.

## Last job (2 Jan 2027)
- **On branch `v7-effects-testing` only** (not on `main`): the transition effects from his CapCut recording, see `docs/EFFECTS.md`. Waiting for his test run. He rejected the first preview of effects Claude had designed itself: use his effects only.
- `v6-testing` became `main`: random draw among equal clips, named candidates (`build/candidates.log`).
- Drive name: `player + song.mp4`; `2`, `3`... after the song if taken; branch name last for any branch but `main`. Apps Script deployed successfully.
- Old branches deleted on his order; he got a backup file (`deleted-branches-backup.bundle`) with the two deleted test branches' own commits.
- He ran `v6-testing` twice on 30 and 31 Dec before making it `main`. **No run of the new `main` yet**, so the new Drive names are not seen on a real run.

## The project in four lines
- **Long Video Generator**: turns football clips and one music track from the owner's Google Drive into one long highlight video (1920x1080, 60 fps, length = the audible music), fully automatically on GitHub Actions (workflow `ingest-drive`). Gemini labels the footage and plans the edit under the owner's master rendering template; FFmpeg renders; the result goes back to Drive and the owner gets mails.
- Repository: `baddieangelasolos-bot/Long-video-genarator` (public). Default branch `main`.
- The owner starts runs by hand: GitHub > Actions > ingest-drive > Run workflow. A run takes roughly 30 to 75 minutes.
- The run mails carry `pipeline-logs.zip` (timeline, shot catalog and rows, candidates, build log).

## Versions and branches
| Branch | Commit | What it is | Rule |
|---|---|---|---|
| `main` | `d6646d6` plus this folder update | current version | Change only when he asks. |
| `v1-retired` | `f60fbcc` | `main` before 2 Jan 2027 | Keep. |
| `v5-testing` | `b087788` | random draw, before candidate names and Drive names | Keep as it is. |

## Already on `main` and not yet judged by him
- Random draw (no full-video review of `main` yet), source-transition glitch fix, end screen fix, watermark (small, bottom centre; he wants only the centre mark).
- Models: Gemini, with Groq and Kilo as backups for identify, labelling, grouping and the mechanic; planner and reference video are Gemini only (`docs/FALLBACK_CHAINS.md`).

## Decisions: do not do unless he asks
- No used-clips history between runs (he declined it).
- The further planner order that was only suggested.
- Any change to `v5-testing`.

## Not on `main`
- The stutter fix (neighbouring clips of one shot with a small skip) and the "Hydrogen reserved for the brain" change went with the deleted test branches; only his backup file has them.

## Open items
See [TODO.md](TODO.md). Also: `tests.test_pipeline` has one known failing test (beat snap needs `librosa`); `python tests/test_fetch.py` fails in the Claude sandbox on unchanged code too.

## Where things are
[MAP.md](MAP.md) (which files for which job), `docs/README.md` (all docs), `config/master_rendering_template.json` (the template). Gemini limits: KNOWLEDGE.md.
