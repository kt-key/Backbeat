# Engine progress (Person A)

Read this first in every session; update it at the end. Design: `DESIGN.md`. Why: `DECISIONS.md`.

## Status
**Current phase:** 0-2 committed; 3 (matching + Stage 0 in `search_wip.py`) committed.
**Next step:** Phase 4, Stage 1 in `search_wip.py`. `search.py` is created only when stages 0-3 all work (ADR-14).
The human asked (2026-12-05) to run all remaining phases without stopping, committing each phase locally;
**do not push** and do not upload `index.pkl`: that is the human's call (ADR-10).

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
- [ ] **4. Stage 1 (A4).** Speed search by resampling.
- [ ] **5. Stage 2 (A5).** Peak warping; `tools/bench.py` agreement and timing on real songs; re-check ADR-11.
- [ ] **6. Stage 3 → Checkpoint 2 (A6).** Theil–Sen + re-match; `test_real_roundtrip` passes; push.
- [ ] **7. Hand-off (A7).** Tune MIN_SCORE / MIN_CONFIDENCE on holdout clips; `engine/README.md`; stage slide content.

## Blockers and dependencies
- The team's final song list (30–50 songs + 10 holdout) from Person B. Until then: the 4 development songs.
  The local `data/songs.csv` edit must not be committed; `git stash` it if `git pull --rebase` complains.
- Holdout clips from Person B for Phase 7.
- ffmpeg: a VS Code terminal opened before the winget install does not see it (pydub "Couldn't find ffmpeg",
  then `FileNotFoundError` in `build_index`). Restart VS Code, or in PowerShell refresh PATH for the session:
  `$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')`.
- `data/index.pkl` (4 dev songs) exists locally only; rebuild with `.venv\Scripts\python -m engine.index` after any
  fingerprint-settings change or new song list. Upload to Drive only at Checkpoint 1.

## Messages to send the team
- At Checkpoint 1: real engine is live; download `index.pkl` from Drive into `data/`; without it every result is
  "No match" (ADR-5). Behaviour notes for B and C: `DESIGN.md` §6.
- For B (graphs, summary) and C (slides): Stage 2 gives the same *answers* as Stage 1 but **lower scores** (~10% of
  hashes survive warping vs 60–80% after resampling); the plan's "same answers" holds, "same scores" does not.
- Proposal (contract change, needs all three): skip `test_result_shape` when the real engine has no index.

## Log
- 2026-12-05: plan approved. Phase 0 scaffolding; Phase 1 fingerprinting; Stage 2 / off-grid experiment → ADR-11.
  pytest: 15 passed, 5 skipped. Development songs renamed to 001-004.mp3; all four load via `common.audio`.
  First commit (Phases 0-1).
- 2026-12-05: Phase 2. `index.py` + 10 tests; pytest: 25 passed, 5 skipped. Real index built (4 songs, 0 skipped,
  69,476 hashes, 1.1 MB, 4.9 s pool / 5.4 s serial, identical arrays). Lookup on real 10 s excerpts: 67–90% of
  pairs belong to the right song before scoring. 34% of index rows share a hash (20 Hz cells): watch the score
  margin when the 50-song index exists. Committed 8fc4a6f.
- 2026-12-05: Phase 3. Matching + Stage 0; pytest 35 passed, 5 skipped. ADR-14 (search.py timing), ADR-15
  (tie-breaks).
