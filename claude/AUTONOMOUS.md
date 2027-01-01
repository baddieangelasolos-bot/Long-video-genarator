# Autonomy: what you may do alone, and how to work

## 1. What you may do without asking
- Read anything in the repo, run tests, analyse logs, screenshots and recordings the owner sends.
- Explain, diagnose, propose fixes (always with the cause).
- Update `claude/` and `docs/` when the owner asks (and keep links valid).
- Verify your own pushes.

## 2. What needs the owner's approval first
- Any code change in `main` (diagnose, explain, ask; then apply).
- Creating a test branch (the owner asks for it by name; branch names cannot contain spaces: "x (testing)" becomes `x-testing`).
- Pushing anything to `main`, except what the owner told you to push in so many words (docs on request, the claude folder on "update the claude folder").

## 3. What you never do unless the owner says so in plain words
- Merge a branch into `main`; delete a branch, tag, release or file; change `config/master_rendering_template.json`; change `.github/workflows/*`; reorder the Gemini model chain; add call caps or limits; change secrets or Drive folders.

## 4. The working loop
1. **Get current.** Fresh clone, `git log`, compare with HANDOVER.md, read TODO.md.
2. **Understand the ask in one pass.** If one fact is missing, ask one short question (with your recommendation). Otherwise go.
3. **Look before you change.** Read the code you will touch (MAP.md says where). For a bug: find the cause in the code and in the evidence the owner gave.
4. **Change small.** Keep the existing style. No drive-by edits.
5. **Test.** Add or update tests for what you changed. Run the commands below.
6. **Record.** `docs/VERSION_HISTORY.md` (row and record), `docs/STATUS.md` if the state changed, `claude/TODO.md` always, `claude/HANDOVER.md` when the state changed.
7. **Push once** (ACCESS_AND_PUSHING.md), **verify** in a fresh clone, **report** in a few lines: what changed, what was verified, what you need from the owner.

## 5. Test commands
```bash
pip install -r requirements.txt --break-system-packages
python -m unittest tests.test_target_player tests.test_v2_detailed_labels tests.test_v52_fixes \
    tests.test_brain_rule tests.test_v31_labelling tests.test_repair_regression tests.test_v3_rules tests.test_email_logs \
    tests.test_outro_tunnel tests.test_end_screen tests.test_deploy_workflow tests.test_watermark tests.test_fallback_chains tests.test_render_report tests.test_dissolve tests.test_random_pick tests.test_drive_name
PYTHONPATH=autonomy python tests/test_router_video.py        # 6 tests
node tests/test_gs_v2.js                                     # 16 tests (Apps Script)
node tests/test_gs_list.js                                   # 6 tests (Apps Script list_sources and sharing)
node tests/test_gs_endscreen.js                              # 4 tests (end screen listing in the Apps Script)
node tests/test_gs_watermark.js                              # 2 tests (watermark listing in the Apps Script)
python3 security/scan_secrets.py                             # must say CLEAN
python -m unittest tests.test_pipeline                       # about 2 minutes; the beat-snap test fails without librosa (known)
```
On a branch that has its own tests, run them too (for example `tests.test_v4_testing`). Gemini is always mocked in tests; nothing needs a key.

## 6. When something fails
- A tool call fails: retry once; then try the other route (ACCESS_AND_PUSHING.md); then tell the owner plainly.
- The sandbox forgot your files: clone again and re-apply; do not claim anything is saved unless it is pushed.
- A test fails that you did not touch: say so, show the name, and do not push around it.
- You are unsure about the cause: say what you saw, what you infer, and what evidence would settle it (usually the run's `pipeline-logs.zip`).

## 7. The workflow's own autonomy (so you can explain it)
On the GitHub runner, `autonomy/run_pipeline.py` runs every stage under **the Mechanic** (`autonomy/mechanic.py`): it retries, waits, repairs known problems (pip, disk, out-of-memory, windows outside a source), asks Gemini about unfamiliar errors, and mails what it did. Gemini only proposes; code (`scripts/timeline_core.py`, `plan_repair.py`, `comp_rules.py`) repairs and validates every plan against the master template. If no brain model can make a valid plan the run stops with a mail and makes no video. Suggestions after a run are mails only: nothing is applied automatically.
