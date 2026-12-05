# Engine experiments and tuning log

Newest first. Each entry: date, what was measured, settings (anything differing from `settings.py` defaults),
data used, numbers, conclusion. Numbers here feed `engine/README.md` and the slides.

## Planned
- Index build: time and file size for the full song list.
- Stage 1 vs Stage 2 agreement (same song and same speed) on 10 s excerpts at grid and off-grid speeds
  (0.873, 1.133, 1.217). Target ≥ 95% agreement. If lower, try HASH_F_QUANT = 2, HASH_DT_QUANT = 2, smaller hop.
- Timing per stage for a 10 s clip with the full index. Target: Stage 2/3 < 2 s.
- Stage 3 speed error vs Stage 2 (Theil–Sen precision at 0.175 s frames).
- MIN_SCORE / MIN_CONFIDENCE sweep on holdout clips (song_id −1): false-match rate vs accuracy.

## Results

### 2026-12-05: Stage 2 feasibility and hash tolerance (synthetic audio)
**Data.** `engine/tests/synth.py` songs (seeded random 0.3 s notes of 3 sine tones, 150–5000 Hz). Excerpts cut at
`length × speed`, then `change_speed`. Settings: `settings.py` defaults except where stated. Scripts were throwaway
prototypes; `tools/bench.py` (Phase 5) will repeat this on real songs.

**1. Hash survival** (fraction of clip hashes also present in the original excerpt, 4 songs, 12 s):

| speed | Stage 2 warp (exact bins, rounded peaks) | Stage 1 resample | no warp |
| --- | --- | --- | --- |
| 0.80 | 0.04 | 0.80 | 0.00 |
| 0.873 | 0.08 | 0.80 | 0.00 |
| 1.25 | 0.08 | 0.60 | 0.00 |

Diagnosis: only 36–49% of warped clip peaks have *any* original peak within 4 cells: the clip's spectrogram
(window, 30-frame = 5.25 s peak box) covers a different stretch of song, so different maxima win. Matching peaks are
off by sd ≈ 0.6 bin / 0.7 frame. Smaller peak boxes or a 0.05 s hop did not help (≤ 0.29 even with ±1 tolerance,
and up to 300× more hashes). Warping the whole spectrogram instead of peaks was as slow as Stage 1.

**2. Recognition** (12 songs × 90 s index, 10 s clips, 56-speed grid; correct = right song and speed error < 0.6%):

| hash | Stage 2 correct | true score / best other (median) | s per query |
| --- | --- | --- | --- |
| exact bins, rounded warp | grid speeds 6/6 each, 0.873: 1/6 | 22–31 / 2 | 0.03 |
| exact bins, float warp | 28/30 | 12 / 2 | 0.02 |
| **4-bin cells, float warp** | **30/30** | **34 / 4** | **0.03** |
| 8-bin cells | 30/30 | 42 / 6 | 0.03 |
| log cells 1% / 2% / 3% | 30 / 26 / 19 | 35/6, 44/11, 56/16 | 0.04–0.06 |
| Stage 1, exact bins | 24/30 (0.873: 1/5) | 20 / 3 | 0.94 |
| Stage 1, 4-bin cells | 29/30 | 57 / 4 | 0.93 |

**Conclusions.** (a) Peak warping is a valid Stage 2: correct answers at ~30× less time than Stage 1, despite lower
scores. (b) Off-grid speeds need a speed-tolerant hash in every stage → `HASH_F_QUANT = 4` (ADR-11). (c) Warp in
floats, round once (ADR-1 amended). Synthetic audio only: re-check on real songs.
