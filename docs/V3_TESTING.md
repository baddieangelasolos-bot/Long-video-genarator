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
   until the call fits the model's requests per minute and input tokens per minute (80 percent of the limit is used). There is
   **no cap on calls per run**: the brain may use Hydrogen and every other model as often as it needs while Google serves them.
   A model whose limit is 0 (not in the free tier) is skipped without a call and without a waiting pass; a wait longer than the
   time left skips the model for now and a later pass asks again. The numbers are the owner's real AI Studio limits (Free tier,
   read from the screen recording of 15 Dec 2026): Hydrogen 5 RPM / 250K TPM / 20 per day; 3.8 Flash and 3.6 Flash and 3 Flash
   5 / 250K / 20; 3.5 and 3.1 Flash Lite 15 / 250K / 500; 2.5 Flash Lite 10 / 250K / 20; Gemma 4 30 / 16K / 14,400; Gemini 2 Flash
   Lite 0. Models not in that list get a cautious 3 RPM and no cap. The daily count of other runs cannot be seen from inside a
   run; Google's own 429 answer still ends a model for the day. In the recording Hydrogen's 28-day peak was 26 requests in one
   day against a limit of 20: reserving it for the brain (change 2) is what keeps its 20 requests for the plan.

Tests: `python -m unittest tests.test_v3_testing`. The workflow file is unchanged.
