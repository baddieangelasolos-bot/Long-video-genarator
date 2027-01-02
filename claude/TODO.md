# To-do list (every chat keeps this up to date)

## How to use it
- Read it right after HANDOVER.md. Continue what is waiting or in progress, unless the owner asks for something else.
- New task: add it with a date. When you start, mark it `[~]` and write the next step so another chat can take over. Tick each step as you finish it.
- Done: move it to Done with the commit id (keep the last 10).
- Save this file in the same commit as your change. If you stop with work unfinished (waiting for approval, long chat), push this file on its own.
- Note results that cost effort (cause, numbers), one line each, so no chat measures them twice. No tokens, footage or logs.

Marks: `[ ]` open, `[~]` in progress, `[?]` waiting for the owner, `[x]` done.

## Waiting or in progress
- `[?]` **Transition effects** (2 Jan, branch `v7-effects-testing` only; `main` untouched on his order): built and tested in the sandbox. Waiting for his full run of that branch and his verdict. Then: tune `scripts/transitions.py` or `config/effects.txt`, or merge if he says so.
- `[?]` **Random draw among equal clips** (on `main`): waiting for his review of a full run. Read the `PICK` lines and `build/candidates.log` in the run's zip.
- `[?]` Asked him 2 Jan: add the new Drive naming to `v5-testing`? No answer; leave `v5-testing` unchanged until he says yes.

## Open
- `[ ]` First run of the new `main`: check the Drive name (`player + song`).
- `[ ]` Glitch fix: the owner has not said whether any flash remains.
- `[ ]` Render report of 27 Dec: 318 very short shots from 27.37 s (clip 12, `s07` 61.6 s). Not checked.
- `[ ]` End screen subfolder `Default or other player` was empty (26 Dec): other players get no end screen until a clip is there.
- `[ ]` Owner: revoke the GitHub token pasted in chat (remind once).

## Done
- `[x]` 2 Jan 2027: migration; "I wanna migrate" now starts it automatically (rule 22).
- `[x]` 2 Jan 2027: `v6-testing` became `main`, old `main` kept as `v1-retired`, other branches deleted (not `v5-testing`); Drive names `player + song`. The stutter fix of the deleted test branch is not on `main`.
- `[x]` 30 Dec: this list and MAP.md added, shorter reading order.
- `[x]` 29 Dec: push with the token first (`b30f052`).
- `[x]` 29 Dec: glitch fix, source dissolves cut out (`dd83518`).
