# Engine progress (Person A)

Read this first in every session; update it at the end. Design: `DESIGN.md`. Why: `DECISIONS.md`.

## Status
**Current phase:** 0-7 done; **real engine live** (`engine/search.py`, `USING_STUB = False`), merged into `main`
(PR #3). Development now on Linux (`.venv/bin/python`, ffmpeg from the system package manager).
**Final dataset** (CSVs committed 2026-12-06): 100 songs in `data/songs.csv`, 30 holdout in `data/holdout.csv`, 103 real
clips in `data/reels.csv` (61 of indexed songs, 42 of holdout songs). `data/index.pkl` = 100-song build
(2026-12-06, 1.54 M hashes). Thresholds MIN_SCORE 10 / MIN_CONFIDENCE 0.5 confirmed on real holdout songs (ADR-18).
Full evaluation done: `results/results.csv` (all clips x stages 0-3), `results/summary.md`, `results/figures/`;
engine numbers in `README.md` and EXPERIMENTS 2026-12-06.
The final song list is the one the index and results were built from, so no rebuild or rerun is needed.
`README.md` and `docs/SLIDES.md` carry the final numbers. Audio + `index.pkl` are shared as a zip (repo README).
**Next step:** none required for the engine. Rebuild (`python -m engine.build`) only after a fingerprint-settings
change; then rerun the evaluation and recheck every number in `README.md`, `docs/SLIDES.md`, `slides/outline.md`.
Optional: stage 3 falls back to stage 1 when its score is low (better in heavy noise / 3 s clips; EXPERIMENTS).

## Phases
- [x] **0. Setup.** `.venv` + requirements (Python 3.11), ffmpeg 9.1 (winget; new terminals see it on PATH),
      git identity, `settings.py`, `LICENSE-abracadabra.md`, docs, `engine/CLAUDE.md`. Four development songs in
      `data/songs/001-004.mp3`, listed in a **local, uncommitted** `data/songs.csv` (Person B owns that file).
- [x] **1. Fingerprinting (A1).** `fingerprint.py` + `engine/tests/test_fingerprint.py` (7 tests) + `tests/synth.py`.
      Found and fixed a design flaw: exact-bin hashes fail at off-grid speeds in every stage → 20 Hz hash cells,
      float warping (ADR-1 amended, ADR-11, EXPERIMENTS 2026-12-05).
- [x] **2. Index (A2).** `index.py`, `python -m engine.index`, `engine/tests/test_index.py` (10 tests). Real index
      from the 4 development songs: 69,476 hashes, 1.1 MB, 4.9 s build, 0.9 ms load (EXPERIMENTS 2026-12-05).
      ADR-12 (missing songs skipped, decode errors fail), ADR-13 (`lookup` output).
- [x] **3. Matching + Stage 0 (A3).** `matching.py` (offset histogram, all songs at once), `search_wip.py`
      (Candidate framework, Stage 0), `tests/conftest.py` (shared synthetic index), `test_matching.py`,
      `test_search.py`. Real songs: 8/8 excerpts at 1.0×, 0/8 at 1.05× (EXPERIMENTS). The `git mv` to
      `search.py` moved to the end of Phase 6 (ADR-14).
- [x] **4. Stage 1 (A4).** Speed search by resampling. On real songs it exposed three problems, all fixed:
      linear 20 Hz hash cells fail off-grid (median real peak is 5 kHz) → log anchor + f2/f1 ratio hash (ADR-16,
      replaces ADR-11); fixed offset bins split clusters at bin edges → sliding window (ADR-7 amended); score
      depends strongly on frame phase, so Stage 1's speed is only ±1% (documented, not fixable cheaply).
- [x] **5. Stage 2 (A5).** Peak warping. `engine/tools/bench.py` (accuracy, speed error, time, leave-one-out).
      Stage 2 is 23× faster than Stage 1 and more accurate (96% vs 91% correct).
- [x] **6. Stage 3 + go-live (A6).** Theil–Sen measured worse than the grid → fine warp search ±0.012 in 0.001 steps
      + one re-match (ADR-17): 97% correct, speed error median 0.08%. `git mv search_wip.py search.py` (Checkpoints
      1 + 2 together, ADR-14); `python -m engine.build` (clean entry point). pytest: 52 passed, 2 skipped
      (B's CSVs).
- [x] **7. Hand-off (A7), provisional.** `engine/tools/tune.py`; thresholds MIN_SCORE 10, MIN_CONFIDENCE 0.5 from
      leave-one-out on 4 songs (ADR-18; final tuning needs B's holdout clips and the full song list).
      `engine/README.md` (viva notes), `docs/SLIDES.md` (stage slides for Person C).

## Blockers and dependencies
- ~~Final song list~~: the 100 + 30 holdout set was declared final on 2026-12-06.
- ~~Holdout clips from Person B~~: generated (`h*-holdout-*` rows in `data/queries.csv`).
- ffmpeg must be on PATH (`load_audio` decodes mp3 with it; without it pydub warns "Couldn't find ffmpeg" and
  `build_index` stops with `FileNotFoundError`). Linux: install it with the package manager.
- `data/index.pkl` (100-song build) is not committed (shared in the dataset zip); rebuild with `.venv/bin/python -m engine.build` after any
  fingerprint-settings change or new song list.
- ~~Final retune~~: thresholds confirmed on the final list's 30 real holdout songs (ADR-18).

## Messages to send the team
- On push: real engine is live; download `index.pkl` from Drive into `data/`; without it every result is
  "No match" (ADR-5). Behaviour notes for B and C: `DESIGN.md` §6. Build command: `python -m engine.build`.
- For B (graphs, summary) and C (slides): Stage 2 gives the same *answers* as Stage 1 but **lower scores** (median 48
  vs 80) and is more accurate on speed; Stage 1's speed is only ±1% (frame-phase effect). Stage 3 median speed error
  0.08%. Stage 0 fails on any speed change ≥ ~2%.
- For everyone: once `data/index.pkl` exists, the frozen `test_real_roundtrip` runs and decodes an mp3, so
  **ffmpeg must be on PATH** for `pytest` to pass.
- For C: stage slide content is in `engine/docs/SLIDES.md`; viva-level explanation in `engine/README.md`.
- Proposal (contract change, needs all three): skip `test_result_shape` when the real engine has no index.
- ~~Proposal (contract wording): CONTRACT.md §2 Stage 3 wording~~: done 2026-12-06 (fine warp search, ADR-17).

## Log
- 2026-12-05: plan approved. Phase 0 scaffolding; Phase 1 fingerprinting; Stage 2 / off-grid experiment → ADR-11.
  pytest: 15 passed, 5 skipped. Development songs renamed to 001-004.mp3; all four load via `common.audio`.
  First commit (Phases 0-1).
- 2026-12-05: Phase 2. `index.py` + 10 tests; pytest: 25 passed, 5 skipped. Real index built (4 songs, 0 skipped,
  69,476 hashes, 1.1 MB, 4.9 s pool / 5.4 s serial, identical arrays). Lookup on real 10 s excerpts: 67–90% of
  pairs belong to the right song before scoring. 34% of index rows share a hash (20 Hz cells): watch the score
  margin when the 50-song index exists. Committed 8fc4a6f.
- 2026-12-05: Phase 3. Matching + Stage 0; pytest 35 passed, 5 skipped. ADR-14 (search.py timing), ADR-15
  (tie-breaks). Committed b51ba0a.
- 2026-12-05: Phases 4-6. Real-song experiments (EXPERIMENTS "Real-song tuning") → ADR-16 (hash), ADR-7 amended
  (window), ADR-17 (Stage 3). Commits 51aad1e (hash + scoring), 79811b8 (stages 1-3 + bench), then go-live
  (search.py, engine/build.py). pytest 52 passed, 2 skipped; `test_real_roundtrip` passes.
- 2026-12-05: go-live commit faf4553 (search.py, engine/build.py). Note: that commit was made after a pytest run in
  a shell without ffmpeg on PATH, where the 3 `test_real_roundtrip` cases failed with FileNotFoundError; re-run
  with ffmpeg on PATH on the same tree: 52 passed. Always run pytest with ffmpeg on PATH and check before committing.
- 2026-12-05: Phase 7 (provisional). tune.py, ADR-18 thresholds (10 / 0.5), README, SLIDES. Final bench: correct
  0.12 / 0.91 / 0.95 / 0.97 for stages 0-3; false matches on unknown songs 0 / 2 / 0 / 3%.
- 2026-12-06: engine merged into `main` (PR #3). a local 30-song testing set, holdout list and clips exist; final
  rebuild + retune (ADR-18) is the next step. Slide outline (C) updated to the ADR-17 Stage 3 wording.
- 2026-12-06: index rebuilt on the 30-song local test set; pytest 54 passed. Stage 3 on the 18 real Reels: 14/16
  indexed clips right song, 2/2 holdout clips rejected (EXPERIMENTS).
- 2026-12-06: local dataset grown to 100 + 30 holdout songs and 60 real clips (`data/fetch_dataset.py`); index not
  yet rebuilt.
- 2026-12-06: index rebuilt on 100 songs (14 s); `tune --holdout` (new) confirmed thresholds on 30 real holdout
  songs; full evaluation of 5,203 clips x 4 stages; stage 1 vs 3 trade-off and "no wrong answers" recorded
  (EXPERIMENTS); README numbers replaced; demo clips rechecked.
- 2026-12-06: dataset declared final (no rebuild needed: same list). README: "correct" footnote fixed (it is right
  song; stage 1's right song *and* speed is 91.2%), stage 2 speed-up ~12× (was ~20× from the 4-song bench).
  `docs/SLIDES.md` moved from the 4-song numbers to the final `results/summary.md` numbers.
