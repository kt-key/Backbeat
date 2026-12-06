# Person B — Test data and evaluation (`data/`, `eval/`, `results/`)

Goal: a labelled test set, an evaluation runner that produces `results/results.csv`, and every graph
for the slides. Work against the stub engine until Person A's Checkpoint 1; your code must not change
when the real engine arrives.

## Status

| Task | Code | Still to do |
| --- | --- | --- |
| B1 Songs | local testing set: 100 songs in `data/songs.csv` (69 Hindi, 15 Punjabi, 6 Tamil, 6 Telugu, 2 Urdu, 1 Gujarati, 1 Kannada; 1964-2024), 30 in `data/holdout.csv`; 70 + 20 of them fetched with `data/fetch_dataset.py` (3 wrong picks replaced by hand, see `data/fetch_log.csv`) | final song list; commit the CSVs only then |
| B2 Synthetic clips | 5,100 clips for 100 + 30 songs (4,800 indexed, 300 holdout); holdout speeds no longer repeat within an excerpt (a repeat gave two identical clips with one query_id) | - |
| B3 Real clips | 103 clips labelled and registered: 18 by hand + 85 by `data/fetch_dataset.py` (holdout songs first, `--reel-lists holdout index`; stopped by hand at search 54 of 190); 61 of indexed songs, 42 of holdout songs; `srivalli_sped_up` dropped (audio in `data/reels_dropped/`); `measure_speed --validate 50`: median error 0.13%, max 0.48%, 50/50 within 1% | optional: finish the fetch (rerun the same command; it skips what was tried), then `add_reels`, `run_eval`, `plots`; phone re-recordings (skipped for now) |
| B4 Evaluation runner | done; real run on the 100-song index: all 5,203 clips x stages 0-3 (stage 1 too: 7 min on 12 workers, no `--limit` needed) | commit `results/` with the final dataset |
| B5 Graphs | done and run on the real results; titles checked against the numbers (graph 1 no longer claims every stage adds accuracy: stage 1 beats 2 and 3 in heavy noise / 3 s clips); holdout Reels now count as holdout, not as Reels | commit figures + `results/summary.md` with the final dataset |

Two real clips (`satranga_slowed_reverb`, `tujhe_kitna_chahne_lage_slowed_reverb`) are time-stretched
(tempo changed, pitch kept), which is outside the contract's speed model; expect the engine to miss them and
report them separately on the slides.

The data CSVs and `results/` currently hold a **local testing dataset**: do not commit them until the
final dataset is ready.

Order once the real engine and songs exist (all from the repo root):

```bash
python -m data.make_queries --songs 5        # quick check: listen to a few clips in data/queries/
python -m data.make_queries                  # full set
python -m data.measure_speed --write         # measure approx_speed of the real clips
python -m data.add_reels                     # after filling data/reels.csv
python -m eval.run_eval --stages 0 2 3       # everything
python -m eval.run_eval --stages 1 --limit 300   # stage 1 is slow: fixed subset
python -m eval.plots                         # figures + summary.md
```

Never commit `results.csv` / figures made by the stub, or anything in `results/stub_preview/`.

## Files to create

| File | Contents |
| --- | --- |
| `data/songs.csv` | the agreed song list (replace the 3 example rows) |
| `data/make_queries.py` | generates synthetic clips + appends rows to `data/queries.csv` |
| `data/holdout.csv` | the 10 never-indexed songs, same columns as songs.csv (audio in `data/songs/`, e.g. `h01.mp3`) |
| `data/add_reels.py` | registers hand-labelled real clips from `data/reels/indexed/` (songs in the index) and `data/reels/holdout/` (song_id -1, should give "No match") into `data/queries.csv` |
| `data/reels.csv` | labels for the real clips: `filename, song_id, approx_speed, source, notes` (committed; audio is not) |
| `data/fetch_dataset.py` | grows the local dataset from YouTube: songs and holdout songs from a local wishlist `data/fetch_list.csv` (columns `list,title,film,language,year,artist`), then real slowed / sped-up clips, each kept only if `measure_speed`'s check confirms song and speed; every pick logged with its URL in `data/fetch_log.csv` (both CSVs local, not committed) |
| `data/measure_speed.py` | measures each real clip's speed against its original song by chroma matching (engine-independent), `--write` stores it in `data/reels.csv`, `--validate N` checks the method on synthetic clips |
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
- **As built:** `--songs N` limits to the first N indexed and holdout songs. 2 excerpts per song (one per
  half), reused by every recipe; 48 clips per indexed song, 10 per holdout song (2 excerpts x 5 random
  speeds). One random generator per song, so `--songs 5` gives the same clips as the full run.
  The 10 s length point is not generated twice: it is the clean 1.25x clip of the speed sweep.
  Noise is white Gaussian noise; no MP3 compression is applied yet (both open decisions).
  `query_id` is readable and stable, e.g. `s003-noise-e1-snr10`, `h002-holdout-e2-x1.168`.
  Re-running replaces synthetic rows and keeps reel/phone rows.

