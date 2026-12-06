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

### 2026-12-06: 100-song index, benchmark and threshold check on real holdout songs

Settings unchanged (`settings.py` defaults, MIN_SCORE 10, MIN_CONFIDENCE 0.5). Data: local testing dataset,
100 indexed songs (415 min of audio) + 30 holdout songs (`data/holdout.csv`, never indexed). Machine: 18-CPU
Linux laptop, 15 GB RAM, Python in `.venv`.

**Index build** (`python -m engine.build`): 100 songs, 0 skipped, 1,542,516 hashes, 14.0 s, 7.2 MB.

**Quick bench** (`python -m engine.tools.bench --clips 1 --speeds 0.873 1.0 1.25`: 300 clips per stage):

| stage | correct | song ok | speed err median / p90 | score median | runner-up max | time median |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 0.33 (= all 1.0× clips) | 0.33 | 0 / 0 | 6 | 25 | 0.008 s |
| 1 | 0.88 | 0.97 | 0.34% / 0.80% | 98 | 128 | 0.72 s |
| 2 | 0.96 | 0.96 | 0.00% / 0.34% | 54 | 27 | 0.066 s |
| 3 | 0.98 | 0.98 | 0.00% / 0.16% | 94 | 52 | 0.110 s |

**Thresholds** (`python -m engine.tools.tune --holdout --stages 2 3 --clips 3 --seed 2`): 2,400 known clips
(100 songs × 8 speeds × 3) and 480 unknown clips (30 holdout songs × 8 speeds × 2) against the full 100-song
index. Cell = known correct / false-match rate on holdout clips.

| MIN_SCORE / MIN_CONFIDENCE | 0.0 | 0.3 | 0.4 | **0.5** | 0.6 |
| --- | --- | --- | --- | --- | --- |
| Stage 2, 8 | 0.99/0.57 | 0.98/0.05 | 0.97/0.01 | 0.96/0.00 | 0.93/0.00 |
| Stage 2, **10** | 0.98/0.25 | 0.98/0.04 | 0.97/0.01 | **0.96/0.00** | 0.93/0.00 |
| Stage 2, 20 | 0.94/0.00 | 0.94/0.00 | 0.94/0.00 | 0.94/0.00 | 0.92/0.00 |
| Stage 3, 8 | 0.99/0.60 | 0.99/0.07 | 0.98/0.02 | 0.98/0.00 | 0.97/0.00 |
| Stage 3, **10** | 0.99/0.29 | 0.98/0.06 | 0.98/0.02 | **0.98/0.00** | 0.97/0.00 |
| Stage 3, 20 | 0.98/0.00 | 0.98/0.00 | 0.98/0.00 | 0.98/0.00 | 0.97/0.00 |

As predicted (ADR-16/18), unknown songs score higher by chance with 100 songs: with the confidence check off, 25-29%
of holdout clips would be false matches at MIN_SCORE 10. The confidence threshold removes them all at 0.5, with no
loss of known accuracy compared to 0.4. **Thresholds confirmed unchanged** (ADR-18 updated). A seed-1 run was
killed by the out-of-memory killer (two tune runs + the clip generator at once on 15 GB); one run is enough.

**Full evaluation** (`python -m eval.run_eval --stages 0 1 2 3 --workers 12`, then `python -m eval.plots`):
4,800 synthetic clips of indexed songs, 300 synthetic holdout clips, 61 real Reels of indexed songs, 42 real holdout
uploads; all four stages on every clip (stage 1 is cheap enough: 7 min on 12 workers). Full tables in
`results/summary.md`, figures in `results/figures/`.

| stage | all synthetic (indexed) | clean, speed ≠ 1.0 | real Reels | holdout left unmatched | time median |
| --- | --- | --- | --- | --- | --- |
| 0 | 4.1% | 0.0% | 0.0% | 341/342 | 0.012 s |
| 1 | 94.6% | 98.3% | 73.8% | 342/342 | 1.05 s |
| 2 | 85.3% | 96.1% | 68.9% | 340/342 | 0.083 s |
| 3 | 92.0% | 98.6% | 78.7% | 341/342 | 0.140 s |

