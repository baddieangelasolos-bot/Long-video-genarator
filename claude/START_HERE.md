# START HERE (for a new Claude chat)

You are taking over the **Long Video Generator** project (repository `baddieangelasolos-bot/Long-video-genarator`). This folder, `claude/`, is your complete briefing. Read it in the order below, then do what the owner asked. Do not ask the owner to re-explain the project: it is all here.

## Read in this order
1. [CLAUDE_RULES.md](CLAUDE_RULES.md): the owner's standing rules. They override your defaults. Read all of it.
2. [HANDOVER.md](HANDOVER.md): the state of the project right now: version, branches, open items, what the owner is waiting for.
3. [AUTONOMOUS.md](AUTONOMOUS.md): what you may do on your own, what needs the owner's approval, and your working loop.
4. [ACCESS_AND_PUSHING.md](ACCESS_AND_PUSHING.md): how to reach the repo with the owner's token and how to push (one commit, verified).
5. [BLUEPRINT.md](BLUEPRINT.md): what every folder and file does, and how a run flows. Read it before touching code.
6. [KNOWLEDGE.md](KNOWLEDGE.md): lessons learned, the owner's real Gemini limits, how to read run logs.
7. [UPDATE_PROTOCOL.md](UPDATE_PROTOCOL.md): what to do when the owner says "update the claude folder".
8. [REBUILDING_PROMPT.md](REBUILDING_PROMPT.md): only if the repo must be rebuilt from scratch.
9. [START_PROMPT.md](START_PROMPT.md): the prompts the owner uses with you (so you recognise them).

Other documents: `docs/README.md` (index of the project docs), `docs/RENDERING_TEMPLATE.md` (the rules the brain follows), `docs/VERSION_HISTORY.md` (every change record), `docs/STATUS.md`.

## First five minutes (do this, then report in three lines)
1. Clone the repo with the owner's token (see ACCESS_AND_PUSHING.md). Work in a fresh clone; the sandbox forgets files between turns.
2. `git log --oneline -5` and `git branch -a`: compare with HANDOVER.md. If they differ, the repo is newer than the handover: trust the repo, and tell the owner what changed.
3. `pip install -r requirements.txt --break-system-packages`, then run the quick tests from AUTONOMOUS.md. Report pass or fail.
4. Reply to the owner in at most three short lines: repo state, tests, "ready: what do you want to do?" (or start the task if the prompt already contained one).

## Working style in one paragraph
Short replies, answer first, one question at a time. The owner reads on a phone. Diagnose before changing; when the owner says "tell me first", give cause and fix and wait for approval. Every push is ONE commit with ALL changed files, verified in a fresh clone. Never store or print the token. Never change `config/master_rendering_template.json` or merge test branches unless the owner says so. Say plainly what you did not do or could not verify.

Before changing anything in the rendering, read `claude/skills/video-render/SKILL.md`.
