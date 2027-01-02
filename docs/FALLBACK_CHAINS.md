# Fallback chains

The models each AI step tries, in order. A busy, rate-limited or missing model is skipped and the next one is asked.
Names without a prefix are Gemini (Google) models; `groq:` and `kilo:` models need the `GROQ_API_KEY` / `KILO_API_KEY` secret.

**Keep this file current:** every change to a chain is made here in the same commit. `tests/test_fallback_chains.py` fails when
this file and the code differ.

Picking a transition effect (only for `brain` places, one call a run, [EFFECTS.md](EFFECTS.md)) uses the `reason` chain.

## Planner, the brain (`MODEL_FALLBACK_CHAIN` in `scripts/script_planner.py`)

Writes the edit plan with the whole master template. Gemini only.

```
 1. gemini-4-helium
 2. gemini-4-hydrogen
 3. gemini-3.8-flash
 4. gemini-3.6-flash
 5. gemini-3.5-flash-lite
 6. gemini-3.1-flash-lite
 7. gemini-3-flash-preview
 8. gemini-2.5-pro
 9. gemini-2.5-flash
10. gemini-1.5-flash
11. gemini-1.5-pro
12. gemini-2.5-flash-lite
13. gemini-2.5-flash-preview
14. gemini-2.0-flash-lite
15. gemma-4-31b-it
16. gemma-4-26b-a4b-it
17. gemini-flash-latest
18. gemini-flash-lite-latest
```

## Identify the player (name, number, kit) (`identify` in `autonomy/gemini_router.py`)

Up to 6 calls; best eyes first.

```
 1. gemini-3.8-flash
 2. gemini-3.7-flash
 3. gemini-3.6-flash
 4. gemini-3.5-flash
 5. gemini-3-flash-preview
 6. groq:qwen/qwen3.8-27b
 7. gemini-3.5-flash-lite
 8. gemini-3.1-flash-lite
 9. kilo:particle-ai/particle-1:free
10. gemma-4-31b-it
11. gemma-4-26b-a4b-it
12. kilo:nvidia/nemotron-3.5-super-vl:free
13. gemini-flash-latest
14. gemini-flash-lite-latest
15. gemini-4-helium
16. gemini-4-hydrogen
17. gemini-2.5-flash
18. gemini-2.5-pro
19. gemini-2.5-flash-lite
```

## Shot labelling (also used by the old `MASTER_RENDER=0` path) (`vision` in `autonomy/gemini_router.py`)

About 55 calls; good models first, then big daily limits; the two brain models last so their quota stays for the planner.

```
 1. gemini-3.8-flash
 2. gemini-3.7-flash
 3. gemini-3.6-flash
 4. gemini-3-flash-preview
 5. gemini-3.5-flash
 6. gemini-3.5-flash-lite
 7. gemini-3.1-flash-lite
 8. groq:qwen/qwen3.8-27b
 9. kilo:particle-ai/particle-1:free
10. gemma-4-31b-it
11. gemma-4-26b-a4b-it
12. kilo:nvidia/nemotron-3.5-super-vl:free
13. gemini-flash-latest
14. gemini-flash-lite-latest
15. gemini-4-helium
16. gemini-4-hydrogen
17. gemini-2.5-flash
18. gemini-2.5-pro
19. gemini-2.5-flash-lite
```

## Grouping rows into moments (`json` in `autonomy/gemini_router.py`)

Text only; Groq is skipped for a source too long for 8K tokens/minute.

```
 1. gemini-3.8-flash
 2. gemini-3.7-flash
 3. groq:openai/gpt-oss-120b
 4. gemini-3.6-flash
 5. gemini-3.5-flash
 6. gemini-3-flash-preview
 7. gemini-3.5-flash-lite
 8. gemini-3.1-flash-lite
 9. groq:qwen/qwen3.8-27b
10. groq:openai/gpt-oss-20b
11. kilo:nvidia/nemotron-3.5-super-vl:free
12. kilo:upstage/solar-mini-4-5-free
13. kilo:nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free
14. gemma-4-31b-it
15. gemma-4-26b-a4b-it
16. gemini-flash-latest
17. gemini-flash-lite-latest
18. gemini-4-helium
19. gemini-4-hydrogen
20. gemini-2.5-flash
21. gemini-2.5-pro
22. gemini-2.5-flash-lite
```

## Mechanic (reads a failed stage) (`reason` in `autonomy/gemini_router.py`)

At most 3 calls; strongest reasoning first.

```
 1. gemini-4-helium
 2. gemini-4-hydrogen
 3. gemini-3.8-flash
 4. gemini-3.7-flash
 5. groq:openai/gpt-oss-120b
 6. gemini-3.6-flash
 7. kilo:particle-ai/particle-1:free
 8. gemini-3.5-flash
 9. gemini-3-flash-preview
10. groq:qwen/qwen3.8-27b
11. gemini-3.5-flash-lite
12. gemini-3.1-flash-lite
13. groq:openai/gpt-oss-20b
14. kilo:nvidia/nemotron-3.5-super-vl:free
15. kilo:nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free
16. kilo:upstage/solar-mini-4-5-free
17. gemma-4-31b-it
18. gemma-4-26b-a4b-it
19. gemini-flash-latest
20. gemini-flash-lite-latest
21. gemini-2.5-flash
22. gemini-2.5-pro
23. gemini-2.5-flash-lite
```

