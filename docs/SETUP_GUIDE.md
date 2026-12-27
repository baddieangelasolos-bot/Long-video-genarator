# Setup guide: Long Video Generator (master path, workflow v2)

Updated 30 Nov 2026. The workflow has run for real on GitHub Actions with real Gemini, Apps Script, Drive and mail
(the 27 Nov 2026 run made a video and exported it to Drive). Status and open items: [STATUS.md](STATUS.md).

## 0. Security first (5 min)
1. Revoke every GitHub token and Gemini key ever pasted in chat (GitHub > Settings > Developer settings > Tokens; Google AI Studio > API keys). Create a NEW Gemini key.
2. The repo can stay public: footage, the video and the logs never go into the repo. In a public repo the workflow also skips the artifact uploads and the fallback release (both only run in a private repo); the video goes to Drive and the logs go by mail.
3. `security-guard` scans every push (and weekly) for keys, tokens, webhook URLs, e-mail addresses and Drive ids, in the files and the git history. On a finding you get a red check and an alert mail with a DONE button that opens `security-remediate` (owner only).

## 1. The repo on GitHub
Repo: baddieangelasolos-bot/Long-video-genarator, default branch `main`.
- Required: `.github/workflows/ingest_drive.yml`, `autonomy/`, `pipeline/`, `scripts/`, `config/master_rendering_template.json`, `known_good/`, `requirements.txt`.
- `main` holds workflow v2, the permanent version (since 14 Dec 2026). See README.

## 2. Apps Script (status mails + Drive export)
1. script.google.com > New project > delete the sample > paste apps-script/Code.gs > Save.
2. Run `initialSetup` (grant permission: Advanced > Go to project). Copy WEBHOOK_TOKEN from View > Execution log.
3. Optional: pin the export folder: run `setOutputsFolder('<YOUR_DRIVE_FOLDER_ID>')` (edit the id in the call, run once). `showOutputsFolder` confirms.
4. Deploy > New deployment > Web app > Execute as: Me; Who has access: Anyone > copy the /exec URL.
5. After any later code edit: Deploy > Manage deployments > Edit > New version.

## 3. GitHub secrets
Repo > Settings > Secrets and variables > Actions > New repository secret:
| Name | Value |
|---|---|
| GEMINI_API_KEY | new AI Studio key (required: labelling and the brain) |
| GROQ_API_KEY | optional: free Groq models as fallbacks ([FALLBACK_CHAINS.md](FALLBACK_CHAINS.md)) |
| KILO_API_KEY | optional: free Kilo Gateway models as fallbacks |
| APPS_SCRIPT_URL | the /exec URL |
| WEBHOOK_TOKEN | token from step 2 |
| MAIL_USER, MAIL_APP_PASSWORD, MAIL_TO | the log mail after every run, and the SMTP fallback for status mails (Gmail app password: Google Account > Security > 2-Step Verification > App passwords). Without them the log step prints "secrets missing" |
| BUILTIN_FILES_JSON | optional: a fixed file list, used only with USE_BUILTIN_FILES=1 |

Settings > Actions > General: allow actions; workflow permissions can stay default (the file requests contents: write).

Optional switches (runner environment; the workflow file sets none of them except USE_AI and RENDER_PRESET):
| Switch | Default | Effect |
|---|---|---|
| PLANNER_BUDGET_MIN | 45 | time budget of the whole brain step |
| GEMINI_API_VERSION | v1beta | Gemini API version of the brain (v5.2) |
| GEMINI_MAX_TIERS | 32 | models tried per router step |
| ALLOW_OFFLINE_PLANNER | unset | 1 = when no brain model can plan, use the offline planner instead of stopping |
| EMAIL_LOGS_ALWAYS | on | 0 = mail the logs only after failures |
| FETCH_MAX_SOURCES | 12 | how many source videos are used (the newest) |
| USE_BUILTIN_FILES, SKIP_FETCH | unset | fixed file list / skip the download (tests) |
| MASTER_RENDER | 1 | 0 = the old render path (beat grid, style, grade, old renderer) |
| USE_AI | 1 | 0 = no Gemini in identify and the old path; labelling and the brain still use Gemini |
| MAX_FPS, FPS_OVERRIDE, RENDER_PRESET, RENDER_CRF, FINAL_LEN | | old render path only. The master path takes 60 fps, CRF 18 and preset slow from the template |

PLAYER_NAME and CLUB_NAME (repository Variables) are legacy: PLAYER_NAME is trusted only when a source file name contains that person.

