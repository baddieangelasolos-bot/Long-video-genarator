# Update protocol: when the owner says "update the claude file" (or folder) or that he wants to migrate

When the owner says he wants to migrate (for example "I wanna migrate"), do the whole migration automatically, without asking first: run every step below by yourself. The owner says this before moving to a new chat. Your job: make `claude/` true and complete for the next Claude, push it, and tell the owner it is done.

## Steps
1. **Get current.** Fresh clone of `main`; `git log --oneline -10`; `git ls-remote` for every branch and its commit id.
2. **Collect what changed since this folder was last written** (from this chat, only facts you did or verified):
   - tasks and progress -> `TODO.md`; files added, moved or repurposed -> `MAP.md`;
   - new standing rules or corrections from the owner -> `CLAUDE_RULES.md` (one numbered rule each, in the owner's words where you can);
   - state: version, branches and their commit ids, what was tested, what the owner is waiting for, open items, known problems, decisions (including what the owner decided NOT to do) -> `HANDOVER.md` (rewrite the table and the open items; change the "Written <date>" line);
   - new or removed files, stages, switches, secrets, models -> `BLUEPRINT.md`;
   - new lessons, limits, failure causes, ways of reading logs -> `KNOWLEDGE.md`;
   - changes in what you may do alone, or in the working loop and test commands -> `AUTONOMOUS.md`;
   - new ways to access or push, size limits, tool names -> `ACCESS_AND_PUSHING.md`;
   - architecture changes -> `REBUILDING_PROMPT.md`;
   - a better start prompt -> `START_PROMPT.md`.
3. **Remove what is no longer true** (a branch that was merged or deleted, an open item that was closed). Keep each file short and factual. Never paste chat text, logs or file contents.
4. **Never write the token** or any secret. Run `python3 security/scan_secrets.py` (must say CLEAN). Check that every markdown link in `claude/` and `docs/` resolves.
5. **Record it:** add one line to the summary table and a short record in `docs/VERSION_HISTORY.md` ("claude folder updated, date, what changed").
6. **Push once** to `main` (all changed files, one commit, message "Claude folder updated: <what changed>"), even if you were working on a test branch (the folder lives on `main`). Verify in a fresh clone.
7. **Reply to the owner**: start with "Done", then (three lines at most) "Claude folder updated (commit <id>). Changed: <one line>. You can switch to the new chat." Then show the short start prompt from `START_PROMPT.md` (prompt 1). Also update the root `CLAUDE.md` when a rule in it changed (it must match `CLAUDE_RULES.md`).

## Do not
- Do not update the folder on your own initiative, except (a) to fix a wrong fact you notice (then say so) and (b) after every change you push to `main` (owner rule, 23 Dec 2026): then update it in the same commit and keep the reply to a short confirmation.
- Do not invent state: if you did not verify a branch or a test, write "not verified".
- Do not touch code, workflows or the template while updating the folder.
