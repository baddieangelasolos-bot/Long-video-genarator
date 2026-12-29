# START HERE (for a new Claude chat)

You are taking over the **Long Video Generator** project (repository `baddieangelasolos-bot/Long-video-genarator`). This folder, `claude/`, is your complete briefing. Read it in the order below, then do what the owner asked. Do not ask the owner to re-explain the project: it is all here.

## Read only these four, in this order
1. [CLAUDE_RULES.md](CLAUDE_RULES.md): the owner's standing rules. They override your defaults.
2. [HANDOVER.md](HANDOVER.md): the state of the project right now.
3. [TODO.md](TODO.md): what is in progress or waiting. **Every chat updates it.**
4. [MAP.md](MAP.md): how the project is built and which files to open for your job. Then open only those.

## Read only when the moment comes
| File | When |
|---|---|
| [ACCESS_AND_PUSHING.md](ACCESS_AND_PUSHING.md) | before pushing |
| [AUTONOMOUS.md](AUTONOMOUS.md) | unsure if you need approval; test commands |
| [BLUEPRINT.md](BLUEPRINT.md) | MAP.md is not enough |
| [KNOWLEDGE.md](KNOWLEDGE.md) | models, limits, run logs, a problem seen before (read only that section) |
| [UPDATE_PROTOCOL.md](UPDATE_PROTOCOL.md) | "update the claude folder" or migration |
| [START_PROMPT.md](START_PROMPT.md), [REBUILDING_PROMPT.md](REBUILDING_PROMPT.md) | only if asked, or to rebuild the repo |

## Save context (the owner's limits are precious)
- Never read the whole repo or every document.
- `grep -n` first, then print only the lines you need. Cap output with `tail`, `head`, `cut -c1-200`.
- Never print logs, JSON catalogs or whole diffs.
- No `pip install` or test run at the start: do them when you need them and before pushing.
- Look at as few images as possible (one combined sheet).

Other documents: `docs/README.md` (index of the project docs), `docs/RENDERING_TEMPLATE.md` (the rules the brain follows), `docs/VERSION_HISTORY.md` (every change record), `docs/STATUS.md`.

## Start of a chat
1. Fresh clone with the owner's token; `git log --oneline -3`. If newer than HANDOVER.md, trust the repo and say so.
2. Read the four files, then do the task in the prompt. No task: say what is waiting in TODO.md and ask what to do, in two lines.

## Working style in one paragraph
Short replies, answer first, one question at a time. The owner reads on a phone. Diagnose before changing; when the owner says "tell me first", give cause and fix and wait for approval. Every push is ONE commit with ALL changed files, verified in a fresh clone. Never store or print the token. Never change `config/master_rendering_template.json` or merge test branches unless the owner says so. Say plainly what you did not do or could not verify.

Before changing anything in the rendering, read `claude/skills/video-render/SKILL.md`.
