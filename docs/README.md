# Documents: start here

| I want to... | Read |
|---|---|
| see the rules, limits and pacing the brain and the renderer follow | [RENDERING_TEMPLATE.md](RENDERING_TEMPLATE.md) (the file itself: `config/master_rendering_template.json`) |
| see which AI models each step tries, in order | [FALLBACK_CHAINS.md](FALLBACK_CHAINS.md) (**Fallback chains**) |
| see what changed in which version, and today's version | [VERSION_HISTORY.md](VERSION_HISTORY.md) |
| understand how a run works, step by step | [HOW_IT_WORKS.md](HOW_IT_WORKS.md) |
| set the workflow up (Apps Script, secrets, Drive folders) and read the mails | [SETUP_GUIDE.md](SETUP_GUIDE.md) |
| see what works today and what is still open | [STATUS.md](STATUS.md) |
| push code through the Make bridge (backup method) | [BRIDGE_BATCH.md](BRIDGE_BATCH.md) |
| find the Apps Script that receives the status mails and uploads the video | [apps-script/Code.gs](../apps-script/Code.gs) |
| read old notes | [archive/](archive/) |
| brief a new Claude chat on this project | [../claude/START_HERE.md](../claude/START_HERE.md) |

## Folder layout

```
README.md                 what the project is and how to run it
docs/
  README.md               this index
  RENDERING_TEMPLATE.md   the master rendering template, readable
  FALLBACK_CHAINS.md      the model chain of every AI step (changes with the code)
  EFFECTS.md              transition effects (branch v7-effects-testing)
  VERSION_HISTORY.md      versions and change records
  HOW_IT_WORKS.md         architecture and usage
  SETUP_GUIDE.md          setup and mails
  STATUS.md               state and open items
  BRIDGE_BATCH.md         pushing changes through Make
  ../apps-script/Code.gs    Apps Script (the one copy, deployed by the workflow Deploy to Google Apps Script)
  archive/                old notes kept for history, not used any more
```

## Current version

Workflow **v2**, permanent since 14 Dec 2026, on `main`. Earlier versions are retired.
