# Engine progress (Person A)

Read this first in every session; update it at the end. Design: `DESIGN.md`. Why: `DECISIONS.md`.

## Status
**Current phase:** 0-7 committed locally; **real engine live** (`engine/search.py`, `USING_STUB = False`).
`test_real_roundtrip` passes. **Pushed and merged** into `main` (PR #3, 2026-12-06): the whole team is on the
real engine.
A local testing dataset exists (not committed): 100 songs in `data/songs.csv`, 30 holdout in `data/holdout.csv`,
60 real clips in `data/reels.csv` (fetched with `data/fetch_dataset.py`). `data/index.pkl` is still the earlier
30-song build (2026-12-06); pytest 54 passed. Real-Reel smoke test on 30 songs: EXPERIMENTS 2026-12-06.
**Next step:** rebuild the index on the 100 songs (`python -m engine.build`), rerun bench / `--unknown` /
`engine.tools.tune`, retune thresholds (ADR-18; more songs → higher chance scores), then update README / SLIDES
numbers from `results/summary.md`.
Build the index with `python -m engine.build`; measure with `python -m engine.tools.bench`.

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
- Final song list: a local testing set (100 + 30 holdout) is in use; the final list is still to come.
- ~~Holdout clips from Person B~~: generated (`h*-holdout-*` rows in `data/queries.csv`).
- ffmpeg: a VS Code terminal opened before the winget install does not see it (pydub "Couldn't find ffmpeg",
  then `FileNotFoundError` in `build_index`). Restart VS Code, or in PowerShell refresh PATH for the session:
  `$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')`.
- `data/index.pkl` (earlier 30-song build) exists locally only; rebuild with `.venv\Scripts\python -m engine.build` after any
  fingerprint-settings change or new song list. Upload to Drive together with the push.
- When the 30-50 song list arrives: rebuild, rerun `python -m engine.tools.bench` and `--unknown`, recheck
  MIN_SCORE (more songs → higher scores for songs that are not in the index, ADR-16).

## Messages to send the team
- On push: real engine is live; download `index.pkl` from Drive into `data/`; without it every result is
  "No match" (ADR-5). Behaviour notes for B and C: `DESIGN.md` §6. Build command: `python -m engine.build`.
- For B (graphs, summary) and C (slides): Stage 2 gives the same *answers* as Stage 1 but **lower scores** (median 48
  vs 80) and is more accurate on speed; Stage 1's speed is only ±1% (frame-phase effect). Stage 3 median speed error
  0.08%. Stage 0 fails on any speed change ≥ ~2%.
- For everyone: once `data/index.pkl` exists, the frozen `test_real_roundtrip` runs and decodes an mp3, so
  **ffmpeg must be on PATH** for `pytest` to pass (restart VS Code after installing it).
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
