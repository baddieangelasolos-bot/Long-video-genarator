# Transition effects (branch `v7-effects-testing`, 2 Jan 2027, being tested by the owner)

## What you edit
[`config/effects.txt`](../config/effects.txt): for every place, who picks (`fixed`, `random`, `brain`, `off`) and from which effects,
plus `max_per_video` and `min_gap_seconds`. A typo makes that place a plain cut and the run mail says which line.

| Place | The cut | Default |
|---|---|---|
| `intro_to_main` | last intro clip into the first main clip (the push-in stays) | fixed: scorched |
| `after_first_goal` | after the first goal shown, its replays and celebration | fixed: glowburst_2 |
| `after_other_goals` | after every later goal | random: neon_burn, laser_spasm, pastel_motion |
| `before_close_up` | from action into a close-up | brain: glare_3, glare_2, cyber_flare, neon_leak, light_fragments |
| `inside_intro` | between intro clips | random: film_erase, light_fragments, cyber_flare |
| `main_to_outro` | into the outro | fixed: sunset_flash |
| `other_cuts` | every other cut | off |

Order when the limit is reached: intro to main, into outro, first goal, then in turn later goals, close-ups, intro, other.

## The effects
The owner's list from his CapCut screen recording, without Abandoned TV, Glass-cutting and Vertical Flash. They are our own code
(`scripts/transitions.py`), matched by eye to the recording; they are not CapCut's files and will not be identical. CapCut's
materials licence does not allow taking its materials out of the app, so nothing is extracted from it.

## How it works
- `scripts/effects_plan.py` (stage `effects`, after the plan) finds the places from the timeline and shot labels and writes
  `build/effects.json` (in the log zip). `brain` places cost one Gemini call a run (chain `reason`); if it fails, random.
- `scripts/render_video.py --effects` draws them on the last frames of one clip and the first frames of the next. An effect takes
  at most 45 % of a clip. Clip lengths, cut points, music timing and the black bars do not change; the watermark stays on top.
  If drawing fails, that clip is rendered without the effect.
- The timeline and the master template are unchanged. QA and the render report ignore the effects' own flashes.
