# Rebuilding prompt

Use this only if the repository is lost or must be rebuilt from scratch. Give it to Claude together with the files in `docs/` and `config/master_rendering_template.json` (the template is the source of truth for every number). The existing code in this repository is the reference implementation: read `claude/BLUEPRINT.md` first.

---

**Prompt**

Build, in one GitHub repository, a fully automatic football highlight video generator that runs on GitHub Actions and is started by hand.

**Goal.** From the clips and the one music file in a Google Drive folder tree, make one long highlight video of the featured player: 1920x1080, 60 fps, H.264 (CRF 18, preset slow), a 2:1 letterbox, no text on the picture, length equal to the audible part of the music (rounded down to half a second), audio with a limiter near -1 dB and a fade-out. Upload the result to the Drive `outputs` folder and send status and log mails.

**Inputs.** Drive folders `resources/source video` (any number of clips; use the newest 12), `resources/audio file` (use the newest), `resources/reference videos` (optional, never used as footage), `outputs`. A Google Apps Script web app (secrets `APPS_SCRIPT_URL`, `WEBHOOK_TOKEN`) lists the folders, receives status events and creates the resumable upload session. Secrets: `GEMINI_API_KEY`, `MAIL_USER`, `MAIL_APP_PASSWORD`, `MAIL_TO`. Only Gemini and Gemma models through the Gemini API are used.

**Workflow** `ingest-drive`: `workflow_dispatch` only, only the repository owner, one run at a time, 360-minute limit. A supervisor script (the Mechanic) runs the stages, retries and repairs known problems, asks Gemini about unfamiliar errors and mails what happened. Stages: prepare, fetch (byte-exact download, rename `s01.mp4`...), inventory, identify (Gemini reads visible text cues only: player, club, shirt number and name, kit colours; never faces), scan (frame differences, frame hashes, repeated footage found and excluded), plan (cut each source into camera shots, contact sheets of 8 windows, Gemini vision labels every window: shot type from the template's list, quality 1 to 5, view, replay, a short description, whether the main player is the target player; then group windows into numbered moments such as goal_1 with its live shot, replays and its own celebration; other players' footage is removed), master_plan (the brain), master_render, qa, verify_output, export, then mail the logs after every run.

**The brain.** A Gemini model chain (primary `gemini-4-hydrogen`, then `gemini-3.8-flash`, `gemini-3.6-flash`, the lite models, older and open models, rolling aliases) writes the whole edit plan as JSON, with the complete master rendering template, its rulebook, limits, pacing and schema in the prompt and the shot catalog as text lines. Code repairs and validates every answer (windows inside one catalog segment of the right type, no overlapping windows, clip lengths, section budgets, composition rules, celebration only right after a goal, no repeated footage, skills lead the main part, intro opens with bus footage when it exists). If no model produces a valid plan the run stops with a mail and makes no video. A deterministic offline planner exists only as a switched-off fallback.

**The master rendering template** is one JSON file, `config/master_rendering_template.json`: `render_spec`, `constraints` (sections intro/main/outro with shares, lengths, clip lengths and allowed types; goal, face and wide limits; celebration rule), `planning_rulebook` (rules G, I, T, M, O, N in plain language), `pacing_fingerprint` (clip lengths measured on the owner's reference edit), `timeline_schema` and an example. Reproduce it from `docs/RENDERING_TEMPLATE.md` and never change a number without the owner.

**Renderer.** Render every clip with FFmpeg frame-exactly (seek before the input, re-encode), join without re-encoding, add the music. Hard cuts only.

**Safety.** No footage, video or log in the repository. A secret scanner runs on every push and weekly. Tests for every module with Gemini mocked (unit tests plus an end-to-end test with real FFmpeg).

**Documents.** `README.md`, `docs/` (index, how it works, rendering template, version history, setup guide, status), and the `claude/` folder.

Deliver the code, the tests, the docs and the workflow file, and report what you verified.
