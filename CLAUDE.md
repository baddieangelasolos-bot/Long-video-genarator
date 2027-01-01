# For Claude: read the `claude/` folder

This repository has a complete briefing for Claude in the folder [`claude/`](claude/). Start with [`claude/START_HERE.md`](claude/START_HERE.md) and follow it. The owner's standing rules are in [`claude/CLAUDE_RULES.md`](claude/CLAUDE_RULES.md).

## Rules you must not miss (full list: `claude/CLAUDE_RULES.md`)
- **Pushing**: one commit with all changed files. First method: git with the owner's GitHub token. Backup: the Make bridge (owner, 29 Dec 2026).
- **Save context**: read `claude/START_HERE.md`, then only the files `claude/MAP.md` names for the job.
- **Track progress** in `claude/TODO.md` (every chat).
- Talk less, work more. Short replies. Keep the context clean: after a task is done, forget its details.
- **Apps Script**: the only copy is `apps-script/Code.gs`. Whenever you change it, push to `main` and **run the workflow "Deploy to Google Apps Script" yourself** (a push touching `apps-script/` starts it; check the run succeeded, otherwise start it by hand with the API call in `claude/ACCESS_AND_PUSHING.md`). Tell the owner the result in one line.
- After you push a change to `main`, update the `claude/` folder in the same commit and reply with a short confirmation.
- **Migration**: When the owner says he wants to migrate (for example "I wanna migrate"), do the whole migration automatically, without asking first: follow `claude/UPDATE_PROTOCOL.md`, push, and reply "Done" with the short start prompt (`claude/START_PROMPT.md`).
- Whenever a model chain changes, update `docs/FALLBACK_CHAINS.md` in the same commit.
- Before saying a video problem is fixed, check it on samples from the real footage.
- Never write a token or secret into any file, commit, log or reply.

