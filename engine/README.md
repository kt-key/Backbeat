# ReelShazam engine

Recognises a song in a short clip that may be sped up or slowed down (tempo and pitch together, as in Reels and
Shorts), and reports how fast it plays. Built on the Shazam method (Wang, 2003) as implemented in abracadabra
(MIT, Cameron MacLeod; `LICENSE-abracadabra.md`), with two bugs fixed and a speed search added in three stages.

```
python -m engine.build                 # fingerprint data/songs/*.mp3 listed in data/songs.csv -> data/index.pkl
python -m engine.tools.bench           # accuracy, speed error and time per stage on the real songs
python -m engine.tools.tune            # choose MIN_SCORE / MIN_CONFIDENCE (songs in vs. not in the index)
pytest engine/tests                    # unit tests, synthetic audio only (no ffmpeg needed)
```

Other modules use only `from engine import build_index, load_index, recognise, RecognitionResult, USING_STUB`
(CONTRACT.md). Design: `docs/DESIGN.md`. Every decision and the measurement behind it: `docs/DECISIONS.md`
(ADR-n) and `docs/EXPERIMENTS.md`.

## How it works

**Fingerprint** (`fingerprint.py`). Audio at 22,050 Hz → spectrogram (0.2 s windows, a new column every 0.175 s,
5 Hz per frequency bin) → *peaks*: points louder than everything in a 30 × 30 box around them, the strongest ones
kept. A peak is an integer (frequency bin, frame). Each peak (the *anchor*) is paired with every peak in a zone
0.05-1.85 s later and at most 2 kHz away (the *target*). A pair becomes one 64-bit number, the *hash*: the anchor's
frequency, the ratio target / anchor frequency, and the time gap in frames. One song gives ~60-80 hashes per second.

**Index** (`index.py`). Every hash of every song, with the song and the anchor's time, in three numpy arrays sorted
by hash (~16 bytes per hash; 4 songs = 1.1 MB, loads in under 1 ms). Finding a clip's hashes is a binary search
(`np.searchsorted`) for all of them at once, and every occurrence on both sides is kept.

**Scoring** (`matching.py`). For each pair of equal hashes, `offset = song time − clip time`. If the clip really is
that song, the true pairs all have the same offset (where the clip starts in the song); chance collisions are
spread out. A song's score = the most of its pairs whose offsets fit in one 0.5 s window. Best score wins;
`confidence = (score − best other song's score) / score`. "No match" when score < 10 or confidence < 0.5.

## The four stages (`search.py`)

| stage | idea | correct* | speed error (median) | time per 10 s clip |
| --- | --- | --- | --- | --- |
| 0 | plain Shazam: match the clip as it is | 97% at 1.0×, 0% at any other speed | — | 0.01 s |
| 1 | for each of 56 speeds s (0.75-1.30): resample the clip back to normal speed, fingerprint, match | 98.3% (91.2%) | 0.00% (off-grid 0.34%) | 1.05 s |
| 2 | fingerprint once; for each s move the peaks instead (frequency ÷ s, time × s) and re-hash | 96.1% | 0.00% (off-grid 0.27%) | 0.08 s |
| 3 | stage 2, then a finer search (steps of 0.001) around the best speed, then one re-match at that speed | 98.6% | 0.08% (off-grid 0.08%) | 0.14 s |

\* right song, on clean 10 s clips of the 100 indexed songs at 14 speeds other than 1.0× (2,800 clips, including
off-grid 0.873, 1.133 and 1.217). In brackets: right song *and* speed within 1%, where that is lower; for stages 2
and 3 every right song also had the speed within 1%. From `python -m eval.run_eval` + `eval.plots`
(`results/summary.md`, final 100-song dataset, 2026-12-06; the bracketed number from `results/results.csv`).
Over all 4,800 synthetic clips of indexed songs (noise, reverb and short clips included) stages 0-3 find the
right song in 4.1% / 94.6% / 85.3% / 92.0%.

Harder clips (stage 1 / stage 3): white noise at 0 dB SNR 74% / 43%; 3 s clips 80% / 59%; heavy reverb (room 0.9)
83% / 89%; real Reels of indexed songs 74% / 79% (61 clips). Songs not in the index: 0 of 42 real uploads and
≤ 2 of 300 synthetic clips falsely matched at any stage.

