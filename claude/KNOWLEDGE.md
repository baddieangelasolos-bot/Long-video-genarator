# Knowledge: lessons learned and facts to rely on

## 1. The owner's real Gemini limits (AI Studio rate-limit page, Free tier, project of the owner, read from a screen recording on 15 Dec 2026)
Per Google project; the daily limit resets at midnight Pacific time (14:00 Dhaka in winter, 13:00 in summer). Google does not publish these numbers per model, so never guess others.

| Model | Requests/min | Tokens/min | Requests/day | 28-day peak seen |
|---|---|---|---|---|
| gemini-4-hydrogen | 5 | 250K | **20** | 4 RPM, 57K TPM, **26 per day (over the limit)** |
| gemini-3.8-flash | 5 | 250K | 20 | 2 RPM, 25K TPM, 10 RPD |
| gemini-3.6-flash | 5 | 250K | 20 | 3 RPM, 1.4K TPM, 8 RPD |
| gemini-3-flash-preview ("Gemini 3 Flash") | 5 | 250K | 20 | - |
| gemini-3.5-flash-lite | 15 | 250K | 500 | 11 RPM, 127K TPM, 92 RPD |
| gemini-3.1-flash-lite | 15 | 250K | 500 | 5 RPM, 30K TPM, 35 RPD |
| gemini-2.5-flash-lite | 10 | 250K | 20 | - |
| gemma-4-31b-it / gemma-4-26b-a4b-it | 30 (26B not fully visible) | 16K | 14,400 | - |
| Gemini 2 Flash, 2 Flash Lite, 3.1 Pro | 0 | 0 | 0 | not in the free tier |
Gemini 2.5 Pro / 2.5 Flash / 1.5 models answer 404 ("no longer available") on this key.

