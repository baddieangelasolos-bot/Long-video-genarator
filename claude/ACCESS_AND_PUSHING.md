# Access and pushing

## Facts
- Repository: `https://github.com/baddieangelasolos-bot/Long-video-genarator` (public: cloning needs no token). Owner account: `baddieangelasolos-bot`. Default branch: `main`.
- The owner gives you a fine-grained GitHub token in the chat (it starts with `github_pat_`). It is needed to **push**. Scope needed: Contents read and write for this repository (plus Workflows only if you must change `.github/workflows/*`).
- **The token is never written anywhere**: not in a file, commit, git config, memory, log or reply. Do not echo it in commands whose output you show. Remind the owner to revoke it when the job is done.

## Apps connected in the owner's Claude chat (checked 27 Dec 2026)
| App | Used for in this project |
|---|---|
| Gmail | read the run mails; `pipeline-logs.zip` is attached to them |
| Google Drive | look at the project folders (footage, `Watermark`, `End screen`, outputs) |
| GitHub | repository access (pushes use the owner's token, below) |
| Make | the "Claude Control Bridge" push scenario (below) |
| Google Sheets, Vercel, vidIQ | connected, not used by this project |

A new chat may have a different list: ask the connector list rather than assuming.

## Your sandbox
- Files are forgotten between turns: clone at the start of work, re-clone if the folder is gone.
- Network works for github.com, api.github.com, raw.githubusercontent.com, pypi.org, npm, archive.ubuntu.com (apt works, for example `tesseract-ocr`). FFmpeg and Node are installed. Install Python packages with `--break-system-packages`.

## Pushing with git and the owner's token (FIRST method, any size)
```bash
git clone -q https://github.com/baddieangelasolos-bot/Long-video-genarator.git && cd Long-video-genarator
git config user.name "Claude"      # and set user.email to any no-reply address (never write a real e-mail address into a file: the secret scanner flags it)
# ... make changes, run tests ...
git add -A && git commit -q -m "one clear message"          # ONE commit with ALL changed files
T='<the owner token>'
H="Authorization: Basic $(printf 'x-access-token:%s' "$T" | base64 -w0)"
git -c http.extraHeader="$H" push -q https://github.com/baddieangelasolos-bot/Long-video-genarator.git main:main
# a new branch:  git push ... HEAD:refs/heads/<name>
```
Pipe push output through `sed "s/$T/***/g"` if you show it. Check `git remote -v` and `.git/config` contain no token.

## Pushing with the Make bridge (BACKUP: no token, or git push fails)
- Make scenario "Claude Control Bridge", id `8421192`. Call it with the Make tool `scenario_run` (scenarioId `8421192`) or, when it exists, the direct tool `s8421192_claude_control_bridge`.
- Inputs: `body`, `body2`, `body3`, `lookup_url`, `method`, `url`, `url2`, `url3`. Modes (batch commit, single file, new branch, blob) and the placeholder words (`__TREE__`, `__TREE2__`, `__PARENT__`, `__COMMIT__`, `__SHA__`) are in `docs/BRIDGE_BATCH.md`. File contents must never contain those placeholder words.
- The bridge returns no output: always verify with `git ls-remote` and a fresh clone.
- Size: the direct tool carried a 107 KB batch in one call. Through `scenario_run`, a 58 KB batch failed twice (and a 43 KB one failed on 23 Dec 2026, so every big push since then went through git with the owner's token) ("The connector's server returned an error") while a tiny call worked. For big pushes use git.
- The bridge token cannot write `.github/workflows/*`.

## Apps Script deploy workflow (start and check it yourself)
```
curl -s -X POST -H "Authorization: Bearer $T" -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/baddieangelasolos-bot/Long-video-genarator/actions/workflows/deploy_apps_script.yml/dispatches -d '{"ref":"main"}'   # 204 = started
curl -s -H "Authorization: Bearer $T" "https://api.github.com/repos/baddieangelasolos-bot/Long-video-genarator/actions/workflows/deploy_apps_script.yml/runs?per_page=1"
```
Read `status` and `conclusion` of the newest run (wait about 60 s). The token (`$T`) must have Actions read and write; never print it.

## Verify every push
```bash
git ls-remote https://github.com/baddieangelasolos-bot/Long-video-genarator refs/heads/<branch>     # your commit id
git clone -q -b <branch> https://github.com/baddieangelasolos-bot/Long-video-genarator /tmp/check
# compare each changed file with cmp, run the tests in /tmp/check, run security/scan_secrets.py
```
Report the commit id and "verified" only after this.

## If you cannot reach GitHub or have no token
Say so in one line. Do not pretend. Offer to prepare the change and give the owner the files or a patch.
