# The master rendering template (what the brain and the renderer follow)

> Readable copy of `config/master_rendering_template.json`, written 18 Dec 2026. **The JSON file is the source of truth; if this page and the file ever differ, the file wins.** Nothing in the file is changed unless the owner says so.

## Where it is and who uses it

| Part of the workflow | File | How it uses the template |
|---|---|---|
| The file itself | `config/master_rendering_template.json` | the owner's rulebook, limits, schema and pacing, in one JSON file |
| The brain (planning and scripting) | `scripts/script_planner.py` | puts the **whole** JSON into the Gemini prompt (`MASTER_TEMPLATE`), plus the rulebook, limits, pacing and schema lines; Gemini fills the timeline |
| The checker and repairer | `scripts/timeline_core.py`, `scripts/comp_rules.py`, `scripts/plan_repair.py` | read the limits and rules and validate every plan; a plan that breaks a rule is repaired or rejected |
| The renderer | `scripts/render_video.py` | reads `render_spec` (size, frame rate, codec, audio, letterbox) and draws exactly the timeline |
| The offline fallback planner | `scripts/offline_planner.py` | samples clip lengths from the pacing numbers (used only when the brain is switched off) |

The workflow reads the file from the repository on every run, so a change to the file changes the next video.

## Output (`render_spec`)

| Setting | Value |
|---|---|
| Canvas | 1920x1080, 60 fps, container mp4 (+faststart) |
| Video | libx264, CRF 18, preset slow, yuv420p, profile high, scaler lanczos |
| Audio | aac 192k, 44100 Hz, 2 channels, fade out 0.5 s, limiter 0.89 (about -1 dB) |
| Letterbox | on: picture 1920x960, black bars of 60 px top and bottom; Scale-to-cover then centre-crop: no stretching, no squashing. Costs the top and bottom 11% of a 16:9 frame. |
| Text on the video | never: no text overlays, no title cards, no end cards, no watermarks |

## Structure and limits

Length of the video = the audible part of the music, rounded down to half a second (floor(audible_end_of_music x 2) / 2 seconds). The order is always intro, main, outro.

| Section | Share of video | Length | Clip length | Allowed clip types |
|---|---|---|---|---|
| intro | 10.8% | 15-20 s (videos over 120 s) | 1.1-4 s | bus_arrival, player_exit_bus_or_tunnel, dressing_room, fans_crowd, player_portrait, stylized_atmosphere, trophy_ceremony, celebration, training, unclassified |
| main | 80.5% | the rest | 1.2-9 s | wide, close_skill, semi_close, duel_1v1, run_making, ball_receive_pass, good_pass_chance, goal, penalty_goal, near_miss_shot, face, celebration, unclassified |
| outro | 8.6% | 10-18 s | 1.5-5 s | after_match, celebration, tunnel_entry, player_portrait, unclassified |

Main part opener: a wide first clip of 0.6-1.2 s is allowed (rule T3).

| Limit | Value |
|---|---|
| Speed | default 1.0, normal range 0.8-1.0 (schema range 0.5-1.5) |
| Transitions | `hard_cut` everywhere; one `zoom_punch_cut` at most, only on the first main shot |
| Wide clips | at most 25% of main (target about 20%) |
| Skill clips | at least 50% of main: close_skill, semi_close, duel_1v1, run_making, ball_receive_pass, good_pass_chance |
| Goals | at most 3 goal clips and 1 penalty goal; first goal between 30 s and 90 s |
| Faces | at most 2 face clips |
| Celebration in main | only directly after a goal or penalty goal, 1.2-3 s, same source within 25 s, 1 per goal |
| Intro scenes | bus_arrival, player_exit_bus_or_tunnel, dressing_room are used first, and the intro opens with bus footage when it exists |
| Footage | no overlapping windows of the same source; prefer a different source than the previous clip; each source at least 4 s; at least 85% of the music length must be usable footage, otherwise the run stops |
| Total length | all clips together equal the target length within 0.05 s |
| Beat sync | not required (default off, snap tolerance 0.12 s) |
| Repeated footage | Same footage found in two places (two files, or twice in one file) is used once. The later copy is excluded from planning. |

## The rulebook (sent to the brain word for word)

### Global rules

- G1 The video is intro, then main, then outro. Nothing else. The video ends with the outro.
- G2 Video length equals the music. Section sizes scale by share, with the intro held to 15-20 s on normal-length videos.
- G3 Use only file names from the provided list and only windows that exist inside those files.
- G4 Never reuse overlapping footage.
- G5 No text, titles, labels or end cards on the video.
- G6 When footage runs short, drop optional clip types first (goal, face, pass) and say so. Never invent footage.
- G7 Never show the same footage twice, not even when it appears in two source files or as a repeat inside one file (the pipeline lists those repeats as excluded ranges).
- G8 Report shortages: if a wanted clip type is missing or too short, say so in the run report (what was wanted, what was found, what was used instead).

### Intro (target 15-20 s)

Order of preference: bus_arrival, player_exit_bus_or_tunnel, dressing_room, fans_crowd, celebration, stylized_atmosphere, trophy_ceremony, training.

