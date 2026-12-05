# Engine design

Person A's module. Implements the engine API in `CONTRACT.md` §2 and returns `engine/types.py`'s
`RecognitionResult`. Why each choice was made: `DECISIONS.md` (ADR numbers in brackets).

## 1. Modules

| File | Role | Public to other modules? |
| --- | --- | --- |
| `settings.py` | knobs + derived grid constants, `fingerprint_settings()` | no |
| `fingerprint.py` | audio → spectrogram → integer peaks → hashes; `warp_peaks` for Stage 2 | no |
| `index.py` | `Index` class, `build_index`, `load_index`, `index_from_audio`, `lookup` | `build_index`, `load_index` via `engine/__init__.py` |
| `matching.py` | match query hashes against the index, offset-histogram scoring for all songs | no |
| `search.py` | `recognise()`: stages 0-3, result assembly | `recognise` via `engine/__init__.py` |
| `tests/` | unit tests, synthetic audio only | — |
| `tools/bench.py` | stage agreement, timing, MIN_SCORE sweep | — |

Data flow:

```
audio ──spectrogram──► Sxx ──find_peaks──► peaks (bin, frame) ints ──hash_peaks──► hashes + anchor frames
                                              │                                         │
                                  Stage 2: warp_peaks(s)                      lookup in Index (sorted arrays)
                                                                                        │
                                       pairs (song_id, song_t, query_t, anchor_idx, target_idx)
                                                                                        │
                                  offset histogram per song ──► best song, runner-up, winning pairs ──► RecognitionResult
```

## 2. Grid (all integer, see `settings.py`)

| Quantity | Value | Formula |
| --- | --- | --- |
| FFT window | 4410 samples (0.2 s) | `SAMPLE_RATE * FFT_WINDOW_SIZE` |
| Hop | 3859 samples (~0.175 s) | window − window//8 (scipy default overlap, as in abracadabra) |
| Frequency bin | 5 Hz, bins 0..2205 | `SAMPLE_RATE / NPERSEG` |
| Peak time | `frame * HOP / SAMPLE_RATE` | frame **start**, so time is exactly proportional to frame [ADR-1] |
| Target zone | dt 1..10 frames, \|df\| ≤ 400 bins | from TARGET_START / TARGET_T / TARGET_F |
| Hash | `(f1 // 4) << 20 \| (f2 // 4) << 8 \| dt` | int64; frequencies in 20 Hz cells [ADR-2, ADR-11] |

Speed convention (from `config.py`): a clip at speed s has clip time = song time / s and clip frequency = song
frequency × s. Converting a clip peak to the song's scale: `bin → bin / s`, `frame → frame * s`, kept as **floats**;
`hash_peaks` rounds exactly once (dt to the nearest frame, frequencies into 20 Hz cells) [ADR-1].

**Speed tolerance requirement [ADR-11].** A clip between two grid speeds is up to 0.5% off the nearest grid speed.
Every stage must still match it, so a hash must survive a 0.5% frequency/time error. Exact 5 Hz bins do not (a 2 kHz
peak moves 2 bins); 20 Hz cells do.

## 3. Index [ADR-3, ADR-4, ADR-5]

`Index` (module-level class in `index.py`, picklable):

| Field | Type | Meaning |
| --- | --- | --- |
| `hashes` | int64[N], sorted | every hash of every song |
| `song_frames` | int32[N] | anchor frame of that hash in the song |
| `song_ids` | int32[N] | song of that hash |
| `indexed_song_ids` | list[int] | songs actually fingerprinted (missing files are skipped with a warning) |
| `settings` | dict | `settings.fingerprint_settings()` at build time |

`lookup(index, query_hashes)` uses one `np.searchsorted` call for left and right edges, then expands the ranges so
**every** query occurrence of a hash is paired with **every** index occurrence (bug fix 2).

