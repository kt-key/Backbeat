# Person A — Recognition engine (`engine/`)

Goal: implement `build_index`, `load_index`, `recognise` (stages 0-3) exactly as in CONTRACT.md.
The stub (`engine/stub.py`) keeps the others working until `engine/search.py` exists. The moment you
create `search.py`, `engine/__init__.py` switches to your code, so create it only when it imports cleanly
(work in `search_wip.py` until then, or set `RS_USE_STUB=1` for the others).

## Files to create

| File | Contents |
| --- | --- |
| `engine/settings.py` | tuning knobs: FFT_WINDOW_SIZE=0.2, PEAK_BOX_SIZE=30, POINT_EFFICIENCY=0.8, TARGET_START=0.05, TARGET_T=1.8, TARGET_F=4000, HIST_BIN_S=0.5, MIN_SCORE (tune; start 10) |
| `engine/fingerprint.py` | spectrogram, peaks, hashing (adapted from abracadabra, with fixes) |
| `engine/index.py` | `build_index`, `load_index` |
| `engine/search.py` | `recognise` and stages 0-3 |
| `engine/LICENSE-abracadabra.md` | copy of abracadabra's MIT licence (we adapt its code) |

## Tasks, in order

### A1. Fingerprinting (~1.5 h)
- Adapt from abracadabra `fingerprint.py`: `spectrogram(audio)`, `find_peaks(Sxx)`.
- Represent peaks as **integer grid positions**: `(freq_bin, frame)`, plus helpers converting to Hz and
  seconds (`bin * SAMPLE_RATE / nperseg` Hz, `frame * hop / SAMPLE_RATE` s, hop from the spectrogram's
  time axis). Integers are what make Stage 2 warping exact enough to match.
- `hash_peaks(peaks) -> list[(hash_int, anchor_time_s, anchor_peak_idx, target_peak_idx)]`
  using hash of `(f1_bin, f2_bin, dt_frames)`.
  **Bug fix 1:** abracadabra hashes `p2[1]-p2[1]` (always 0). Use the real gap `t2 - t1`, in frames.
- Vectorise the target-zone search with numpy (abracadabra loops over all points per anchor).

### A2. Index (~1 h)
- `build_index`: for each row in songs.csv, `load_audio`, fingerprint, store
  `dict[hash] -> list[(song_time_s, song_id)]`; pickle to `config.INDEX_PATH`.
  Use `multiprocessing.Pool` over songs. Print progress.
- `load_index`: unpickle once; return an object (dict or small class).
- **Bug fix 2:** abracadabra's lookup keeps only the last query time per hash (`h_dict[h] = t`).
  Keep all of them.
- Share the built `index.pkl` on the team Drive so others do not rebuild it.

### A3. Matching core + Stage 0 (~1 h)
- `match(query_hashes, index) -> {song_id: list[(song_time_s, query_time_s, query_peak_idx)]}`.
- `score(pairs)`: abracadabra's offset histogram (`song_time - query_time`, bins of HIST_BIN_S); return
  best bin count and the pairs in that bin.
- Stage 0 = fingerprint clip, match, score, best song + runner-up. Fill every RecognitionResult field.
- **Checkpoint 1:** create `search.py` with Stage 0 working, run `pytest`, push, tell the team.

### A4. Stage 1 — brute-force speed search (~1 h)
- For each speed s in `speeds`: `change_speed(clip, 1/s)`, fingerprint, match, score.
- Keep best (song, s); runner-up = best score of any other song over all speeds; `speed_scores`.
- `matched_points`: convert query times back to the clip's own axis (divide by s).

### A5. Stage 2 — peak warping (~1-1.5 h)
- Fingerprint the clip once. For each s: `freq_bin -> round(freq_bin / s)`, `frame -> round(frame * s)`,
  re-hash, match, score. No FFT per candidate.
- Check: Stage 2 returns the same song and speed as Stage 1 on the test clips. Measure time for both.

### A6. Stage 3 — refinement (~1 h)
- Take the winning song's matched pairs from Stage 2; fit `song_time = k * query_time + c` with
  `scipy.stats.theilslopes` using clip-axis query times; `k` is the refined speed.
- Re-match once at the refined speed with Stage 1's audio method (`change_speed(clip, 1/k)`) to raise the
  score; report that score.
- **Checkpoint 2:** `test_real_roundtrip` passes (needs `data/index.pkl`).

### A7. Hand-off
- Tune MIN_SCORE using B's out-of-index clips (song_id -1) so false matches are rare.
- Write `engine/README.md`: one paragraph per stage plus the two bug fixes. This becomes your viva notes.

## Performance targets
Stage 2 or 3 under ~2 s for a 10 s clip with 50 songs on a laptop. If Stage 1 is slow, that is expected
(it is the baseline that Stage 2 speeds up).
