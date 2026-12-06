# BTP Implementation Plan: Three Parallel Workstreams

Dec 5, 2026 · Ujjwal. Live version: https://claude.ai/artifact/UBq5UCo5zaXmaBQJMPjjtu

## Overview

Three people, each with their own Claude chat, build three modules in separate folders of one GitHub repo. They connect only through a small written contract (`CONTRACT.md`) and a few shared files committed on day one. The engine ships a stand-in version in the first hour, so the evaluation and app work can run end to end before the real engine exists.

| Person | Module | Folders they own | Depends on |
| --- | --- | --- | --- |
| A | Recognition engine: fingerprinting, index, Stages 0–3 | `engine/` | shared files only |
| B | Test data and evaluation: songs list, test clips, real Reels, eval runs, graphs | `data/`, `eval/`, `results/` | `engine.recognise` (stub first, real later) |
| C | App and presentation: Streamlit app, demo clips, slide deck, pitch | `app/`, `slides/` | `engine.recognise` (stub first, real later) |

**Shared and frozen after setup:** `CONTRACT.md`, `CLAUDE.md`, `config.py`, `common/` (audio helpers, songs list loader), `engine/types.py` (the result type), `tests/test_contract.py`. A change to any of these is agreed by all three first.

The starter is already on GitHub at [ujjwal-dev23/btp-1-definitive-edition](https://github.com/ujjwal-dev23/btp-1-definitive-edition): every shared file, a working stub engine, a task list per person and a passing contract test. This file is a copy of the plan.

## Shared contract

The contract is everything one module may assume about another. The repo holds it as `CONTRACT.md`, with the code versions in `config.py`, `common/schemas.py` and `engine/types.py`.

### Conventions

| Thing | Rule |
| --- | --- |
| Audio | Mono float32 numpy array in [−1, 1] at 22,050 Hz, from `common.audio.load_audio(path)` |
| Speed | How many times faster the clip plays than the original; tempo and pitch both change. 1.25 = sped up, 0.80 = slowed |
| Making / undoing speed | `common.audio.change_speed(audio, speed)`; undo with `change_speed(clip, 1/speed)` |
| Speed grid | `config.SPEED_GRID`: 0.75 to 1.30 in 0.01 steps (56 values) |
| Song identity | Integer `song_id` from `data/songs.csv`, never a file path |
| No match | `song_id = None` in results, `-1` in CSV files |
| Times | Seconds in every interface, never spectrogram frames |
| Speed error | Percent: 100 × \|pred − true\| / true |

### Engine API

```python
from engine import build_index, load_index, recognise, RecognitionResult, USING_STUB

build_index(songs_csv=config.SONGS_CSV, out_path=config.INDEX_PATH) -> None
load_index(path=config.INDEX_PATH) -> Index          # load once, reuse
recognise(audio, index, stage=3, speeds=None) -> RecognitionResult
#   stage 0: match at 1.0x only
#   stage 1: speed search by resampling the audio at every speed
#   stage 2: speed search by warping peaks (same answers, faster)
#   stage 3: stage 2 + slope-based speed refinement + re-match
```

### RecognitionResult fields

| Field | Meaning |
| --- | --- |
| `song_id` | Matched song, or None |
| `speed` | Detected speed (always 1.0 at stage 0) |
| `score`, `runner_up_score` | Best histogram count for the winner; best for any other song |
| `confidence` | 0–1; initially (score − runner_up) / score |
| `stage`, `n_candidates`, `elapsed_s` | Which stage, how many speeds tried, time taken |
| `speed_scores` | (speed, best score) per candidate, sorted by speed — for the app's speed curve |
| `matched_points` | (clip time, song time) pairs for the winner — they lie on a line whose slope is the speed |
| `query_peaks`, `matched_query_peaks` | (Hz, s) peaks in the clip, and the ones that matched — for the spectrogram view |

### CSV files

- **`data/songs.csv`:** song_id, title, film, language, year, filename.
- **`data/queries.csv`:** query_id, path, song_id (−1 = not indexed), true_speed, speed_known, edit_type, snr_db, reverb_room, length_s, start_s, source.
- **`results/results.csv`:** query_id, stage, engine (stub/real), pred_song_id, pred_speed, score, runner_up_score, confidence, correct, speed_err_pct, elapsed_s, n_candidates.

### How the stub works

`engine/__init__.py` serves a stand-in engine with fake but correctly shaped results until `engine/search.py` exists, or whenever `RS_USE_STUB=1` is set. The flag `USING_STUB` tells the app to show a warning banner and tells the eval runner to tag rows as `stub`, so fake numbers never reach a graph.

`pytest` checks the conventions, the result fields and the CSV headers. Once the real engine and index exist, it also checks that the first song is recognised at 1.0×, 0.873× and 1.25× with under 1% speed error.

## Person A: recognition engine

Person A implements `build_index`, `load_index` and `recognise` (stages 0–3) in `engine/`, adapting abracadabra's code with its MIT licence kept. Full task list: `engine/TASKS.md`.

**Files:** `settings.py` (tuning knobs), `fingerprint.py`, `index.py`, `search.py`, `LICENSE-abracadabra.md`, `README.md`.

1. **Fingerprinting (~1.5 h).** Spectrogram and peaks from abracadabra. Store peaks as integer (frequency bin, frame) so warping can snap back to the grid. Hash (f1 bin, f2 bin, gap in frames), which fixes abracadabra's always-zero time gap. Vectorise the target-zone search.
2. **Index (~1 h).** Build `hash → [(song time, song_id)]` with a process pool and pickle it. Keep every query time per hash, which fixes the second bug. Upload `index.pkl` to the team Drive.
3. **Matching + Stage 0 (~1 h).** Offset histogram scoring, best song and runner-up, every result field filled. **Checkpoint 1:** create `search.py`, run `pytest`, push, tell the team. From here the others get real results.
4. **Stage 1 (~1 h).** For each speed s: `change_speed(clip, 1/s)`, fingerprint, match, score. Convert matched query times back to the clip's own time axis.
5. **Stage 2 (~1–1.5 h).** Fingerprint once; for each s, frequency bin → round(bin / s), frame → round(frame × s), re-hash and match. Confirm it agrees with Stage 1 and time both.
6. **Stage 3 (~1 h).** Theil–Sen line through the winner's matched points; the slope is the speed. Re-match once at that speed. **Checkpoint 2:** `test_real_roundtrip` passes.
   *As built:* Theil–Sen measured less precise than the 0.01 grid, so Stage 3 searches speeds 0.001 apart around Stage 2's answer instead, then re-matches (`engine/docs/DECISIONS.md` ADR-17). Index build is `python -m engine.build`.
7. **Hand-off.** Tune the minimum score on B's holdout clips so false matches are rare. Write `engine/README.md`: one paragraph per stage plus the two bug fixes, which doubles as viva notes.

**Target:** Stage 2 or 3 under about 2 s for a 10 s clip with 50 songs. Stage 1 is expected to be slow; it is the baseline Stage 2 speeds up.

**Not in A's scope:** test data, graphs, the app.

## Person B: test data and evaluation

Person B builds the labelled test set, the evaluation runner and every graph, working against the stub until A's Checkpoint 1. Full task list: `eval/TASKS.md`.

**Files:** `data/songs.csv`, `data/holdout.csv`, `data/make_queries.py`, `data/add_reels.py`, `eval/run_eval.py`, `eval/plots.py`, `results/summary.md`.

1. **Songs (~1 h, whole team).** Agree 30–50 indexed songs and 10 holdout songs that are never indexed. Name files `001.mp3`, `002.mp3`…, upload to Drive, fill `songs.csv`.
2. **Synthetic clips (~1.5 h).** `python -m data.make_queries`, fixed random seed, one CSV row per clip:
   - speed sweep: 2 excerpts per song × 15 speeds including off-grid 0.873, 1.133, 1.217;
   - noise at 1.25×: SNR 20, 10, 5, 0 dB;
   - slowed + reverb at 0.80×: room size 0.3, 0.6, 0.9;
   - clip length at 1.25×: 3, 5, 10 s;
   - holdout songs at random speeds with song_id −1.

   Cut `length × speed` seconds before changing speed so the final clip has the stated length. Test on 5 songs first; the full set is about 1,500–2,000 clips.
3. **Real clips (~1–2 h, shared by everyone).** 10–30 real Reels, Shorts or "slowed + reverb" uploads of indexed songs, plus about 10 phone-speaker re-recordings, registered by `python -m data.add_reels` with approximate speeds.
4. **Evaluation runner (~1.5 h).** `python -m eval.run_eval --stages 0 1 2 3`: load the index once, process pool over queries, one row per (query, stage), tag stub rows, resumable after a crash. Options `--limit`, `--source`, `--stages`.
5. **Graphs (~1.5–2 h, Day 2).** `python -m eval.plots`, real rows only, 200 dpi:
   1. build-up chart: accuracy bars and median query time across stages 0–3 (headline);
   2. accuracy vs true speed, one line per stage;
   3. accuracy vs SNR, reverb and clip length;
   4. speed error vs true speed;
   5. real Reels accuracy per stage;
   6. false matches on holdout clips.

   Write the key numbers to `results/summary.md` for the slides.

**Not in B's scope:** engine internals, the app.

## Person C: app and presentation

Person C builds the Streamlit demo on the public engine API from the first hour, then owns the slide deck and pitch. Full task list: `app/TASKS.md`.

**Files:** `app/streamlit_app.py`, `app/plots.py`, `app/demo_clips/README.md`, `slides/outline.md`.

1. **Skeleton on the stub (~1.5 h).** Cached `load_index()`; file upload (mp3, wav, m4a, mp4) and microphone input; Reel mode toggle (off = stage 0, on = stage 3); a "STUB ENGINE — fake results" banner while `USING_STUB` is true.
2. **Result views (~1.5 h):**
   - result card with title, film, language, speed ("1.25× — sped up"), confidence, time and number of speeds tried;
   - speed curve from `speed_scores`;
   - matched-points scatter with the fitted line (its slope is the speed);
   - spectrogram with all peaks grey and matched peaks highlighted;
   - "Play at normal speed" button using `change_speed(audio, 1 / speed)`;
   - side-by-side stage 0 vs stage 3 on the same clip, the key demo moment.
3. **Switch to the real engine (~30 min).** After A's checkpoints: pull, confirm the banner is gone, test real clips, choose 3 reliable demo clips (sped up, slowed + reverb, live mic).
4. **Slides and pitch (~3 h, Day 2).** Problem → why Shazam breaks → one slide per stage (A writes these) → results (B's figures) → live demo → Panako as related work → future work. C owns the story and look, checks every number against `results/summary.md`, and records a 1-minute backup video of the demo.

**Not in C's scope:** engine internals, generating test clips.

## Schedule and integration checkpoints

The overnight evaluation run is the deadline that matters on Day 1: everything before it feeds it. Hours count from when the team starts.

| When | Person A | Person B | Person C |
| --- | --- | --- | --- |
| Hour 0–1 (together) | Clone repo, everyone runs `pytest` | Song list agreed, audio to Drive | Everyone reads `CONTRACT.md` |
| Hours 1–4 | Fingerprinting, index, Stage 0 | Clip generator on 5 songs | App skeleton on the stub |
| **Checkpoint 1 (~hour 4)** | Push `search.py`, share `index.pkl` | Run eval on 20 clips with the real engine | Run the app with the real engine |
| Hours 4–8 | Stages 1 and 2 | Full clip set, eval runner finished | Result views and plots |
| Hours 8–10 | Stage 3, tune minimum score | Real Reels and phone clips | Collect Reels with B |
| **Checkpoint 2 (~hour 10)** | `test_real_roundtrip` passes | Start overnight run, all stages | Freeze app features |
| Day 2 morning | Engine README, stage slides | Graphs, `summary.md` | Demo clips, slide outline |
| Day 2 afternoon | Viva rehearsal | Viva rehearsal | Final deck, backup video |

**At each checkpoint,** all three pull `main` and run their own module against the real engine. Any mismatch is fixed then, not on Day 2.

**If A runs late:** B and C carry on with the stub. If Stage 2 or 3 is not ready by the overnight run, start it with stages 0 and 1, then add the rest in the morning; the runner is resumable.

## Working with the Claude chats

The repo's `CLAUDE.md` is read automatically by Claude Code at the start of every session. It tells each chat to read the contract first, edit only its own folders, never touch frozen files, run `pytest` before each commit, and keep code simple enough for its owner to explain in the viva.

If you use Claude on the web instead of Claude Code, paste `CLAUDE.md`, `CONTRACT.md`, `engine/types.py` and your `TASKS.md` into the first message.

### Kickoff prompts

**Person A:**

```
I am Person A on this project. Read CLAUDE.md, CONTRACT.md, engine/types.py and engine/TASKS.md.
Then work through engine/TASKS.md in order, starting with A1. The abracadabra source is at
https://github.com/notexactlyawe/abracadabra (fingerprint.py, recognise.py, storage.py): adapt it, keep its
MIT licence, and apply both bug fixes. Develop in engine/search_wip.py and only create engine/search.py
once Stage 0 imports and passes pytest. Stop after each task and tell me what to test.
```

**Person B:**

```
I am Person B on this project. Read CLAUDE.md, CONTRACT.md, common/ and eval/TASKS.md.
Then work through eval/TASKS.md in order, starting with B2 (songs.csv is being filled in by the team).
The engine is currently a stub: use only `from engine import ...` and make sure nothing needs to change
when the real engine arrives. Test with 5 songs before generating the full set. Stop after each task
and tell me what to check.
```

**Person C:**

```
I am Person C on this project. Read CLAUDE.md, CONTRACT.md, engine/types.py and app/TASKS.md.
Then build the Streamlit app in app/ following app/TASKS.md, starting with C1. The engine is a stub that
returns fake but correctly shaped results: use only `from engine import ...`, show the stub banner, and
make sure nothing needs to change when the real engine arrives. Stop after each task so I can try it.
```

### Team rules

- A contract change is proposed in the group chat, agreed by all three, then made in one commit titled `contract: ...`. Everyone pulls straight away.
- Each person reads and understands every function their Claude writes before committing it.
- `git pull --rebase` before every push. Because the folders do not overlap, conflicts should be rare.

## GitHub repository

The repository exists and holds the starter: [ujjwal-dev23/btp-1-definitive-edition](https://github.com/ujjwal-dev23/btp-1-definitive-edition), branch `main`. Two steps remain before parallel work starts: invite the teammates, and everyone clones and runs `pytest`.

### Done

- [x] Repository created and starter pushed to `main`: contract, `CLAUDE.md`, shared helpers, stub engine, task lists, contract tests.
- [x] README updated with the real clone URL.
- [x] This plan committed as `docs/IMPLEMENTATION_PLAN.md`.

### Still to do

- [ ] **Repo owner:** on the repo page, **Settings → Collaborators → Add people**, and add both teammates by GitHub username. They must accept the email invitation.
- [ ] **Repo owner:** create a shared Google Drive folder with `songs/` (audio named `001.mp3`…) and, later, `index.pkl`. Audio never goes into Git.
- [ ] **Everyone:** clone, install and test:

```bash
git clone https://github.com/ujjwal-dev23/btp-1-definitive-edition.git
cd btp-1-definitive-edition
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest                           # expect: 8 passed, 5 skipped
```

- Install ffmpeg for mp3/m4a/mp4 reading: `winget install ffmpeg` (Windows), `brew install ffmpeg` (macOS) or `sudo apt install ffmpeg` (Ubuntu).
- Python 3.10–3.12 is the safest choice. On 3.13+ the requirements also install `audioop-lts`, which the audio library needs.
- Copy the song audio from Drive into `data/songs/`.
- Start Claude Code inside the `btp-1-definitive-edition` folder and paste your kickoff prompt.
- If `git push` asks for a password, GitHub needs a token instead: run `gh auth login` (GitHub CLI), choose HTTPS, log in through the browser, then push again. GitHub Desktop also works.

### Daily workflow

```bash
git pull --rebase                # get the others' work
# ... work in your own folders ...
pytest                           # must pass
git add engine/                  # only your folders (A: engine/, B: data/ eval/ results/, C: app/ slides/)
git commit -m "engine: stage 1 speed search"
git push
```

If `git push` is rejected, run `git pull --rebase` and push again. A real conflict can only happen in a shared file, which is a sign that someone edited a frozen file.
