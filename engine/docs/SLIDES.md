# Engine slide content (from Person A, for Person C's deck)

One slide per item below: title, on-slide text (short), a suggested visual, and speaker notes. Numbers are from
the final dataset's evaluation (100 indexed + 30 holdout songs, `results/summary.md`, 2026-12-06). "Clean clips" =
the 2,800 clean 10 s clips at the 14 speeds other than 1.0×. Numbers marked *(results.csv)* are not in
summary.md; they were counted from `results/results.csv`. Development-only numbers (4 songs) are marked as such.

---

## 1. Why Shazam breaks on Reels

**On slide**
- Shazam matches "fingerprints": pairs of spectrogram peaks (frequency 1, frequency 2, time gap)
- Speeding a song up by s multiplies every frequency by s and divides every time gap by s
- So almost every fingerprint changes: at 1.05× plain Shazam recognised 0 of 200 clips

**Visual:** the same spectrogram peaks at 1.0× and 1.25× (C's spectrogram view), one hash pair drawn on both.

**Notes:** our engine's Stage 0 is exactly this method, with abracadabra's two bugs fixed. 97% at normal speed, 1 of 2,800 clean clips at any other speed.

---

## 2. Stage 1: try every speed (brute force)

**On slide**
- For each of 56 speeds from 0.75× to 1.30×: slow the clip back down, fingerprint it again, match
- Finds the song: 98.3% of clean clips; right song *and* speed within 1%: 91.2% *(results.csv)*
- Slow: 56 spectrograms per clip, 1.05 s for a 10 s clip

**Visual:** speed curve (`speed_scores`): score against candidate speed, peak at the true speed.

**Notes:** the speed is sometimes one step (1%) off. Resampling shifts how the clip's analysis frames line up with
the song's frames, and that changes the score more than a 1% speed error does.

---

## 3. Stage 2: move the peaks, not the audio

**On slide**
- Fingerprint the clip once; for each speed s, move its peaks: frequency ÷ s, time × s
- No new spectrogram per speed: 0.08 s per clip, ~12× faster than Stage 1
- And more exact on speed: 96.1% right song and speed (Stage 1: 91.2%)

**Visual:** the clip's peaks before and after warping by 1/1.25, laid over the song's peaks.

**Notes:** scores are lower than in Stage 1 (fewer peaks coincide exactly, because a sped-up clip's spectrogram
picks partly different peaks). On clean clips the right song still wins clearly; on hard clips (heavy noise, 3 s)
the lower scores cost songs: 85.3% vs Stage 1's 94.6% over all synthetic clips. Stage 3 wins most of that back.

---

## 4. The trick that makes speed search work: a speed-proof hash

**On slide**
- Speeds between grid steps (e.g. 0.873×) are up to 0.5% off: at 5 kHz that is 25 Hz, enough to change the hash
- A speed change multiplies *both* frequencies of a pair by the same number, so **f2 / f1 never changes**
- Hash = (anchor frequency on a log scale, ratio f2/f1, time gap): off-grid clips 6/16 → 16/16 correct (4 development songs)

**Visual:** two peaks at 1 kHz and 1.5 kHz → at 1.25×: 1.25 kHz and 1.875 kHz; ratio 1.5 in both.

**Notes:** our own finding; the original design used plain 20 Hz frequency cells, which worked on synthetic test
tones (mostly below 2 kHz) but not on real music, whose median peak is at 5 kHz.

---

## 5. Stage 3: refine the speed

**On slide**
- Search finer speeds (steps of 0.001) around Stage 2's answer, then re-match once at exactly that speed
- Speed error: median 0.08% (Stage 2: limited by the 0.01 grid)
- Correct: 98.6% of clean clips (every one with the speed within 1%), at 0.14 s per clip

**Visual:** matched points (clip time vs song time) with the fitted line; its slope is the speed (C's scatter).

**Notes:** we first fitted a line through the matched points (Theil–Sen) and used its slope. Measured, that was less
precise than the grid itself (median 0.47% error), because both time axes come in 0.175 s steps. The finer peak
search is cheap because Stage 2 already has the peaks.

---

## 6. Results

| stage | right song, clean clips | song + speed within 1% *(results.csv)* | right song, all 4,800 synthetic | speed error median | time per 10 s clip |
| --- | --- | --- | --- | --- | --- |
| 0 plain Shazam | 0.0% (97% at 1.0×) | 0.0% | 4.1% | — | 0.01 s |
| 1 resample every speed | 98.3% | 91.2% | 94.6% | 0.00% | 1.05 s |
| 2 warp peaks | 96.1% | 96.1% | 85.3% | 0.00% | 0.08 s |
| 3 refine | 98.6% | 98.6% | 92.0% | 0.08% | 0.14 s |

Real Reels of indexed songs (61): 0.0% / 73.8% / 68.9% / 78.7%. Songs not in the index: stage 3 matched 1 of 342
clips falsely (0.3%), and none of the 42 real uploads (thresholds: score ≥ 10 and confidence ≥ 0.5).

---

## Backup slide: what we fixed in abracadabra

1. Hash time gap was always 0 (`p2[1] - p2[1]`) → real gap.
2. Lookup kept only the last clip time per hash → every occurrence kept.
3. Silence produced thousands of fake peaks → peaks must be louder than 0.
4. Offset histogram rounded negative offsets the wrong way and split clusters at bin edges → sliding 0.5 s window.
