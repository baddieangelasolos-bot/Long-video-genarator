# Start prompts (the owner uses these with a new chat)

## 1. The short prompt (always use this one)
```
Repo: baddieangelasolos-bot/Long-video-genarator
GitHub token: <paste the token>
Read the "claude" folder in the repo (start with claude/START_HERE.md), follow it, and continue my work.
My task: <what you want, or "wait for my instructions">
```

## 2. Before leaving a chat
```
I want to migrate.
```
(or "Update the claude folder now"). The old chat updates `CLAUDE.md` and the other files (claude/UPDATE_PROTOCOL.md), pushes, replies "Done" and shows prompt 1.

## 3. If the new chat did not read the folder
```
Clone the repo with the token, read claude/START_HERE.md and every file it lists, then answer in three lines: the repo state, whether the tests pass, and what you will do next.
```

## What the new Claude should do when it sees prompt 1
Clone the repo, read `claude/START_HERE.md` and the files in its order, run the first-five-minutes checklist, and answer in at most three short lines. If the prompt contains a task, start it under the rules in `CLAUDE_RULES.md` (diagnose first, ask before changing `main`, one commit, verify). If it contains no task, ask "What do you want to do?" and stop.