## 2. What went wrong before, and why (so you do not rediscover it)
- **Plans written by the weakest model.** `main` uses Hydrogen as tier 1 for labelling as well, so its 20 requests a day are gone before the brain asks; the brain then falls down the chain (run #58 and the 14 Dec run were planned by `gemini-flash-lite-latest`, slot 17 of 17; in the 14 Dec run that meant 110 shots, 9 repairs and 55 warnings, against 48 shots and no repairs when Hydrogen planned an earlier run). Not fixed on `main`.
- **Bus and tunnel clips missing in one video and present in the next.** Labelling is not deterministic: the same clip is `bus_arrival` in one run, `player_exit_bus_or_tunnel`, `after_match` or `celebration` in another. The target-player filter removes "unsure" player-exit and tunnel clips but keeps "unsure" bus-arrival clips. Fixed on `main` on 22 Dec 2026 for player-exit and tunnel clips (only "no" removes them); a clip typed `celebration` or `after_match` can still be dropped.
- **Ghost frames.** The cut detector sees hard cuts only (`pipeline/cutq.py`: a frame step above max(14, 3 x local median + 6)). A cross-dissolve changes the picture slowly and is invisible to it. The template says the reference edit has only hard cuts. Fixed on `main` (29 Dec 2026).
- **Stutter.** Nothing stopped two neighbouring windows of one camera shot with a small skip in between (`E-OVERLAP` only rejects overlaps; the "same view twice" rule is a prompt line and a warning). Not fixed on `main`.
- **The renderer is frame-exact.** It uses `-ss` before `-i` with re-encoding, so timing faults come from planning or cut detection, not from FFmpeg.
- **Bus footage in the middle of a video** can happen when the labeller calls it `celebration`; a celebration in main is allowed only right after a goal.

- **End screen showed no picture** (24 and 25 Dec 2026): the renderer's MP4 has a 1/90000 video time base (from its MPEG-TS segments), the converted end screen had 1/15360, and a `-c copy` concat does not convert it. The file length looked right because the audio was fine. Any stream-copy join must match the time base and check the VIDEO stream's length and frame count.
- **Free providers (26 Dec 2026):** Groq free plan for `gpt-oss-120b`, `gpt-oss-20b`, `qwen3.8-27b` is 10 requests/min, 100/day, 8K tokens/min, 200K/day (only Qwen takes images). Kilo's free list changes often and its free vision models were often busy. Gemini lists both `gemini-helium` (slow on this key, 47 to 120 s) and `gemini-4-helium` (4 to 15 s).
- **Reading a GitHub run from a Claude sandbox:** job logs redirect to a blocked host; print `::notice::` lines in the workflow and read them at `GET /repos/{repo}/check-runs/{job_id}/annotations` with the token.

- **Glitch = a source's own transition inside a clip window.** A quick dissolve in the source is not a hard cut, so `main`'s detector keeps both scenes in one "shot" and a clip can run a few tenths into the next scene (27 Dec run, `s01` about 8.0 s). The dissolve detector on `main` finds it.
- **Working on the real footage** (no Drive access from the sandbox for large files): push a temporary branch whose workflow (owner-only, push trigger) runs `autonomy/fetch_drive.py` with the Apps Script secrets (sources become `s01.mp4`... as in a run), analyses them, and commits the results ENCRYPTED with a throwaway public key (`.gitignore` drops `*.pem`: name it `.txt`). Read numbers from `::notice::` annotations; delete the branch afterwards. Seeking many frames in the 4K sources takes 20 minutes or more; poll in steps under 300 s.
- **Better way to get real footage out (29 Dec 2026):** the temporary workflow uploads proxies (640x360) and the `full_*.npy` / `gradual_*.npz` files to a DRAFT release (private; nothing goes into git); download the asset with the token, then delete the release and the branch. About 40 minutes for 6.9 GB of sources.
- **Do not require several candidate frames for a dissolve zone:** the glitch zone itself has only one. Two `s06` zones (35.8, 41.2 s) are hard cuts with one mixed frame; they cost about 1 s and are harmless.

## 3. How to read a run (the owner sends `pipeline-logs.zip`, or screenshots of the run summary)
Unzip. Files: `build.log`, `alerts.log`, `analysis/*.json`, `build/timeline.json`, `shots/*_rows.json`. Useful searches in `build.log`:
`CATALOG {` (labelling result, router events), `TARGET PLAYER ONLY` (what the filter removed), `Brain models`, `produced a valid plan`, `answer rejected`, `-> quota`, `[router]` and `FALLBACK` (model failovers), `dissolve zone`, `export preflight`, `PICK` (random draw). `build/timeline.json` > `_planner` tells which model planned (`model_used`, `slot`, every attempt with its HTTP code), `_report` is the footage and plan report. Compare catalogs between two runs with a small Python script (same source files give different labels).
The footage is identical between runs when the sources' fingerprints in `analysis/src_info.json` match.

## 4. How to read a screen recording or screenshot
`ffprobe`, then extract frames with `ffmpeg` (`fps=1/3` for an overview; every frame for cuts); view contact sheets; find cuts and glitches with frame differences in Python (a cross-dissolve shows as a few frames of ghosting). `tesseract-ocr` (apt) reads on-screen tables. A phone video player shows the video position (`2:16 / 3:17`): map recording time to video time with it. Controls overlays and pauses in the recording are not video faults (check for frozen frames and overlay icons before blaming the video). Hedge when the recording does not prove the claim.

## 5. Facts that save time
- A run takes about 45 to 75 minutes (27 Nov: 47.7 min; run #58: 62 min). Labelling about 15 min, brain 1 to 5 min, render about 10 min.
- A free Gemini quota day ends at midnight Pacific time; labelling, identify and the brain share one project quota.
- The brain's answers must pass the template rules; only then is a video made. No valid plan = a `HALTED` mail, no video.
- `master template` numbers worth remembering: main part clips 1.2 to 9 s, intro 1.1 to 4 s, outro 1.5 to 5 s (exact values: `docs/RENDERING_TEMPLATE.md`).
- The Make bridge and the GitHub token cannot edit workflow files without the right scope; the owner edits them in the browser.
- **Watermark (corrected 27 Dec 2026).** The image in Drive is ONLY white lettering with a soft black shadow on green (1220x676). CapCut recipe: chroma key, Overlay 70 percent, SMALL at the bottom centre (lettering 169 px wide on 1920x1080, centred 960, 888; fitted to his recording with a glyph template match, score 0.83). The white mark at the TOP RIGHT of his recording is a CapCut text layer: he wants only the centre one. Over grass the Overlay blend makes it yellow-green, over dark shirts dark blue: that is the blend, as in his preview. 26 Dec errors: image stretched to the whole frame; a distance-to-green key kept the shadow as solid dark green (use green excess for alpha). Before calling a look "done", render a sample from real footage and compare it with the owner's recording.
- **Pale box around the watermark (27 Dec 2026):** converting the watermark patch to RGB and back changed its brightness by up to 7 levels. The filter now adds only (marked - converted-unmarked) to the untouched video; test `test_no_box_where_there_is_no_lettering`.
- Tool limits seen on 23-26 Dec 2026: the owner's token only reaches the Long-video-genarator repo (the private youtube-shorts repo answers 404; he sends it as a zip instead). The Drive connector cannot be used to look at a large image (it returns base64 in the chat), so a file in Drive is judged from the owner's screenshots or from the run log. The Apps Script is deployed by the workflow `Deploy to Google Apps Script` (secrets already set by the owner on 23 Dec); `shareResourceFolders` cannot be run by Claude (only in the Apps Script editor).

## Clip variety (30 Dec 2026)
- Why runs repeated clips: no memory between runs; the brain sees at most 360 catalog lines and drops the same lower-rated, short ones; tiny intro and outro pools (trophy 1 clip); `unsure` clips unused. The random draw in code fixes only the equal-choice part.
