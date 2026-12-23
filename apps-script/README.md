# Apps Script project (Long Video Generator)

`Code.gs` is the full copy of the Google Apps Script project "Long video genarator" (the Drive helper the runner calls).
**Edit only this file.** Pushing a change to `main` runs the workflow `Deploy to Google Apps Script`
(`.github/workflows/deploy_apps_script.yml`): it tests the code, pushes it to the Apps Script project with clasp and moves the
web app deployment (same `/exec` URL, same token) to the new code. Nothing has to be pasted by hand.
`pick_deployment.py` chooses which deployment to update. Setup: `docs/SETUP_GUIDE.md`, section "Apps Script auto-deploy".
