# Engine design decisions (ADRs)

Each entry: context, decision, consequences. Add a new numbered entry for every new design choice and update
the status of an old one if it changes. Never delete entries.

## ADR-1 Integer peak grid, time = frame start
- **Context.** Stage 2 warps peaks by the speed s and must produce the same hashes the song produced. Real-valued
  Hz/seconds have no natural rounding; scipy's time axis is frame *centre*, which adds a constant 0.1 s that does not
  scale with speed.
- **Decision.** Peaks are integer `(freq_bin, frame)`. Time = `frame * HOP / SR`; Hz = `bin * SR / NPERSEG`.
  Conversion to Hz/s happens only when filling `RecognitionResult`.
- **Consequences.** Status: accepted, **amended 2026-12-05**. Originally warping rounded peaks back to integers
  (`round(bin / s)`, `round(frame * s)`) and the hash rounded again. Measured: double rounding loses far more hashes.
  Now warped peaks stay floats and `hash_peaks` rounds once. Song and clip peaks are still integers.

## ADR-2 Packed integer hash of (f1, f2, dt); fixes abracadabra bug 1
- **Context.** abracadabra hashes `hash((p1[0], p2[0], p2[1]-p2[1]))`: the time gap is always 0, so the hash ignores
  timing and collides far more often.
- **Decision.** `h = (f1 // HASH_F_QUANT) << 20 | (f2 // HASH_F_QUANT) << 8 | (dt // HASH_DT_QUANT)` with dt in frames.
  f < 4096 (12 bits) and dt < 256 (8 bits) at every speed in the grid.