## Watching the reference video (style) (`video` in `autonomy/gemini_router.py`)

Gemini only: Groq and Kilo cannot take a whole video here.

```
 1. gemini-3.8-flash
 2. gemini-3.7-flash
 3. gemini-3.6-flash
 4. gemini-3.5-flash
 5. gemini-3-flash-preview
 6. gemini-3.5-flash-lite
 7. gemini-3.1-flash-lite
 8. gemini-flash-latest
 9. gemini-flash-lite-latest
10. gemini-4-helium
11. gemini-4-hydrogen
12. gemini-2.5-flash
13. gemini-2.5-pro
14. gemini-2.5-flash-lite
```

A Gemini model that Google lists and no chain names is tried after the chain; paid-only Gemini models come last.

## Why these models (checked 26 Dec 2026)

Tested with the repository's own keys (workflow `model-check`): a contact sheet of 8 rows with small shirt names and numbers
(score out of 16) and a small moment-grouping task. It is a basic test, not a full benchmark.

| Model | Sheet test | Text test | Note |
|---|---|---|---|
| `groq:qwen/qwen3.8-27b` | 16/16 twice, about 1 s | pass | free plan 10 requests/min, 100/day, 8K tokens/min |
| `groq:openai/gpt-oss-120b`, `gpt-oss-20b` | no images | pass | same free limits |
| `kilo:particle-ai/particle-1:free` | 16/16 twice, about 4 s | rate-limited (429) | coding model |
| `kilo:nvidia/nemotron-3.5-super-vl:free` | busy (503) twice | pass | |
| `kilo:nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | timed out twice | pass once, busy once | text steps only |
| `kilo:upstage/solar-mini-4-5-free` | no images | pass | |

Left out: Groq `allam-2-7b` (failed), Kilo `lfm-3-1.7b` (failed), `intellect-4` (empty answer), `nemotron-3.5-lightning`
(invalid answer), `nemotron-3-ultra` (404), `flint` (timed out / paid), `beam-contributor` (the name suggests prompts are
kept for training; not verified), routers (`kilo-auto`, `openrouter/free`), `stealth/*`, music and safety models.

Gemini Helium has two ids on this key. `gemini-4-helium` answered in 4 to 15 s; `gemini-helium` took 47 to 82 s and timed out
once, so the chains name `gemini-4-helium`.

Free lists and limits change often. To check again: GitHub, Actions, `model-check`, "Run workflow"; the results are the run's
annotations. Sources: [Groq rate limits](https://console.groq.com/docs/rate-limits),
[Kilo Gateway models](https://kilo.ai/docs/gateway/models-and-providers),
[Gemini Helium announcement](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/).
Free models can keep what they are sent (here: footage sheets and player names).

## At a glance

Short form of the lists above (26 Dec 2026). Numbers are Gemini Flash versions. Qwen, 120B and 20B are Groq; Particle,
Nemotron, Omni and Solar are Kilo. "End" = Flash-latest, Flash-Lite-latest, Helium, Hydrogen, 2.5 Flash, 2.5 Pro, 2.5 Lite.

- **Identify:** 3.8 › 3.7 › 3.6 › 3.5 › 3-preview › Qwen › 3.5 Lite › 3.1 Lite › Particle › Gemma 31B › Gemma 26B › Nemotron VL › End
- **Labelling:** 3.8 › 3.7 › 3.6 › 3-preview › 3.5 › 3.5 Lite › 3.1 Lite › Qwen › Particle › Gemma 31B › Gemma 26B › Nemotron VL › End
- **Grouping:** 3.8 › 3.7 › 120B › 3.6 › 3.5 › 3-preview › 3.5 Lite › 3.1 Lite › Qwen › 20B › Nemotron VL › Solar › Omni › Gemma 31B › Gemma 26B › End
- **Mechanic (error fixer):** Helium › Hydrogen › 3.8 › 3.7 › 120B › 3.6 › Particle › 3.5 › 3-preview › Qwen › 3.5 Lite › 3.1 Lite › 20B › Nemotron VL › Omni › Solar › Gemma 31B › Gemma 26B › Flash-latest › Flash-Lite-latest › 2.5 models
- **Reference video:** 3.8 › 3.7 › 3.6 › 3.5 › 3-preview › 3.5 Lite › 3.1 Lite › End

**Planner:** only Helium was added, as primary, since it beats Hydrogen on Google's own tests (`gemini-4-helium`; it was
usually faster than `gemini-helium`, though busy once).

**Suggested planner order, NOT applied** (change only if the owner asks): Helium › Hydrogen › 3.8 › 3.7 › 3.6 › 3.5 ›
3-preview › 3.5 Lite › 3.1 Lite › Gemma 31B › Gemma 26B › the two latest aliases. Drop the 1.5 and 2.x entries; skip Groq
(the planner's prompt is too big for its free limit).