`load_index(path)`:
- file exists: unpickle, check `settings == fingerprint_settings()`, raise `ValueError("rebuild index")` on mismatch;
- file missing: return an **empty** `Index` and print a warning. Every query then returns "No match". This keeps
  `tests/test_contract.py::test_result_shape` green for teammates who have not downloaded `index.pkl`.

`build_index(songs_csv, out_path)`: reads songs via `common.songs.load_songs(songs_csv)`, resolves `filename` against
`config.SONGS_DIR` (absolute paths allowed for development), fingerprints songs in a `multiprocessing.Pool`
(`BUILD_WORKERS`), calls `index_from_audio` logic, pickles. Also `python -m engine.index`.

## 4. Matching and scoring [ADR-7]

For one candidate speed: pairs = lookup(query hashes). For each pair,
`offset = song_t − query_t_song_scale`, `bin = floor(offset / HIST_BIN_S)`. Count pairs per `(song_id, bin)` with
`np.unique`; a song's score is its largest bin count. Winner = highest score; its pairs in the winning bin are the
**inliers** used for `matched_points`, `matched_query_peaks` and Stage 3.

Across speeds: winner = (song, speed) with the highest score; `runner_up_score` = best score of any **other** song at
any speed tried; `speed_scores[s]` = best score of any song at speed s.

Decision: `confidence = (score − runner_up) / score` (0 if score is 0). `song_id = None` when
`score < MIN_SCORE` or `confidence < MIN_CONFIDENCE`.

## 5. Stages [ADR-8]

| Stage | Per candidate speed s | n_candidates | speed reported |
| --- | --- | --- | --- |
| 0 | fingerprint clip once, match | 1 | 1.0 |
| 1 | `change_speed(clip, 1/s)` → fingerprint → match; times ÷ s and Hz × s back to clip axes | len(speeds) | best s |
| 2 | fingerprint once; `warp_peaks(peaks, s)` (floats) → re-hash → match | len(speeds) | best s |
| 3 | Stage 2, then Theil–Sen slope k of the inliers (clip_t, song_t); re-match once at k with Stage 1's method | len(speeds) | k |

Stage 2 is **not** bit-identical to Stage 1. The clip's spectrogram covers a different stretch of song per frame
and per peak box, so it picks partly different peaks: only ~10% of warped hashes survive, against 60–80% after
resampling. That is still enough to win clearly (synthetic test: 30/30 correct, true score 34 vs 4 for the best
other song) at ~30× less time. Expect Stage 2 scores to be lower than Stage 1 scores. See EXPERIMENTS.md.

Stage 3 keeps the re-match only if it finds the same song with `score ≥ MIN_SCORE`; otherwise it returns the Stage 2
answer (with `stage = 3`). It refines only with ≥ `REFINE_MIN_POINTS` inliers and k in [0.9·SPEED_MIN, 1.1·SPEED_MAX].
`speed_scores` for Stage 3 is the Stage 2 curve.

## 6. Guarantees to Persons B and C (beyond CONTRACT.md) [ADR-9]

- `recognise` is single-process and side-effect free; safe inside B's `multiprocessing.Pool`. It never prints. [ADR-6]
- `load_index` is fast (numpy arrays); the `Index` pickles cheaply to pool workers.
- All scalar fields are plain Python `int` / `float` / `None`. Arrays are always shape `(n, 2)`, possibly `n = 0`.
- **No match** (`song_id is None`): `speed` is still the best candidate's speed (1.0 for stage 0), `score` and
  `confidence` are still filled in, `matched_points` and `matched_query_peaks` are empty, `speed_scores` is filled in.
- `query_peaks` are the peaks of the fingerprint that produced the reported match, in the clip's own axes
  (Hz, s). `matched_query_peaks` is always a subset of `query_peaks`.
- Silence or a clip too short to have peaks → a valid no-match result, never an exception.
- Missing `data/index.pkl` → empty index (every result is "No match") plus a console warning.
- `index.pkl` built with different settings → `load_index` raises with "rebuild" in the message.
