# v3 (testing) - branch `v3-testing`

`main` is workflow v2, the permanent version. This branch is v2 plus the three changes below, for 1 or 2 test runs
(Actions > ingest-drive > Run workflow > "Use workflow from: v3-testing"). If the owner approves, v3 is merged into `main`.

1. **Bus and tunnel clips stay** (`scripts/shot_events.py`, `CONFIRM_TYPES`): `player_exit_bus_or_tunnel` and `tunnel_entry`
   are no longer removed when Gemini answers "unsure" for the target player (only "no" removes them), the same as `bus_arrival`
   and `dressing_room`. Goals, celebrations, faces and portraits still need a confirmation.
   Why: in the 14 Dec run 52 s of bus and tunnel footage was dropped because the same clip was labelled `player_exit` (dropped)
   in one run and `bus_arrival` (kept) in another.
2. **Hydrogen only for the brain** (`autonomy/gemini_router.py`, `PRIMARY_ROLES = {"reason"}`): `gemini-4-hydrogen` is used by the
   planner (`script_planner.py`, slot 1, unchanged) and by the Mechanic's consult. Identify, style, labelling and moment grouping
   no longer use it, so its free daily quota stays for the plan. Every other model keeps its order.
3. **Rate limiter for the brain** (`scripts/rate_limiter.py`, `config/gemini_limits.json`): before each brain call the limiter waits
   until the call fits the model's requests per minute and input tokens per minute (80 percent of the limit is used), and stops
   asking a model after `run_max` calls in one run so one run cannot spend a model's daily quota. A model it skips is recorded as
   `limited` in the attempts and the next model takes over. Limits are per Google project and Google does not publish per-model
   free-tier numbers any more: the file holds the best figures found (source per model); read the real ones at
   https://aistudio.google.com/rate-limit and edit the file. The daily count of other runs cannot be seen from inside a run;
   Google's own 429 answer still ends a model for the day.

Tests: `python -m unittest tests.test_v3_testing`. The workflow file is unchanged.
