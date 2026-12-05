# Person B — Test data and evaluation (`data/`, `eval/`, `results/`)

Goal: a labelled test set, an evaluation runner that produces `results/results.csv`, and every graph
for the slides. Work against the stub engine until Person A's Checkpoint 1; your code must not change
when the real engine arrives.

## Files to create

| File | Contents |
| --- | --- |
| `data/songs.csv` | the agreed song list (replace the 3 example rows) |
| `data/make_queries.py` | generates synthetic clips + appends rows to `data/queries.csv` |
| `data/add_reels.py` | registers hand-labelled real clips from `data/reels/` into `data/queries.csv` |
| `eval/__init__.py` | empty |
| `eval/run_eval.py` | runs `recognise` over queries x stages, writes `results/results.csv` |
| `eval/plots.py` | reads results.csv, writes PNGs to `results/figures/` |

## Tasks, in order

### B1. Songs (~1 h, with the whole team at the start)
- Agree 30-50 songs (Hindi + regional, ones that trend as Reels audio) plus 10 more that are
  **never** indexed (for false-positive tests; list them only in `data/holdout.csv`, same columns).
- Name audio `001.mp3`, `002.mp3`, ...; put them in the team Drive folder; fill songs.csv.

### B2. Synthetic clips — `python -m data.make_queries` (~1.5 h)
- Libraries: `common.audio` (load, excerpt, change_speed, save_wav), `pedalboard` (Reverb), numpy noise
  or ESC-50 recordings for background noise, `pydub` for MP3 64 kbps compression.
- Recipes (fixed random seed, write one row per clip with schemas.QUERIES_COLUMNS):
  - **Speed sweep:** 2 excerpts/song x speeds {0.75, 0.80, 0.85, 0.873, 0.90, 0.95, 1.00, 1.05,
    1.10, 1.133, 1.15, 1.20, 1.217, 1.25, 1.30}, 10 s, clean.
  - **Noise:** speed 1.25, SNR {20, 10, 5, 0} dB.
  - **Reverb ("slowed + reverb"):** speed 0.80, room_size {0.3, 0.6, 0.9}.
  - **Length:** speed 1.25, length {3, 5, 10} s.
  - **Holdout:** holdout songs at random speeds, song_id = -1.
- Excerpt length is measured AFTER the speed change: cut `length_s * speed` seconds, then change speed.
- Start small (5 songs) to test, then generate the full set. Expect roughly 1,500-2,000 clips.

### B3. Real clips (~1-2 h, shared with the whole team)
- 10-30 real Reels / Shorts / "slowed + reverb" uploads using indexed songs, cut to ~10 s,
  saved in `data/reels/`, plus ~10 phone-speaker re-recordings.
- `python -m data.add_reels` adds them (source = reel/phone, speed_known = 0, approximate speed).

### B4. Evaluation runner — `python -m eval.run_eval --stages 0 1 2 3` (~1.5 h)
- Load the index once; `multiprocessing.Pool` over queries; one results row per (query, stage).
- Compute `correct`, `speed_err_pct` exactly as in CONTRACT.md; record `engine = "stub" if USING_STUB`.
- **Resumable:** skip (query_id, stage) pairs already in results.csv, so the overnight run can restart.
- Options: `--limit N`, `--source synthetic|reel|phone`, `--stages`.
- Stage 1 is slow by design; run it on a subset (`--limit`) if the overnight run is short of time.

### B5. Graphs — `python -m eval.plots` (~1.5-2 h, Day 2)
Only rows with `engine == "real"`. Save PNG at 200 dpi, large fonts, one message per graph.
1. **Build-up chart:** accuracy (bars) and median query time (line) for stages 0-3. Headline slide.
2. Accuracy vs true speed, one line per stage (mark off-grid speeds 0.873, 1.133, 1.217).
3. Accuracy vs SNR, vs reverb room size, vs clip length (stage 3).
4. Speed error (%) vs true speed, stages 1 and 3.
5. Real Reels: accuracy per stage, with counts.
6. False matches on holdout clips per stage.
Also write `results/summary.md` with the key numbers for the slides.