Stage 1 beats stage 3 overall only because of the hardest conditions (stage 1 / 3): 0 dB noise 74% / 43%, 5 dB
87% / 79%, 3 s clips 80% / 59%. On clean speed changes, reverb and real Reels stage 3 is equal or better, at 7×
less time. Warped peaks (stage 2, the start of stage 3) coincide with fewer song peaks than a recomputed spectrogram
when noise or a short clip leaves few strong peaks. Possible fix (not done): fall back to stage 1 when stage 3's
best score is low. **No wrong answers at stages 1-3:** every miss on an indexed song (stage 1: 277, 2: 723, 3: 399)
is "No match"; none names a wrong song or a speed > 1% off. Stage 0 named a wrong song 14 times (of 4,800).
All 42 real holdout uploads left unmatched at every stage.

### 2026-12-06: Stage 3 on 18 real Reels (30-song local test index)

Settings unchanged from Phase 7 (MIN_SCORE 10, MIN_CONFIDENCE 0.5). Index: 30 songs, 449,253 hashes. Clips: full
`data/reels/` uploads; labels from `data/measure_speed.py` (chroma match, engine-independent).

| clip | label (song @ speed) | stage 3 | score / conf |
| --- | --- | --- | --- |
| kesariya_sped_up | 1 @ 1.198 | 1 @ 1.202 | 94 / 0.88 |
| pasoori_sped_up | 16 @ 1.208 | 16 @ 1.207 | 64 / 0.91 |
| ranjha_slowed_reverb | 29 @ 0.848 | 29 @ 0.851 | 65 / 0.89 |
| apna_bana_le_slowed_reverb | 2 @ 0.898 | 2 @ 0.901 | 61 / 0.87 |
| channa_mereya_slowed_reverb | 24 @ 0.898 | 24 @ 0.899 | 55 / 0.85 |
| pasoori_ali_sethi_shae_gill_slowed_reverb | 16 @ 0.798 | 16 @ 0.795 | 55 / 0.89 |
| excuses_ap_dhillon_slowed_reverb | 14 @ 0.900 | 14 @ 0.899 | 45 / 0.84 |
| heeriye_..._sped_up | 9 @ 1.284 | 9 @ 1.284 | 37 / 0.84 |
| raataan_lambiyan_slowed_reverb | 5 @ 0.898 | 5 @ 0.900 | 26 / 0.54 |
| maan_meri_jaan_sped_up | 27 @ 1.112 | 27 @ 1.120 | 25 / 0.68 |
| agar_tum_saath_ho_slowed_reverb | 23 @ 0.876 | 23 @ 0.878 | 23 / 0.65 |
| kesariya_slowed_reverb | 1 @ 0.938 (label doubtful) | 1 @ 0.964 | 21 / 0.67 |
| tum_hi_ho_slowed_reverb | 3 @ 0.822 | 3 @ 0.819 | 18 / 0.67 |
| satranga_slowed_reverb | 7 @ 0.89 time-stretched | 7 @ 1.010 | 29 / 0.76 |
| chaleya_sped_up | 4 @ 1.102 | No match (4? @ 0.947) | 12 / 0.17 |
| srivalli_slowed_reverb | 17 @ 0.852 | No match | 6 / 0.00 |
| tujhe_kitna_chahne_lage (holdout) | -1 | No match | 7 / 0.00 |
| hawayein (holdout) | -1 | No match | 9 / 0.00 |

Right song: 14/16 indexed clips; speed within 1% of the label on 11 of them (excluding satranga, time-stretched,
and kesariya_slowed, whose label is doubtful). Holdout: 0/2 false matches. Two misses are low scores, not wrong
songs. Not a substitute for `eval.run_eval`.

