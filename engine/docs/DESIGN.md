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
| `build.py` | `python -m engine.build`: builds `data/index.pkl` (clean entry point, see ADR-12) | — |
| `tools/tune.py` | MIN_SCORE × MIN_CONFIDENCE table: known accuracy vs false matches on songs not in the index | — |
| `tests/` | unit tests, synthetic audio only | — |
| `tools/bench.py` | accuracy / speed error / time per stage on the real songs; leave-one-out false matches; `--set` knob overrides | — |

Data flow:

```
audio ──spectrogram──► Sxx ──find_peaks──► peaks (bin, frame) ints ──hash_peaks──► hashes + anchor frames
                                              │                                         │
                                  Stage 2: warp_peaks(s)                      lookup in Index (sorted arrays)
                                                                                        │
                         pairs (song_id, song_frame, query_frame, query_idx → anchor_idx, target_idx)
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
| Hash | `cell(ln f1, 2%) << 20 \| (cell(ln(f2/f1), 0.3%) + 2048) << 8 \| dt` | int64; log anchor cell + speed-invariant ratio [ADR-2, ADR-16] |

Speed convention (from `config.py`): a clip at speed s has clip time = song time / s and clip frequency = song
frequency × s. Converting a clip peak to the song's scale: `bin → bin / s`, `frame → frame * s`, kept as **floats**;
`hash_peaks` rounds exactly once (dt to the nearest frame, frequencies into 20 Hz cells) [ADR-1].

**Speed tolerance requirement [ADR-16].** A clip between two grid speeds is up to 0.5% off the nearest grid speed.
Every stage must still match it, so a hash must survive a 0.5% frequency/time error. A speed change multiplies all
frequencies by one factor: the ratio f2/f1 is unchanged, and the anchor f1 moves by a fixed *percentage*, so it goes
into log cells (2% wide). Linear cells (5 or 20 Hz) failed above ~2 kHz, where most peaks of real songs are.

## 3. Index [ADR-3, ADR-4, ADR-5, ADR-12, ADR-13]

`Index` (module-level class in `index.py`, picklable; `Index.empty()` has no rows):

| Field | Type | Meaning |
| --- | --- | --- |
| `hashes` | int64[N], sorted | every hash of every song |
| `song_frames` | int32[N] | anchor frame of that hash in the song |
| `song_ids` | int32[N] | song of that hash |
| `indexed_song_ids` | list[int] | songs actually fingerprinted (missing files are skipped with a warning) |
| `settings` | dict | `settings.fingerprint_settings()` at build time |
| `format_version` | int | `settings.INDEX_FORMAT_VERSION` at build time (layout of this class) |

Rows with equal hashes stay in song-id order, then song-frame order (stable sort), so builds are reproducible.

`lookup(index, query_hashes, query_frames) -> Pairs(song_ids, song_frames, query_frames, query_idx)`: two vectorised
`np.searchsorted` calls (left and right edges for all query hashes at once), then `expand_ranges`, so **every**
query occurrence of a hash is paired with **every** index occurrence (bug fix 2). `query_idx` is the position in
`query_hashes`, so the matcher can reach the query peaks via `Hashes.anchor_idx` / `target_idx`. No scoring here.

`index_from_audio({song_id: audio})`: the pure logic (fingerprint each song, concatenate, sort); no file IO,
used by the tests with synthetic audio. `index_from_hashes({song_id: (hashes, frames)})` is the shared second half.

`load_index(path)`:
- file exists: unpickle, check `format_version` and `settings == fingerprint_settings()`; on mismatch raise
  `ValueError` whose message contains "rebuild" and lists each differing setting (index value vs current value);
- file missing: return an **empty** `Index` and print a warning. Every query then returns "No match". This keeps
  `tests/test_contract.py::test_result_shape` green for teammates who have not downloaded `index.pkl`.

`build_index(songs_csv, out_path)`: reads songs via `common.songs.load_songs(songs_csv)`, resolves `filename` against
`config.SONGS_DIR` (an absolute filename overrides it). Missing file → `WARNING`, song skipped; decoding errors stop
the build (ADR-12). Loads + fingerprints in a `multiprocessing.Pool` of `min(BUILD_WORKERS or CPUs, songs)` workers
(1 = serial, no pool), prints one line per song and a summary (indexed, skipped, hashes, time), pickles, creating
the parent directory. Also `python -m engine.index`. Numbers for the 4 development songs: EXPERIMENTS 2026-12-05
(69k hashes, 1.1 MB, 5 s build, < 1 ms load).

## 4. Matching and scoring [ADR-7, ADR-15]

For one candidate speed: pairs = lookup(query hashes) (`matching.match_hashes`). For each pair,
`offset = song_t − query_t_song_scale` in seconds. A song's score is the largest number of its pairs whose offsets
fit in one window of `HIST_BIN_S` (0.5 s) — a sliding window over the sorted offsets, so a cluster is never split
by a bin edge. Winner = highest score; its pairs in the winning window are the **inliers** used for
`matched_points` and `matched_query_peaks`.

Across speeds: winner = (song, speed) maximising `(score, pairs of that song, −|speed − 1|)` (ADR-15);
`runner_up_score` = best score of any **other** song at any speed tried; `speed_scores[s]` = best score of any song
at speed s.

Decision: `confidence = (score − runner_up) / score` (0 if score is 0). `song_id = None` when
`score < MIN_SCORE` (10) or `confidence < MIN_CONFIDENCE` (0.5) — provisional values, ADR-18.

## 5. Stages [ADR-8]

| Stage | Per candidate speed s | n_candidates | speed reported |
| --- | --- | --- | --- |
| 0 | fingerprint clip once, match | 1 | 1.0 |
| 1 | `change_speed(clip, 1/s)` → fingerprint → match; times ÷ s and Hz × s back to clip axes | len(speeds) | best s |
| 2 | fingerprint once; `warp_peaks(peaks, s)` (floats) → re-hash → match | len(speeds) | best s |
| 3 | Stage 2, then warp at s2 ± 0.012 in 0.001 steps (best for the Stage 2 song) → k; re-match once at k with Stage 1's method | len(speeds) | k |

Stage 2 is **not** bit-identical to Stage 1. The clip's spectrogram covers a different stretch of song per frame
and per peak box, so it picks partly different peaks; expect Stage 2 scores to be lower than Stage 1 scores (real
songs: median 48 vs 80). It is nevertheless the more *accurate* stage on real songs (96% vs 91% song + speed within
1%) at ~25× less time: resampling (Stage 1) changes how the clip's frames line up with the song's frames, and the
score depends strongly on that alignment (EXPERIMENTS 2026-12-05, "frame phase"), so Stage 1 sometimes prefers a
neighbouring speed. Warping keeps the clip's own frames.

Stage 3 [ADR-17]: the fine warp search picks k; the re-match at k (resampling) usually scores higher than the warp,
and the stronger of the two is reported for the Stage 2 song. If Stage 2 found no song, Stage 3 returns the Stage 2
answer (with `stage = 3`). `speed_scores` and `n_candidates` for Stage 3 describe the Stage 2 grid search. Theil–Sen
was measured and rejected: at 0.175 s frames its slope is less precise than the 0.01 grid.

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
