---
name: video-render
description: How to change anything in the rendering of this repository (watermark, end screen, filters, encoding) and prove it works.
---
# Changing the render

**Where:** `scripts/render_video.py` (clips, join, music), `autonomy/watermark_overlay.py`, `autonomy/end_screen.py`,
`autonomy/render_report.py` (read-only report after the end screen). The master template is not changed unless the owner asks.

**Prove it on real footage before saying it works.** Render 5 to 10 seconds with `render_video.render_clip` and
`concat_and_mux`, open frames, compare them with what the owner showed (his CapCut screen recording is the reference for looks),
and send him the sample. Unit tests on synthetic pictures missed three faults he saw at once.

**Mistakes already made here:**
- Stream-copy joins need the same video time base (1/90000 after the renderer). Check the VIDEO stream's length and frame
  count, not the file length.
- Never convert a patch of the picture to RGB and paste it back: it shows as a box. Add only the difference.
- Green screen: take alpha from green excess, not distance to green, or soft shadows stay dark green.
- Fit positions by measurement (template match of the letter shapes on the recording), not by eye.

**Watermark placement** (`PLACE_*`): 169 px wide on 1920x1080, centred at 960,888, Overlay 70 percent, height capped at 80 px.

**Tools installed for the workflow:** FFmpeg, MediaInfo, PySceneDetect 0.6.7.1 (`requirements.txt`, no extras: it uses the
headless OpenCV). Test: `python -m unittest tests.test_watermark tests.test_end_screen tests.test_render_report`.

FFmpeg filter reference: `claude/skills/third-party/ffmpeg-video-editor/` (third party, reading only).