### 2026-12-05: Decision thresholds (Phase 7, provisional)
`python -m engine.tools.tune --stages 2 3 --clips 5 --seed 1` and `--seed 2`: 160 known clips (4 songs × 8 speeds ×
5) and 128 leave-one-out clips per stage. Cell = known correct / unknown false-match rate.

| MIN_SCORE / MIN_CONFIDENCE | 0.0 | 0.4 | **0.5** | 0.6 |
| --- | --- | --- | --- | --- |
| Stage 2, 10 (seed 1 / 2) | 0.98/0.02, 0.99/0.02 | 0.98/0.01, 0.97/0.02 | **0.97/0.00, 0.96/0.00** | 0.94/0.00, 0.94/0.00 |
| Stage 3, 10 (seed 1 / 2) | 0.99/0.02, 1.00/0.02 | 0.99/0.02, 1.00/0.02 | **0.99/0.01, 1.00/0.00** | 0.99/0.00, 1.00/0.00 |
| Stage 2, 20 | 0.92/0.00, 0.92/0.00 | same | 0.92/0.00, 0.91/0.00 | 0.92/0.00, 0.91/0.00 |

Chosen `MIN_SCORE = 10`, `MIN_CONFIDENCE = 0.5` (ADR-18). Final bench with these (seed 0, 96 known clips, 64 unknown):

| stage | correct | speed err median / p90 | time median | false matches (unknown) |
| --- | --- | --- | --- | --- |
| 0 | 0.12 (1.00 at 1.0×) | 0 / 0 | 0.009 s | 0.00 |
| 1 | 0.91 | 0.00% / 0.86% | 0.84 s | 0.02 |
| 2 | 0.95 | 0.00% / 0.34% | 0.042 s | 0.00 |
| 3 | 0.97 | 0.08% / 0.18% | 0.085 s | 0.03 |

Retune on the full song list with holdout clips.

### 2026-12-05: Real-song tuning of hash, scoring and Stage 3 (Phases 4-6)
**Data.** The 4 development songs (17 min). `python -m engine.tools.bench` (index built in memory, clips cut
`length × speed` from a random start, then `change_speed`; correct = right song AND speed error < 1%), plus
throwaway scripts for the diagnostics. Settings as in `settings.py` at the time unless stated.

**1. Off-grid failure with linear 20 Hz cells (ADR-11 design).** Stage 1, 10 s clips, 2 starts × 4 songs:
0.873 → 5/8 correct, true scores 7-9 in the failures. Diagnosis: real songs' peak frequencies have percentiles
10/25/50/75/90 = 1.0 / 2.5 / **5.0** / 7.7 / 9.6 kHz (synthetic songs: mostly < 2 kHz). Hash survival for a 0.873 clip
resampled at grid speed 0.87 vs at the exact speed, by anchor frequency:

| anchor | 0-1 kHz | 1-2 kHz | 2-4 kHz | 4-8 kHz | 8-12 kHz |
| --- | --- | --- | --- | --- | --- |
| exact speed | 0.91 | 0.87 | 0.87 | 0.85 | 0.85 |
| 0.87 (20 Hz cells) | 0.31 | 0.25 | 0.14 | 0.02 | 0.00 |
| 0.87 (40 Hz cells) | 0.38 | 0.37 | 0.28 | 0.14 | 0.03 |

**2. Hash variants** (score at the nearest grid speed, 4 songs × 4 starts = 16 clips per speed; "oth" = best wrong
song). Linear 4 bins: Stage 1 at 0.875 6/16, Stage 2 2/16. Linear 8: 15/16, 12/16. Log f1 2% + ratio 1%: 16/16 and
14/16 with true median 37-188, oth ≤ 14. Then end-to-end (bench, Stages 2/3, 128 clips at 8 speeds; leave-one-out
= songs not in the index, 64 clips):

