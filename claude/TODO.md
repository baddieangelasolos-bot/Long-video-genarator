# To-do list (every chat keeps this up to date)

## How to use it
- Read it right after HANDOVER.md. Continue what is waiting or in progress, unless the owner asks for something else.
- New task: add it with a date. When you start, mark it `[~]` and write the next step so another chat can take over. Tick each step as you finish it.
- Done: move it to Done with the commit id (keep the last 10).
- Save this file in the same commit as your change. If you stop with work unfinished (waiting for approval, long chat), push this file on its own.
- Note results that cost effort (cause, numbers), one line each, so no chat measures them twice. No tokens, footage or logs.

Marks: `[ ]` open, `[~]` in progress, `[?]` waiting for the owner, `[x]` done.

## Waiting or in progress
- `[?]` **Same clips repeat, some good clips are never used** (30 Dec 2026). Cause found, **no code changed**; do not change or push code without his approval.
  - Evidence (run logs, 24 to 29 Dec): about two thirds of the usable seconds in `s01`-`s07` appeared in none of the last 4 videos.
  - Causes: (1) no memory between runs; (2) `catalog_tools.balanced_sample` shows the brain 360 of 413 eligible lines (29 Dec run) and drops lower-rated, shorter ones; (3) tiny intro and outro pools (trophy 1 clip, after_match 7) with strict scene rules; (4) `unsure` clips (34) were not used, clips labelled another player (59) are removed.
  - How the brain picks (checked in code): one request with the whole list, `temperature` 0.3, no tie-break rule; extra good clips are left out; code after it only moves, trims or drops, never swaps in a better clip.
  - **Owner's idea (30 Dec), the current plan:** where several clips are equal for one slot, pick one at random. Checked: works if **code** (not the brain) draws, **after** the plan, from the whole catalog.
  - Test on 4 run logs (same type, player status, role, quality 4-5, long enough; goals and celebrations kept): 59% of slots (120 of 204) had another candidate; two draws from one plan shared 33-70% of clips. Among same type and quality the brain leaned to earlier-listed clips (mean position 0.43, 0.5 = none; 168 picks; mild, not proof).
  - Build on approval: (1) plan as now; (2) `find equals` per slot; (3) draw never-used first (history in his Drive through the Apps Script), random among them; (4) swap a goal only as a whole with its celebration; (5) re-run the rule check, keep the original clip if a swap breaks it; (6) log swaps; tests.

## Open
- `[ ]` Glitch fix: the 29 Dec evening run used it; the owner has not said whether any flash remains.
- `[ ]` Render report of 27 Dec: 318 very short shots from 27.37 s (clip 12, `s07` 61.6 s). Not checked.
- `[ ]` Owner: revoke the pasted GitHub token. Put a clip in End screen `Default or other player`.

## Done
- `[x]` 30 Dec: this list and MAP.md added, shorter reading order.
- `[x]` 29 Dec: push with the token first (`b30f052`).
- `[x]` 29 Dec: glitch fix, source dissolves cut out (`dd83518`).