- **Stage 0** fails on sped-up clips because both the hash frequencies and the time gaps change with speed: at
  1.05× it recognised 0 of 200 clips, and 1 of 2,800 over all speeds other than 1.0× (during development, 0 of 12
  at 1.02× and 1.03×; 1.01× still works, thanks to the tolerant hash).
- **Stage 1** is the obvious fix and the slow baseline: one FFT per candidate speed. It finds the song most often
  (98.3% of clean clips), but its speed is often one grid step off (right song and speed: 91.2%): resampling shifts how the clip's 0.175 s frames line up with the song's
  frames, and that alignment changes the score more than a 1% speed error does.
- **Stage 2** needs no new FFT, so it is ~12× faster (0.08 s vs 1.05 s); and because the clip's own frames are
  kept, it is also more accurate on speed (right song and speed 96.1% vs 91.2%). It finds fewer hashes per match
  (lower scores) because a sped-up clip's spectrogram picks partly different peaks, so on hard clips (heavy noise,
  3 s) it misses more songs than stage 1: 85.3% vs 94.6% over all synthetic clips.
- **Stage 3** refines the speed between grid points, then re-matches by resampling at exactly that speed, which
  keeps many more hashes and gives a higher score. The plan was to read the speed off the slope of the matched
  points (Theil–Sen); measured, that slope is *less* precise than the 0.01 grid, because both time axes are in
  0.175 s frames (ADR-17). The matched points still lie on a line whose slope is the reported speed.

## What we fixed or changed from abracadabra

1. **Bug fix 1, hash time gap** (ADR-2). abracadabra hashes `p2[1] - p2[1]`, always 0, so the hash ignores timing.
   We use the real gap, in frames.
2. **Bug fix 2, lost query times** (ADR-3). abracadabra's lookup keeps only the last query time per hash
   (`h_dict[h] = t`). We pair every occurrence in the clip with every occurrence in the index.
3. **Silence** (ADR-7). `maximum_filter(..., cval=0)` makes every pixel of digital silence a "peak"; we require > 0.
4. **Negative offsets and bin edges** (ADR-7). abracadabra's histogram uses `int()` (rounds −0.3 to 0) and fixed
   bins, which split a true cluster lying on a bin edge (we measured a clip losing half its score). Sliding window.
5. **Speed-tolerant hash** (ADR-16, our main finding). A clip between two grid speeds is up to 0.5% off. Exact
   frequency bins break: in real songs the median peak is at 5 kHz, where 0.5% is 25 Hz = 5 bins. But a speed
   change multiplies *both* frequencies of a pair by the same factor, so the **ratio f2/f1 does not change at all**.
   The hash stores the ratio finely (0.3% cells) and only the anchor frequency coarsely (2% cells on a log scale,
   so the tolerance is the same at 200 Hz and 8 kHz). Stage 1 at 0.875× went from 6/16 to 16/16 clips correct.
6. **Fast index** (ADR-3). Sorted numpy arrays instead of a dict of Python tuples (estimated ~150 MB for 50 songs):
   ~14 MB for 50 songs, loads in milliseconds.

## Known limits

- Thresholds confirmed on the 100-song index with 30 real holdout songs (`engine.tools.tune --holdout`, ADR-18):
  without the confidence check 25-29% of unknown clips would be false matches; with it, none.
- Stage 2 (and so stage 3, which starts from it) loses more than stage 1 when the signal is weak: warped peaks
  match fewer song peaks than a re-computed spectrogram does. Stage 1 is better at 0-5 dB noise and on 3 s clips,
  at 7× the time. Every miss at stage 3 is a "No match", not a wrong song.
- A clip's score depends on how its frames line up with the song's (up to 8× between best and worst case). A
  smaller hop would reduce that but makes the index 3-13× larger (EXPERIMENTS, "frame phase").
- Phone re-recordings are untested. Time-stretched uploads (tempo changed, pitch kept) are outside the speed
  model and are recognised at the wrong speed or not at all.
