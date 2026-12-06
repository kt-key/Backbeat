# Slide outline and speaker notes

Owner: Person C. Stage slides: content from Person A. Results slides: figures and numbers from Person B.

**Rule for numbers:** no number goes on a slide unless it is in `results/summary.md` (B) or
`engine/README.md` (A). Every number below is a placeholder written as `{{name}}`; the checklist at the
end says where each one comes from. Before the final deck, search it for `{{` and find none.

**Target length:** about 12 minutes talk + 3 minutes live demo, 15 slides. Adjust to the slot we are given.

---

## The story in one breath

Shazam-style fingerprinting is fast and robust, but the sped-up and slowed edits that dominate Reels and
Shorts break it completely, because a speed change moves every peak in both time and frequency, so every
hash changes. We keep the Shazam method and add a speed search: try the clip at many speeds, find the
one where the fingerprints line up again, then refine it to a fraction of a percent.
We make that search fast by warping the peaks instead of the audio. Result: `{{acc_stage3}}` accuracy on
edited clips where plain matching gets `{{acc_stage0}}`, and the app tells you the speed too.

Every slide should move that sentence forward. If a slide does not, cut it.

---

## Look

- One idea per slide; the title is the idea as a sentence ("A speed change breaks every hash"), not a
  topic label ("Analysis").