| anchor / ratio cells | Stage 2 / 3 correct | true score p10 (St 2 / 3) | not-in-index score p95 / max (St 3) |
| --- | --- | --- | --- |
| 1% / 1% | 0.99 / 0.99 | — | 13 / 19 |
| 2% / 1% | 0.99 / 0.99 | — | 20 / 25 |
| 3% / 1% | 0.99 / 0.99 | — | 26 / 32 |
| 1.5% / 0.5% | 1.00 / 1.00 | 26 / 38 | 9 / 15 |
| 2% / 0.5% | 1.00 / 1.00 | 26 / 41 | 11 / 14 |
| **2% / 0.3%** | **1.00 / 1.00** | **22 / 33** | **8 / 12** |
| 3% / 0.3% | 1.00 / 1.00 | 23 / 38 | 11 / 14 |

→ ADR-16: log anchor 2% + ratio 0.3% (finest that fits 12 bits).

**3. Frame phase.** Stage 0 true score of 10 s excerpts vs. the excerpt start's offset from the song's frame grid
(24 excerpts): aligned 478 (median), ¼ frame 99, ½ frame 60, ¾ frame 108. Hop 0.1 s (½ overlap): 1579 / 536 / 392 /
574, but 3.2× the hashes; hop 0.05 s: 13× the hashes. Real clips have random phase, so the hop stays at 0.175 s.
Consequence: in Stage 1, resampling shifts the phase, so a 1% wrong speed can outscore the right one (example: clip
at 1.0 scored 52 at 1.00 and 88 at 1.01).

**4. Bin edges.** Same clip: at 1.00 its true matches split 52 / 48 over two fixed 0.5 s bins (offset exactly 30.0 s),
and a repeat 6 s earlier won. → ADR-7 amended: sliding 0.5 s window.

**5. Stage 3 refinement** (60 clips, true speed uniform in 0.76-1.29, Stage 2 found the right song in all):

| method | median err | p90 | max | < 0.5% |
| --- | --- | --- | --- | --- |
| Stage 2 grid speed (baseline) | 0.20% | 0.53% | 0.69% | 0.88 |
| Theil–Sen on Stage 2 inliers | 0.47% | 1.27% | 2.49% | 0.55 |
| least squares on Stage 2 inliers | 0.51% | 1.20% | 2.35% | 0.50 |
| Theil–Sen after re-match at that slope | 0.45% | 1.15% | 2.11% | 0.56 |
| **fine warp search ±0.012, step 0.001** | **0.08%** | **0.23%** | **0.47%** | **1.00** |
| fine warp, score-weighted centroid | 0.11% | 0.27% | 0.63% | 0.98 |

→ ADR-17.

**6. Final bench** (default settings after ADR-16/17, `MIN_SCORE = 10`, seed 0, 3 clips × 8 speeds × 4 songs):

| stage | correct | song right | speed err median / p90 | score p10 / median | time median |
| --- | --- | --- | --- | --- | --- |
| 0 | 0.12 (1.00 at speed 1.0, 0 elsewhere) | 0.12 | 0 / 0 | 2 / 3 (69 at 1.0) | 0.008 s |
| 1 | 0.91 | 1.00 | 0.00% / 0.86% | 32 / 80 | 0.82 s |
| 2 | 0.96 | 0.97 | 0.00% / 0.34% | 18 / 48 | 0.036 s |
| 3 | 0.97 | 0.98 | 0.08% / 0.21% | 30 / 77 | 0.074 s |

Songs not in the index (leave-one-out, 64 clips): false matches at `MIN_SCORE = 10`: Stage 0 0%, 1 9%, 2 2%, 3 3%;
max score 9 / 12 / 11 / 12. Stage 2/3 misses are clips scoring just under 10 (quiet passages). Tuning: Phase 7.
Stage 2 is ~23× faster than Stage 1 and more accurate on speed (item 3).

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