- **Consequences.** Deterministic across runs and machines (unlike Python's `hash()` of strings), works in numpy
  arrays. Status: accepted; frequency quantisation set to 4 bins by ADR-11.

## ADR-3 Index as sorted numpy arrays, every occurrence kept; fixes abracadabra bug 2
- **Context.** TASKS.md suggested `dict[hash] -> list[(t, id)]`. For about 50 songs that is roughly 750k Python
  tuples: around 150 MB in memory and slow to pickle. Person B's evaluation uses a process pool on Windows (spawn),
  so every worker loads the index; Person C caches it in Streamlit. abracadabra's lookup also keeps only the last
  query time per hash (`h_dict[h] = t`).
- **Decision.** Store three parallel arrays sorted by hash (`hashes`, `song_frames`, `song_ids`) and look up all
  query hashes with one `np.searchsorted`. Pair every query occurrence with every index occurrence.
- **Consequences.** About 10 MB, loads in milliseconds, explainable as "binary search in a sorted table".
  Status: accepted.

## ADR-4 Settings snapshot stored in the index
- **Context.** `index.pkl` is shared on Drive while settings are still being tuned. A stale index silently gives
  poor matches.
- **Decision.** Store `settings.fingerprint_settings()` in the index. `load_index` raises if it differs from the
  current settings.
- **Consequences.** After changing a fingerprint knob, rebuild and re-share the index. Status: accepted.

## ADR-5 Missing index file gives an empty index, not an error
- **Context.** `tests/test_contract.py::test_result_shape` (frozen) calls `load_index()` unconditionally. Once
  `engine/search.py` exists, everyone runs the real engine, and `pytest` must pass before every commit. Teammates
  without `index.pkl` would be blocked.
- **Decision.** If the file is missing, return an empty `Index` and print a warning. Every query returns "No match".
- **Consequences.** A missing index is visible only as a console warning and "No match" results. Proposed
  follow-up for the team (needs a `contract:` commit agreed by all three): skip `test_result_shape` when the real
  engine has no index, then make `load_index` raise. Status: accepted, follow-up open.

## ADR-6 No processes inside recognise()
- **Context.** Person B runs `recognise` inside `multiprocessing.Pool` workers. Pool workers are daemonic and cannot
  start their own pools.
- **Decision.** `recognise` is single-process and never prints. Only `build_index` uses a pool (`BUILD_WORKERS`,
  1 = serial). The core of index building is `index_from_audio({song_id: audio})`, separate from file IO.
- **Consequences.** Index building is testable with synthetic audio, without ffmpeg. Status: accepted.

## ADR-7 Scoring: floor-binned offsets, all songs at once
- **Context.** abracadabra builds the histogram with `np.arange(int(min(tks)), ...)`; `int()` rounds negative
  offsets toward zero, so bin edges shift. It also scores songs one at a time in Python.
- **Decision.** `bin = floor(offset / HIST_BIN_S)`; count `(song_id, bin)` pairs with `np.unique`.
  Peaks also require `Sxx > 0`: abracadabra's `maximum_filter(..., cval=0)` marks every zero pixel of digital
  silence as a peak.
- **Consequences.** Correct, vectorised scoring; the runner-up comes free. Status: accepted.

## ADR-8 Stage design
- **Context.** CONTRACT.md fixes the meaning of stages 0-3 and `test_result_shape` requires
  `n_candidates == len(SPEED_GRID)` for stages 1-3.
- **Decision.** As in `DESIGN.md` §5. Stage 3 = Stage 2 + Theil–Sen slope of inlier pairs + one audio re-match;
  falls back to the Stage 2 answer if the re-match loses the song. `n_candidates` stays `len(speeds)` in Stage 3.
- **Consequences.** If Theil–Sen proves noisy at 0.175 s frames, the fallback is a fine warp search (step 0.001)
  around the Stage 2 speed. Status: accepted, to be confirmed by experiment.

## ADR-9 Output semantics beyond the contract
- **Context.** B and C build displays and CSV rows from results; ambiguous cases (no match, empty clips, which peaks)
  must behave the same at every stage.
- **Decision.** As in `DESIGN.md` §6.
- **Consequences.** Tell B and C at Checkpoint 1. Status: accepted.

## ADR-10 Git flow around search.py
- **Context.** The moment `engine/search.py` exists on `main`, everyone switches from the stub to the real engine.
- **Decision.** `settings.py`, `fingerprint.py`, `index.py`, `matching.py` may land on `main` early (unused while the
  stub is active). Search logic lives in `search_wip.py` until Stage 0 passes, then `git mv` to `search.py`
  (Checkpoint 1), pushed together with uploading `index.pkl` to Drive.
- **Consequences.** Teammates switch once, to a working engine. Status: accepted.

## ADR-11 Speed-tolerant hash: 20 Hz frequency cells (2026-12-05)
- **Context.** Experiment (EXPERIMENTS.md, 2026-12-05) on a 12-song synthetic index: with exact 5 Hz bins, a clip at
  0.873× was recognised in only 1/5 cases by Stage 1. Nearest grid speed 0.87 is 0.34% off, which moves a 2 kHz peak
  by 1.4 bins, so most hashes change. `test_real_roundtrip` tests 0.873, and B's sweep tests 0.873, 1.133, 1.217.
  Requirement: a hash must survive the worst grid error, half a step = 0.5%.
- **Options measured (Stage 2, 30 queries, 6 speeds).** Exact bins 28/30; 4-bin cells 30/30 (true score 34 vs best
  other 4); 8-bin cells 30/30 (42 vs 6); log-frequency cells 1%/2%/3% 30/26/19 (more collisions, worse speed choice).
  Stage 1 with 4-bin cells 29/30 (exact bins: 24/30).
- **Decision.** `HASH_F_QUANT = 4` (20 Hz cells), linear. Warped peaks stay floats until hashing (ADR-1).
- **Consequences.** One hash design serves Stages 0-3. Fewer distinct hashes means more random collisions; recheck
  the margin on the real 50-song index (Phase 2/5). 8 is the fallback if real music needs more tolerance.
  Status: accepted, to be re-confirmed on real audio.

## ADR-12 Index building: missing songs skipped, everything else fails loudly (2026-12-05)
- **Context.** `songs.csv` (Person B) will list 30–50 songs whose audio is shared via Drive; a teammate may not
  have every file. A corrupt or undecodable file, or ffmpeg missing from PATH, is a different kind of problem.
- **Decision.** In `build_index`, a song whose file does not exist is skipped with a printed `WARNING` and left out
  of `indexed_song_ids`; the build continues. Any error while decoding or fingerprinting an existing file stops the
  build with the original exception. The pool uses `min(BUILD_WORKERS or CPUs, number of songs)` workers;
  `BUILD_WORKERS = 1` (or one song) runs serially with no pool. Results are collected in any order
  (`imap_unordered`) and the final table uses a stable sort by hash over songs in id order, so the pool and
  the serial build give byte-identical arrays (checked on the 4 development songs).
  `python -m engine.index` calls `engine.index.build_index` (not the `__main__` copy of the module), so the pickle
  refers to `engine.index.Index` and loads in every other process.
- **Consequences.** A partial index is possible but always visible: the warning, the summary line, and
  `index.indexed_song_ids`. If ffmpeg is not on PATH the build fails immediately rather than producing an empty
  index. Status: accepted.

## ADR-13 lookup() returns pairs with query_idx; scoring stays in matching.py (2026-12-05)
- **Context.** Phase 3 must report `matched_query_peaks` (which clip peaks took part in the winning matches) and
  convert Stage 2's warped frames back to the clip's own axis. A pair therefore has to be traceable to the query
  hash, and through `Hashes.anchor_idx` / `target_idx` to the query peaks.
- **Decision.** `lookup(index, query_hashes, query_frames) -> Pairs(song_ids, song_frames, query_frames,
  query_idx)`, one entry per (query occurrence, index occurrence) with equal hash. `query_idx` is the position in
  `query_hashes`. `query_frames` keeps the caller's dtype (float for warped Stage 2 peaks). Edges come from two
  vectorised `np.searchsorted` calls (`side="left"` and `side="right"`, all query hashes at once), then
  `expand_ranges`. No scoring and no unit conversion in `index.py`.
- **Consequences.** `matching.py` gets everything it needs from one call. Measured 0.3–0.7 ms per 10 s query on
  the 4-song index (EXPERIMENTS 2026-12-05). Status: accepted.

## ADR-14 search.py appears only when all four stages work (2026-12-05)
- **Context.** ADR-10 planned `git mv search_wip.py search.py` as soon as Stage 0 passes. But the frozen
  `tests/test_contract.py::test_result_shape` runs stages 0, 1, 2 **and** 3 the moment `search.py` exists, and
  `pytest` must pass before every commit. A Stage-0-only `search.py` would break every teammate's test run.
- **Decision.** Develop all stages in `search_wip.py` (Stage 0 committed first, Phase 3), and `git mv` it to
  `search.py` once stages 0-3 all return contract-valid results. Checkpoint 1 and Checkpoint 2 become one push.
  Engine unit tests import `engine.search_wip` until then, `engine.search` after.
- **Consequences.** Teammates switch from the stub once, to a complete engine. Pushing and uploading `index.pkl`
  stay with the human (ADR-10). Status: accepted.

## ADR-15 Winner selection and tie-breaks (2026-12-05)
- **Context.** Adjacent candidate speeds often give the same best score, and an empty or silent clip gives score 0
  at every speed; the reported speed must still be deterministic and sensible.
- **Decision.** Each candidate speed's best song is the one with the fullest offset bin (lower song id on ties).
  Across speeds the winner maximises `(score, number of pairs of that song at that speed, −|speed − 1|)`:
  more matched hashes means the speed fits better; failing that, prefer the speed closest to 1.0. So a clip with no
  matches reports speed 1.0 whenever 1.0 was tried. `runner_up_score` = best score of any other song at any speed.
- **Consequences.** Explainable in one sentence; no randomness. Status: accepted.
