# Engine experiments and tuning log

Newest first. Each entry: date, what was measured, settings (anything differing from `settings.py` defaults),
data used, numbers, conclusion. Numbers here feed `engine/README.md` and the slides.

## Planned
- Index build: time and file size for the full song list (done for the 4 development songs, 2026-12-05;
  repeat when the team's 30–50 songs arrive).
- Stage 1 vs Stage 2 agreement (same song and same speed) on 10 s excerpts at grid and off-grid speeds
  (0.873, 1.133, 1.217). Target ≥ 95% agreement. If lower, try HASH_F_QUANT = 2, HASH_DT_QUANT = 2, smaller hop.
- Timing per stage for a 10 s clip with the full index. Target: Stage 2/3 < 2 s.
- Stage 3 speed error vs Stage 2 (Theil–Sen precision at 0.175 s frames).
- MIN_SCORE / MIN_CONFIDENCE sweep on holdout clips (song_id −1): false-match rate vs accuracy.

## Results

### 2026-12-05: Stage 0 on the 4 development songs
10 s excerpts at 30 s and 100 s of each song (8 clips), index of the 4 songs, `settings.py` defaults.

| clip speed | correct | true score (min–median–max) | best other song | time per clip |
| --- | --- | --- | --- | --- |
| 1.00 | 8/8 | 11 – 29 – 193 | ≤ 5 | 0.01–0.02 s |
| 1.05 | 0/8 (all "No match") | 1–4 | 1–4 | 0.01 s |

Plain Shazam already fails at a 5% speed change: this is the motivating result for Stages 1-3. Two 1.0× clips
score only 11 and 13 (quiet intros at 30 s), close to `MIN_SCORE = 10`: see Phase 7 tuning.

### 2026-12-05: Index build (4 development songs)
**Data.** `data/songs/001-004.mp3` from the local `data/songs.csv` (17_18, 1PM, Ultimátum, The Mess I've Made),
17 min of audio in total. Settings: `settings.py` defaults (`HASH_F_QUANT = 4`, `INDEX_FORMAT_VERSION = 1`).
Machine: 16-CPU Windows laptop, Python 3.11, ffmpeg 9.1.

| quantity | value |
| --- | --- |
| songs indexed / skipped | 4 / 0 |
| hashes | 69,476 (song 1: 21,893 in 348 s; 2: 22,092 in 286 s; 3: 11,603 in 193 s; 4: 13,888 in 206 s) |
| hash density | 60–77 hashes per second of audio |
| build time | 4.9 s with the pool (4 workers = one per song), 5.4 s serial (`BUILD_WORKERS = 1`); same arrays |
| `index.pkl` size | 1.11 MB (≈ 16 bytes per hash: int64 + int32 + int32) |
| `load_index` in a fresh process | 0.9 ms (the `engine.index` import itself, scipy + pydub, takes 1.7 s) |
| distinct hashes | 55,362; most repeated hash occurs 20×; 34% of rows share their hash with another row |
| `lookup` time, 10 s query (~500–800 hashes) | 0.3–0.7 ms |

**Lookup sanity check** (10 s excerpt from the middle of each song; share of returned pairs that belong to the
right song, before any scoring): speed 1.0 → 0.71–0.89; speed 1.25 with Stage-2 warping back → 0.67–0.90.
The rest are collisions with other songs; Phase 3's offset histogram separates them (only true pairs line up).

**Projection for 50 songs** (≈ 4.5 min each, ~67 hashes/s): ≈ 0.9 M hashes, ≈ 14 MB file, build ≈ 15–30 s with the
pool. Collisions grow with the index; the score margin over the best other song must be re-checked on the full
song list (ADR-11 follow-up, Phase 5).

**Notes.** With 4 songs the pool barely helps (most time is per-song decoding + spawn overhead); it pays off with
more songs than CPUs. `load_audio` failed in a VS Code terminal opened before ffmpeg was installed: pydub warns
"Couldn't find ffmpeg" and the build stops with `FileNotFoundError`. Fix: restart VS Code / open a new terminal.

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
