# To-do list (every chat keeps this up to date)

## How to use it
- Read it right after HANDOVER.md. Continue what is waiting or in progress, unless the owner asks for something else.
- New task: add it with a date. When you start, mark it `[~]` and write the next step so another chat can take over. Tick each step as you finish it.
- Done: move it to Done with the commit id (keep the last 10).
- Save this file in the same commit as your change. If you stop with work unfinished (waiting for approval, long chat), push this file on its own.
- Note results that cost effort (cause, numbers), one line each, so no chat measures them twice. No tokens, footage or logs.

Marks: `[ ]` open, `[~]` in progress, `[?]` waiting for the owner, `[x]` done.

## Waiting or in progress
- `[?]` **Same clips repeat, some good clips are never used** (30 Dec 2026). **Built on branch `v5-testing`** (not on `main`): random draw among equal clips, no history (`scripts/random_pick.py`, test `tests/test_random_pick.py`). Simulated on 4 run logs: 40-60% of places had equals, 12-29 clips changed per video, no new rule errors. **Waiting for:** he runs the branch 2-3 times and reviews. Then: read the `PICK` lines and `_planner.random_pick` in the run logs; merge only if he says so.
  - `v6-testing` (30 Dec) = `v5-testing`, same cuts, plus named candidates such as `intro bus coming scene candidate 1`, all listed in `build/candidates.log` in the run's zip. He can test this branch instead of v5.
  - Evidence (run logs, 24 to 29 Dec): about two thirds of the usable seconds in `s01`-`s07` appeared in none of the last 4 videos.
  - Causes: (1) no memory between runs; (2) `catalog_tools.balanced_sample` shows the brain 360 of 413 eligible lines (29 Dec run) and drops lower-rated, shorter ones; (3) tiny intro and outro pools (trophy 1 clip, after_match 7) with strict scene rules; (4) `unsure` clips (34) were not used, clips labelled another player (59) are removed.
  - How the brain picks (checked in code): one request with the whole list, `temperature` 0.3, no tie-break rule; extra good clips are left out; code after it only moves, trims or drops, never swaps in a better clip.
  - He chose not to have a used-clips history. Unsure and removed clips are still never drawn.

## Open
- `[ ]` Glitch fix: the 29 Dec evening run used it; the owner has not said whether any flash remains.
- `[ ]` Render report of 27 Dec: 318 very short shots from 27.37 s (clip 12, `s07` 61.6 s). Not checked.
- `[ ]` Owner: revoke the pasted GitHub token. Put a clip in End screen `Default or other player`.

## Done
- `[x]` 30 Dec: this list and MAP.md added, shorter reading order.
- `[x]` 29 Dec: push with the token first (`b30f052`).
- `[x]` 29 Dec: glitch fix, source dissolves cut out (`dd83518`).