## 4. Drive (dynamic sources)
Folder tree (created by Apps Script setup): `resources/source video`, `resources/audio file`, `resources/reference videos` (optional), `outputs`.
- Every run uses what is IN these folders: all source videos (newest 12 if more, FETCH_MAX_SOURCES), the newest audio file, the newest reference video. Any player, any number of clips. Nothing is hard-coded.
- Run `shareResourceFolders` ONCE in the Apps Script editor (makes ONLY the three resource folders view-by-link so the runner can download; outputs is never shared). Then `testListSources` and read the log: your files must be listed.
- End screen: the Drive folder `End screen` (in the same root as `resources`) holds one subfolder per player: `Ronaldo`, `Neymar`, `Messi`, `Lamine Yamal` and `Default or other player`, each with the clip(s); the newest video of the right subfolder is added after the music. `shareResourceFolders` shares this folder too (run it once after pasting the new Apps Script). No clip or folder = no end screen, with a notice.
- Watermark: put it in the Drive folder `Watermark` (same root as `resources`). The newest file is used: a picture on a green or blue screen, a PNG with its own transparency, or a video (used as a still picture). It always goes small at the bottom centre (169 px wide on a 1920x1080 frame, a tall logo at most 80 px high, centred at 960, 888), blend Overlay 70 percent, on every clip except the end screen.
- Old fixed files: USE_BUILTIN_FILES=1 (on purpose only). Explicit list: RELAY_FILES_JSON / the `files_json` run input (must be empty for Drive discovery).
- Player/club title: Gemini reads visible text cues only (never faces); backups: `autonomy/overrides.json` (fields player, club; empty = no override, wins over everything), file names, neutral title HIGHLIGHTS.
- Target player only (v2): identify also reads his shirt number, shirt name and kit colours. Optional extra cues in `autonomy/overrides.json`: `"number": "7"`, `"shirt_name": "RONALDO"`. If no player name is found, clips are not filtered and the report says so.
- `ref.mp4` (the reference) is never used as footage.

## 5. Run
1. Actions tab > ingest-drive > Run workflow (leave defaults). Only the owner can start it; one run at a time. Job limit: `timeout-minutes: 360`.
2. Measured: 47.7 minutes on 27 Nov 2026 for about 30 minutes of footage (cutting and labelling about 15 min, brain about 4.5 min, render about 10 min). Downloads of big Drive files can hit Drive quotas; the Mechanic waits and retries.
3. Result: the video in Drive `outputs` (`<Player>_Highlights.mp4`), status mails from Apps Script, and the log mail.
4. Useful lines in the run log (build.log): `[fetch] Drive folders: N source video(s)`, `CATALOG {...}` (labelling result), `Brain models` and `produced a valid plan`, `export preflight: PREFLIGHT OK`.

## 6. Reading the mails
- SUCCESS: all good. SUCCESS WITH WARNINGS: read "could NOT fix" (for example: labelling failed, so scenes were chosen blind).
- Footage and plan report: footage found per type, the numbered moments (v2: goal_1 with its parts; other players' moments are other_goal_n ...), the TARGET PLAYER ONLY line (what was removed), what each section used, MISSING / SHORT lines.
- HALTED: Gemini brain unavailable - run again after <time>: no model could make a valid plan; no video was made. The time is labelled EXACT, SAFE or SUGGESTION and shown in Dhaka time, UTC and Pacific.
- HALTED: needs you: for example NEEDS MORE SOURCE VIDEO (not enough footage for the music length), or a protected goal (1920x1080, the frame rate, the length) was violated. Nothing was loosened.
- Run logs attached / FAILED - logs attached / BRAIN UNAVAILABLE - logs attached: `pipeline-logs.zip` with build.log, alerts.log, analysis/*.json, timeline.json and the render report; the body starts with the PLANNING BRAIN block.
- Gemini patches from the Mechanic are temporary. If one helped, its diff is in the mail; commit it yourself if you approve.
- Suggestions arrive as a separate notice; nothing is applied automatically.

## 7. After a run
Watch the video yourself (the checks measure numbers, not taste).
Old render path only: approved plans can be added to known_good/ (a plan only replays for the exact same input set).

## 8. Known limits and risks
- Gemini free-tier quotas are per Google project and per model, reset at midnight Pacific time; labelling, identify and the brain share them.
- The brain reads only text (labels and short descriptions); only the labelling step sees pictures.
- Public repos have free standard Actions minutes; private repos have a monthly allowance (check your plan). A full run is long on the standard runner.
- Drive limits downloads of much-downloaded files; re-run later if the fetch fails.
- Delete tokens when finished.

## Apps Script auto-deploy (23 Dec 2026)
`apps-script/Code.gs` is the only copy of the Apps Script code. A push to `main` that changes `apps-script/` runs the workflow `Deploy to Google Apps Script` (or run it by hand: Actions > Deploy to Google Apps Script > Run workflow). It tests the code, pushes it with clasp to the project "Long video genarator" and moves the web app deployment to the new code: same `/exec` URL, same token, nothing pasted by hand.
One-time setup (same as the youtube-shorts-workflow repo):
1. Apps Script API on: https://script.google.com/home/usersettings > Google Apps Script API > On.
2. Script ID: open the project > Project Settings (gear) > IDs > Script ID > copy.
3. Clasp login: on a computer or Termux run `npx @google/clasp login` (same Google account as the project), then copy the whole content of `~/.clasprc.json`. (The same value as the secret `CLASPRC_JSON` of the youtube-shorts repo works; GitHub never shows a secret again, so copy it from the file.)
4. GitHub repo Long-video-genarator > Settings > Secrets and variables > Actions > New repository secret: `CLASPRC_JSON` = the file content, `SCRIPT_ID` = the Script ID. Optional `DEPLOYMENT_ID` (Deploy > Manage deployments > the web app's Deployment ID): only needed when the project has more than one versioned deployment.
5. Run the workflow once. The first run also brings the end screen code (and `shareResourceFolders`) into the project; run `shareResourceFolders` once in the editor afterwards.
The workflow keeps the project's own `appsscript.json` (scopes, web app settings): it pulls it before pushing. A broken script is not deployed: the tests run first. Revoke nothing: no secret is ever written to the repo.