- Same two colours as the app: **red** (#d62728) = the detected speed / matched points,
  **grey** = everything else. B's figures should use the same pair where they can.
- Graphs full width, large fonts (B saves at 200 dpi). At most ~15 words of text on a graph slide.
- Stage slides share one pipeline diagram; the current stage is highlighted in red, the rest grey,
  so the audience always knows where they are.
- Plain white background, one sans-serif font, no clip art. Song names in the demo are the only colour
  beyond red and grey.

---

## Slides

### 1. Title
**On slide:** project title ("Recognising sped-up and slowed songs in Reels"), the three names, guide,
institute, date. Small credit: "Built on abracadabra (MIT, Cameron MacLeod)".

**Notes (15 s):** Introduce the team in one line each, with what each person owned
(A engine, B data and evaluation, C app and presentation).

### 2. The problem: the song is there, but Shazam can't hear it
**On slide:** a phone screenshot of a Reel with a "sped up" / "slowed + reverb" song, and a Shazam-style
"No result" screen beside it. One line: "Most trending Reels audio is edited: sped up, slowed, reverbed."

**Notes (45 s):** Everyone has heard a familiar song on a Reel and been unable to name it. Creators
speed songs up (higher, faster) or slow them down and add reverb. If we can, cite how common this is:
count among our own collected real Reels (`{{n_reels_edited}}` of `{{n_reels_total}}` were speed-edited,
from B's B3 collection). Do not quote an industry statistic we cannot source.

### 3. What we built
**On slide:** three bullets.
- Recognise the song in sped-up, slowed and reverbed short-video audio.
- Report the detected speed (e.g. "1.25x — sped up").
- Explain the answer visually (live app).

**Notes (30 s):** Set expectations: a closed set of `{{n_songs}}` indexed songs, speeds from 0.75x to
1.30x. Speed here means tempo and pitch change together (the usual Reels edit), not time-stretching
that keeps pitch.

### 4. How Shazam works (in 60 seconds)
**On slide:** spectrogram → peaks ("constellation map") → pairs of peaks hashed as
(f1, f2, Δt) → look up hashes → histogram of time offsets; a tall bar = match.
Use the app's spectrogram view as the picture.

**Notes (60 s):** Wang 2003, "An Industrial-Strength Audio Search Algorithm". Peaks survive noise and
compression; pairs of peaks give specific hashes; true matches agree on one time offset, random ones do
not. We start from abracadabra's open-source version of this. Mention that we fixed two bugs in it
(A to give the one-line version of each; details in `engine/README.md`):
1. the hash used a time gap that was always 0;
2. the lookup kept only one query time per hash.

### 5. Why a speed change breaks it
**On slide:** one peak pair drawn at 1.0x and at 1.25x: frequencies x1.25, time gap ÷1.25, so the hash
(f1, f2, Δt) is different. Below it, **B's graph 2 (accuracy vs true speed), stage 0 line only**: high at
1.0x, falling to near zero within a few percent.

**Notes (60 s):** This is the key insight of the project. Playing a clip s times faster multiplies every
frequency by s and divides every time gap by s, so every hash changes, not just some. Read the number off
the graph: stage 0 accuracy is `{{acc_stage0_at_1.00}}` at 1.0x but `{{acc_stage0_at_1.05}}` at 1.05x
and `{{acc_stage0_edited}}` over all edited clips. Even a small edit is enough.

### 6. Our idea: search over speeds
**On slide:** pipeline diagram (used on slides 6–9):
`clip → peaks → [try speeds 0.75x … 1.30x] → match → best (song, speed) → refine speed → answer`.
Speed grid: 56 speeds, 0.75x to 1.30x in 0.01 steps.

**Notes (30 s):** If we undo the right speed, the hashes match again. We don't know the speed, so we
try all of them and keep the speed that gives the tallest histogram bar. The next three slides are
the three ways we did that, each better than the last.

### 7. Stage 1: resample the audio at every speed (baseline)
**On slide:** diagram highlighted at "try speeds"; "for each speed s: undo the speed, fingerprint,
match". Number: `{{time_stage1}}` s per 10 s clip.

**Notes (45 s, A writes the final text):** Correct but slow: one full fingerprinting per candidate
speed, 56 times per query. It is the reference that stages 2 and 3 must agree with.

### 8. Stage 2: warp the peaks instead of the audio
**On slide:** the constellation map stretched like a rubber sheet: frequency bin → bin / s,
frame → frame × s. Fingerprint once, re-hash 56 times. Numbers: same answers as stage 1 on
`{{stage2_agree_pct}}` of clips, `{{speedup_stage2}}`x faster.

**Notes (60 s, A writes the final text):** A speed change only scales the two axes, so we can apply the
inverse scaling to the peaks we already found instead of recomputing the spectrogram. It is also more exact
on speed than stage 1, because the clip keeps its own spectrogram frames. What makes warped peaks still hit
the index is the speed-tolerant hash (`engine/docs/SLIDES.md` §4): a speed change scales both frequencies of a
peak pair by the same factor, so their ratio f2/f1 does not change.

### 9. Stage 3: refine the speed
**On slide:** "search speeds 0.001 apart around stage 2's answer, then re-match once at that speed", and
the app's match scatter (clip time vs song time, points on a line whose slope is the speed).
Formula: song_time = speed × clip_time + start.

**Notes (60 s, A's text in `engine/docs/SLIDES.md` §5):** The grid only gives the speed to 0.01. Stage 3
repeats the peak warping on a ten-times finer grid around stage 2's answer (cheap: the peaks already
exist), then resamples the clip at exactly that speed and matches once more, which keeps many more hashes
and raises the score. We first planned to fit a line through the matched points (Theil–Sen) and read the
slope; measured, that was less precise than the grid itself, because both time axes come in 0.175 s
frames. The scatter still shows that the matches lie on a line whose slope is the speed.
Example: an off-grid clip at 0.873x is found at 0.87 by stage 2 and `{{speed_0873_stage3}}` by stage 3.

### 10. Results: the build-up
**On slide:** **B's graph 1 (headline)**: accuracy bars and median query time for stages 0–3.

**Notes (60 s):** Read it left to right. Stage 0 `{{acc_stage0}}` → stage 1 `{{acc_stage1}}` at
`{{time_stage1}}` s → stage 2 same accuracy at `{{time_stage2}}` s → stage 3 `{{acc_stage3}}` at
`{{time_stage3}}` s. Test set: `{{n_clips}}` synthetic clips from `{{n_songs}}` songs plus
`{{n_real}}` real clips.

### 11. Results: how exact is the speed, and what breaks it
**On slide:** two graphs side by side: **B's graph 4** (speed error vs true speed, stages 1 and 3) and
**B's graph 3** (accuracy vs SNR / reverb / clip length, stage 3). Pick the clearest panel of graph 3
if three is too many.

**Notes (60 s):** Median speed error `{{speed_err_stage3}}`% for stage 3 vs `{{speed_err_stage1}}`% for
stage 1 (grid limited). Be honest about limits: accuracy drops to `{{acc_snr0}}` at 0 dB SNR and
`{{acc_len3}}` for 3 s clips. Reverb ("slowed + reverb"): `{{acc_reverb09}}` at room size 0.9.

### 12. Results: real Reels, and not inventing matches
**On slide:** **B's graph 5** (real Reels accuracy per stage, with counts) and **graph 6**
(false matches on holdout songs per stage).

**Notes (45 s):** Real clips are the test that matters: `{{acc_real_stage3}}` (`{{n_real}}` clips) vs
`{{acc_real_stage0}}` for plain matching. Searching 56 speeds gives 56 chances to match by luck, so we
checked songs that are not in the index: false matches `{{false_match_stage3}}`.

### 13. Live demo
**On slide:** just "Live demo" and the app's URL / laptop.

**Notes (3 min):** follow the demo script below exactly. If anything fails, switch to the backup video
immediately; do not debug on stage.

### 14. Related work
**On slide:** short comparison table:

| | Shazam (Wang 2003) | Panako (Six & Leman 2014) | Ours |
| --- | --- | --- | --- |
| Handles speed change | No | Yes (speed-invariant hashes) | Yes (speed search) |
| Reports the speed | No | Yes | Yes, refined to 0.001 |
| Hash | peak pairs | peak triplets | peak pairs (unchanged) |

**Notes (45 s):** Panako takes the other route: hashes built from three peaks using ratios that do not
change when the clip is sped up, so it needs a new index format. We keep the standard Shazam index and
move the work to query time. Trade-off: our query cost grows with the number of speeds; stage 2 is what
keeps that affordable. Check the Panako paper before the talk and adjust the table if any cell is off.

### 15. Limitations, future work, thank you
**On slide:**
- Limits: speed range 0.75–1.30x; tempo-only edits (pitch kept) not handled; very short or very noisy
  clips (from slide 11).
- Future: wider speed range, pitch-preserving time-stretch, larger catalogue (index size and lookup
  speed), run on a phone.
- "Thank you — questions?"

**Notes (30 s):** End on the one-sentence story. Have the app open for questions.

---

## Live demo script (slide 13, about 3 minutes)

Prepare before the talk: app running (`streamlit run app/streamlit_app.py`), index loaded (open the page
once so the cache is warm), the three demo clips from `app/demo_clips/README.md` on the desktop, the
banner gone (real engine), speakers on, browser zoom ~125% so the back row can read it.

1. **Sped-up clip, side by side** (90 s). Turn on "Side by side", upload clip 1. Left card (plain):
   wrong or no match. Right card (Reel mode): correct song, "1.25x — sped up". This is the moment; pause.
   Click "Play at normal speed": the audience hears the original. Open "Match scatter": "the slope is
   the speed".
2. **Slowed + reverb** (45 s). Upload clip 2 with Reel mode on. Show the speed curve: one sharp peak
   below 1.0x.
3. **Live microphone** (45 s). "Record from microphone", play the third clip from a phone near the
   laptop for ~10 s. Show the result. If the room is too loud, skip to the backup video for this step.

## Backup plan

- **Backup video:** 1-minute screen recording of steps 1–3, recorded after C3 with the real engine
  (not before: the stub banner and fake results must not appear). File kept on the presenting laptop and
  on the team Drive, not in Git.
- Screenshots of the three demo results in hidden slides after slide 13.

## Likely viva questions (who answers)

- Why not just make the hash speed-invariant? → slide 14 / Panako trade-off (A).
- Why is stage 2 exactly as accurate as stage 1? What does rounding the warped peaks cost? (A)
- How did you pick the minimum score / avoid false matches? → holdout clips, graph 6 (A, B).
- How were the speed labels of real Reels obtained? (`speed_known = 0`, labelled by ear) (B).
- Why 0.75–1.30x? → covers common Reels edits; cost grows with the grid size (A, C).
- How does the app use the engine? → only the public API; same code ran on stub and real engine (C).

---

## Number checklist (fill from `results/summary.md` / `engine/README.md`, then delete this section)

| Placeholder | Meaning | Source |
| --- | --- | --- |
| `{{n_songs}}`, `{{n_clips}}`, `{{n_real}}` | indexed songs, synthetic clips, real clips | summary.md |
| `{{n_reels_edited}}`, `{{n_reels_total}}` | speed-edited Reels among those collected | B (B3) |
| `{{acc_stage0}}` … `{{acc_stage3}}` | accuracy per stage, all edited clips | summary.md, graph 1 |
| `{{acc_stage0_at_1.00}}`, `{{acc_stage0_at_1.05}}`, `{{acc_stage0_edited}}` | stage 0 accuracy by speed | summary.md, graph 2 |
| `{{time_stage1}}` … `{{time_stage3}}` | median query time (s), 10 s clip | summary.md, graph 1 |
| `{{stage2_agree_pct}}`, `{{speedup_stage2}}` | stage 2 vs stage 1 agreement and speed-up | engine/README.md (A5) |
| `{{speed_0873_stage3}}` | stage 3 speed on a 0.873x clip | A or summary.md |
| `{{speed_err_stage1}}`, `{{speed_err_stage3}}` | median speed error (%) | summary.md, graph 4 |
| `{{acc_snr0}}`, `{{acc_len3}}`, `{{acc_reverb09}}` | stage 3 accuracy at 0 dB, 3 s, room 0.9 | summary.md, graph 3 |
| `{{acc_real_stage0}}`, `{{acc_real_stage3}}` | real-clip accuracy | summary.md, graph 5 |
| `{{false_match_stage3}}` | false-match rate on holdout clips | summary.md, graph 6 |
| `{{acc_stage3}}` (story line) | headline number, same as slide 10 | summary.md |