### B3. Real clips (~1-2 h, shared with the whole team)
- 10-30 real Reels / Shorts / "slowed + reverb" uploads using indexed songs, cut to ~10 s,
  saved in `data/reels/indexed/` (or `data/reels/holdout/` for never-indexed songs), plus ~10 phone-speaker re-recordings.
- `python -m data.add_reels` adds them (source = reel/phone, speed_known = 0, approximate speed).
- **As built:** labels go in `data/reels.csv` (instructions at the top of `data/add_reels.py`). All labels
  are checked before anything is written; `query_id` = `<source>-<file name>`, so ids stay stable.
  Re-running replaces reel/phone rows and keeps synthetic rows.
  Speeds labelled "by ear" were replaced by `data/measure_speed.py`: chroma (12 note strengths per frame)
  of the clip, un-sped at each candidate speed, slid along the original's chroma; best mean cosine similarity
  wins (0.01 grid, then 0.002). Scores below 0.85 are flagged for a listen. It also tries a tempo-only undo
  and flags time-stretched uploads. Holdout clips (song_id -1) are compared with every holdout song.

### B4. Evaluation runner — `python -m eval.run_eval --stages 0 1 2 3` (~1.5 h)
- Load the index once; `multiprocessing.Pool` over queries; one results row per (query, stage).
- Compute `correct`, `speed_err_pct` exactly as in CONTRACT.md; record `engine = "stub" if USING_STUB`.
- **Resumable:** skip (query_id, stage) pairs already in results.csv, so the overnight run can restart.
- Options: `--limit N`, `--source synthetic|reel|phone`, `--stages`.
- Stage 1 is slow by design; run it on a subset (`--limit`) if the overnight run is short of time.
- **As built:** "done" means a row from the SAME engine, so the first real run redoes all stub rows.
  `--limit` takes a fixed shuffled subset (a larger limit contains a smaller one). Extra options:
  `--workers N` (1 = no pool, for debugging; each worker loads the index once), `--fresh` (delete
  results.csv first; use after every engine change). A clip that fails is reported and retried next run.

### B5. Graphs — `python -m eval.plots` (~1.5-2 h, Day 2)
Only rows with `engine == "real"`. Save PNG at 200 dpi, large fonts, one message per graph.
1. **Build-up chart:** accuracy (bars) and median query time (line) for stages 0-3. Headline slide.
2. Accuracy vs true speed, one line per stage (mark off-grid speeds 0.873, 1.133, 1.217).
3. Accuracy vs SNR, vs reverb room size, vs clip length (stage 3).
4. Speed error (%) vs true speed, stages 1 and 3.
5. Real Reels: accuracy per stage, with counts.
6. False matches on holdout clips per stage.
Also write `results/summary.md` with the key numbers for the slides.
- **As built:** graph 1 is two panels (accuracy | median time, log scale) instead of bars + line on one
  plot, because a second y-axis is easy to misread; it compares the same clips for every stage.
  Graph 3 starts each panel with its clean reference bar. One fixed colour per stage in every graph
  (colour-blind checked), every bar/line labelled. `--stub-preview` draws from the FAKE stub rows into
  `results/stub_preview/`, stamped "STUB - FAKE RESULTS", for layout checks only.
  Titles state the expected message: check each against the real numbers before the slides.
