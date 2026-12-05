# Engine progress (Person A)

Read this first in every session; update it at the end. Design: `DESIGN.md`. Why: `DECISIONS.md`.

## Status
**Current phase:** 0 and 1 done and committed.
**Next step:** Phase 2 `index.py`. Kickoff prompt: `engine/docs/prompts/phase2.md`.

## Phases
- [x] **0. Setup.** `.venv` + requirements (Python 3.11), ffmpeg 9.1 (winget; new terminals see it on PATH),
      git identity, `settings.py`, `LICENSE-abracadabra.md`, docs, `engine/CLAUDE.md`. Four development songs in
      `data/songs/001-004.mp3`, listed in a **local, uncommitted** `data/songs.csv` (Person B owns that file).
- [x] **1. Fingerprinting (A1).** `fingerprint.py` + `engine/tests/test_fingerprint.py` (7 tests) + `tests/synth.py`.
      Found and fixed a design flaw: exact-bin hashes fail at off-grid speeds in every stage → 20 Hz hash cells,
      float warping (ADR-1 amended, ADR-11, EXPERIMENTS 2026-12-05).
- [ ] **2. Index (A2).** `index.py`, `python -m engine.index`, tests; build the real index; time and size in EXPERIMENTS.
- [ ] **3. Matching + Stage 0 → Checkpoint 1 (A3).** `matching.py`, `search_wip.py` → `git mv` to `search.py`,
      push, upload `index.pkl`, message the team.
- [ ] **4. Stage 1 (A4).** Speed search by resampling.
- [ ] **5. Stage 2 (A5).** Peak warping; `tools/bench.py` agreement and timing on real songs; re-check ADR-11.
- [ ] **6. Stage 3 → Checkpoint 2 (A6).** Theil–Sen + re-match; `test_real_roundtrip` passes; push.
- [ ] **7. Hand-off (A7).** Tune MIN_SCORE / MIN_CONFIDENCE on holdout clips; `engine/README.md`; stage slide content.

## Blockers and dependencies
- The team's final song list (30–50 songs + 10 holdout) from Person B. Until then: the 4 development songs.
  The local `data/songs.csv` edit must not be committed; `git stash` it if `git pull --rebase` complains.
- Holdout clips from Person B for Phase 7.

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