- I1 Start with a bus-arrival scene. If none exists, start with the target player coming out of the bus or tunnel.
- I2 Then dressing-room clips (the player's jersey or his moment in the dressing room) and a little fan footage if any.
- I3 Use at most one celebration clip, and only to fill time.
- I4 Training clips are the last resort when intro footage is short.
- I5 Stylised atmosphere clips (fireworks, fans with flags, stadium, trophy ceremony) are allowed to fill the intro.
- I6 Pace: about 8 clips of 1.1-4.0 s (median 2.6 s) for a 20 s intro.
- I7 Use every kind of intro scene that exists (bus, player out of bus or tunnel, dressing room) before fans, celebration or training. The intro opens with bus footage if any exists.
- I8 Phone-quality or shaky bus / tunnel / dressing-room clips are still better for the intro than none: accept quality 2 there.

### Intro to main

- T1 End the intro on a close-up of the player.
- T2 Switch with a quick push-in with blur on the last 0.15 s, then a hard cut (transition=zoom_punch_cut on the first main shot).
- T3 The first main shot is a wide clip of 0.6-1.2 s, immediately followed by the close-up part of the same action.

### Main part

- M1 Cut mostly on hard cuts. Median clip 3.5 s, 10th to 90th percentile 1.6-6.7 s, longest 9 s.
- M2 Rhythm: 2-4 close or semi-close skill clips, then 1-3 wide clips, then repeat.
- M3 Skill clips are dribbling, ball receiving, passing, run-making and 1v1 duels. Run-making counts as a skill clip.
- M4 Wide clips of the player must be chosen so the cut looks like a match cut (similar position, direction and action as the clip before or after).
- M5 Look for match-up cuts between clips and place those clips together.
- M6 Goals: 1-3 goal clips spread through the main part. If the sources have none, use none. Show the first goal (or a worthwhile near miss) between 0:30 and 1:30 of the video.
- M7 Cut a long goal clip into short parts and arrange the parts (build-up, shot, finish) instead of playing it whole.
- M8 If a penalty goal exists, use one in the main part.
- M9 Show 1-2 face clips of the player, only if needed.
- M10 Sometimes include a good pass or a chance the player created.
- M11 Wide clips stay at or below 25% of main (target about 20%).
- M12 Speed is 1.0 unless a clip would otherwise be too short.
- M13 Skills lead the main part: close, semi-close, dribbling, run-making, receiving, passing and 1v1 clips make at least half of the main time (target about 65%). Goals never fill the main part.
- M14 Celebration: a celebration clip (1.2-3.0 s, same source as the goal, shortly after it) may appear in the main part ONLY directly after that goal or penalty goal, at most one per goal.
- M15 Build a goal as 2-3 short parts (build-up, shot, finish) taken in order from one goal segment, then the optional celebration.

### Outro (target 10-18, about 8.6% of the video)

- O1 Use after-match or celebration clips.
- O2 If a clip of the player going into the tunnel exists, end the video on it.
- O3 Pace: about 5 clips of 1.5-5.0 s (median 3.3 s).

### Never

- Do not output any key other than the schema keys.
- Do not invent files, shot types or timestamps.
- Do not exceed the source length.
- Do not add title text, captions or end cards.

## Pacing (measured from the reference edit)

Measured clip lengths in seconds from the reference edit, in playback order. The offline fallback planner samples from these.

| Section | Clips | Mean | Median | Shortest | Longest |
|---|---|---|---|---|---|
| intro | 8 | 2.53 s | 2.61 s | 1.13 s | 3.7 s |
| main | 40 | 3.78 s | 3.55 s | 0.73 s | 8.6 s |
| outro | 5 | 3.24 s | 3.33 s | 1.93 s | 4.37 s |

Transitions in the reference: All 52 boundaries are hard cuts: no flashes, fades or dissolves found. One possible fast push-in with blur on the last ~4 frames before the intro-to-main cut (moderate confidence).

## What one shot looks like (`timeline_schema`)

The brain answers with one JSON object `{"timeline": [ ... ]}`. Every shot has exactly these keys and no others:

| Key | Meaning |
|---|---|
| `shot_id` | S001, S002 ... in playback order, no gaps. |
| `section` |  One of: intro, main, outro. |
| `shot_type` |  One of: after_match, ball_receive_pass, bus_arrival, celebration, close_skill, dressing_room, duel_1v1, face, fans_crowd, goal, good_pass_chance, near_miss_shot, penalty_goal, player_exit_bus_or_tunnel, player_portrait, run_making, semi_close, stylized_atmosphere, training, trophy_ceremony, tunnel_entry, unclassified, wide. |
| `source_video_file` | Exact file name from the provided list. Never invent one. |
| `trim_start` | Seconds into the source where the clip starts. Range 0. |
| `duration` | Seconds this clip occupies on the output timeline. Range 0.6-9.0. |
| `transition` | How the cut INTO this shot looks. zoom_punch_cut = quick push-in with blur on the last 0.15 s of the previous clip, then a hard cut. One of: hard_cut, zoom_punch_cut. |
| `speed_multiplier` | 1.0 = real time. Source seconds used = duration x speed_multiplier. Range 0.5-1.5. |

Example shot:

```json
{
  "shot_id": "S009",
  "section": "main",
  "shot_type": "wide",
  "source_video_file": "s02.mp4",
  "trim_start": 312.4,
  "duration": 0.73,
  "transition": "zoom_punch_cut",
  "speed_multiplier": 1.0
}
```

## Where the numbers come from

The numbers were measured on the owner's reference edit (1920x1080, 30 fps, 187.5 s of edit). Everything after 187.5 s is a set of example clips for the owner's notes (letterboxed, other creators). They are excluded from every statistic below. Methods: ffprobe; frame-level cut detection (colour histogram + tiny-gray diff, cross-checked by a second detector); OCR of the owner's on-screen notes; librosa beat tracking; duplicate-frame and flash scan.
