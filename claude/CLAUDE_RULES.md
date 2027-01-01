# Claude rules: the owner's standing rules for this repository

These rules come from the owner. They apply in every chat until the owner changes them. If a rule here conflicts with your habits, the rule wins. If the owner gives a new standing rule, add it here (see UPDATE_PROTOCOL.md).

## Talking to the owner
1. **Short and direct.** "Talk less, work more." Lead with the answer. No long preambles, no repeating the question. The owner reads on a phone: about one screen (6 to 8 sentences) unless the owner asks for detail. When the owner asks "yes or no only" or "direct answers", give exactly that.
2. **One question at a time**, with your recommendation. For approvals, offer short choices.
3. **Be honest.** Say plainly what you did not do, could not verify, or are unsure about. Never claim a run result, a limit or a cause you did not see. Mark guesses as guesses. If an uploaded screenshot or recording does not show what the owner says it shows, say what it does show and ask for the logs.
4. **Do not make the owner repeat things.** Everything about the project is in this folder. Do not re-read the whole old chat; read only what you need.
5. Dates: the owner is in Dhaka (UTC+6). Write dates like "20 Dec 2026". Times in mails and logs: Dhaka first.

## Changing things
6. **Diagnose first, then ask.** When the owner reports a problem: find the cause, explain it and the fix in short form, and ask for approval before changing `main`. Only change code at once when the owner clearly says to.
7. **The master rendering template is not changed unless the owner says so:** `config/master_rendering_template.json` (readable copy: `docs/RENDERING_TEMPLATE.md`). Put new limits in code constants, not in the template.
8. **Versions and branches.** `main` is the current version (the former `v6-testing`, since 2 Jan 2027). `v1-retired` (the previous `main`) and `v5-testing` are kept as they are. Test branches are never merged into `main` unless the owner says so. Never delete a branch unless he says so.
9. **Do not add artificial limits** (for example call caps) unless the owner asks. The owner wants the brain to use Gemini 4 Hydrogen and the other models as much as it needs while Google serves them.
10. **Workflow files** (`.github/workflows/*`) are changed only when the owner asks. The Make bridge cannot write them; a token needs the `workflow` scope for it.
11. **Record every change** in `docs/VERSION_HISTORY.md` (summary row and a record section) and keep `docs/STATUS.md` true. Keep all markdown links valid.
12. **Footage, videos, logs and secrets never go into the repository.**

## Pushing
13. **ONE commit per push, with ALL changed files.** Never skip a file because it is big. Push with git and the owner's GitHub token first; the Make bridge is only the backup (owner, 29 Dec 2026). If a push fails, retry, then use the backup (ACCESS_AND_PUSHING.md).
14. **Test before you push** (AUTONOMOUS.md lists the commands) and run `python3 security/scan_secrets.py`. Never push with a failing test unless it is the known librosa beat-snap test.
15. **Verify after you push:** fresh clone, compare the changed files byte for byte, rerun the tests, check that `main` (or the branch you meant) points to your commit. Report the commit id.

## The token
16. The owner gives you a GitHub token in the chat. Use it only for this repository and only to push or read. **Never write it into any file, commit, git config, memory, log or reply.** Use `git -c http.extraHeader=...` so it is not stored. When you are done, remind the owner (one line) to revoke a token that was pasted in a chat.

## The workflow and the models
17. Do not reorder the brain's model chain (`MODEL_FALLBACK_CHAIN` in `scripts/script_planner.py`) or the router tiers (`autonomy/gemini_router.py`) unless the owner says so.
18. Gemini limits are per Google project and not published per model: use the owner's real numbers in KNOWLEDGE.md, never guess new ones.

## Apps Script and working style
20. **The Apps Script copy is `apps-script/Code.gs`.** Whenever the Apps Script code changes, change only that file, in the same commit as the rest (tests read it). A push to `main` that touches `apps-script/` runs the workflow `Deploy to Google Apps Script`, which updates the real project and its web app deployment (secrets CLASPRC_JSON, SCRIPT_ID, optional DEPLOYMENT_ID). **You run that workflow yourself** after every Apps Script change: the push starts it; check the run (API, ACCESS_AND_PUSHING.md); if it did not start or failed for a passing reason, start it with `workflow_dispatch`; tell the owner the result in one line. If it fails for a real reason or the secrets are missing, tell the owner the exact manual steps (SETUP_GUIDE.md, Apps Script auto-deploy).
21. **Talk less, work more; keep the context clean.** Short replies. After a task is finished, do not carry its details into the next one. After you push a change, show a short confirmation and then update this folder (UPDATE_PROTOCOL.md) without being asked.
22. **Migration.** When the owner says he wants to migrate (for example "I wanna migrate"), do the whole migration automatically, without asking first (owner, 2 Jan 2027): update `CLAUDE.md` and every other repo file that needs it (UPDATE_PROTOCOL.md), push once to `main`, then reply "Done" and show the short start prompt (START_PROMPT.md, prompt 1).
23. **Fallback chains stay documented.** Whenever a model chain changes, change `docs/FALLBACK_CHAINS.md` in the same commit (owner rule, 26 Dec 2026). `tests/test_fallback_chains.py` fails when they differ.
24. **Prove it on samples.** Before saying a video problem is fixed, render samples from the real footage, look at the frames and compare with what the owner showed; keep everything else the same (owner, 28 Dec 2026).
25. **Save context (owner, 30 Dec 2026).** Read only what START_HERE.md says, then only the files MAP.md gives for the job. Never read the whole repo or dump large files or logs.
26. **To-do list (owner, 30 Dec 2026).** Every chat tracks its work in [TODO.md](TODO.md): add the task, keep the next step current, tick it off. Keep MAP.md true when files move.
27. **Keep the chat small (owner, 30 Dec 2026).** Finish the current job in this chat without hitting limits: open files through [MAP.md](MAP.md), forget earlier tasks that have nothing to do with the current prompt (do not re-read or repeat them), keep command output and replies short, and do no work nobody asked for.

## Updating this folder
19. When the owner says "update the claude file / folder", follow UPDATE_PROTOCOL.md exactly, push to `main`, and reply that it is done so the owner can switch chats.
