# CONTRACT — the only things the three modules may assume about each other

Frozen files: `CONTRACT.md`, `CLAUDE.md`, `config.py`, `common/`, `engine/__init__.py`,
`engine/types.py`, `tests/test_contract.py`. Change them only after all three people agree
(post in the group first), in one small commit titled `contract: ...`.

## 1. Conventions

| Thing | Rule | Example |
| --- | --- | --- |
| Audio | mono float32 numpy array, values in [-1, 1], at `config.SAMPLE_RATE` (22050 Hz). Get it with `common.audio.load_audio(path)` | `a = load_audio("data/songs/001.mp3")` |
| Speed | how many times faster the clip plays than the original. Tempo and pitch both change | 1.25 = sped up, 0.80 = slowed. 10 s of song becomes 8 s at 1.25 |
| Making / undoing a speed change | `common.audio.change_speed(audio, speed)`; undo with `change_speed(clip, 1/speed)` | `clip = change_speed(excerpt(a, 30, 10), 1.25)` |
| Speed grid | `config.SPEED_GRID` = 0.75 to 1.30 in 0.01 steps (56 values) | |
| Song identity | integer `song_id` from `data/songs.csv`. Never file paths | `get_song(7)["title"]` |
| "No match" | `song_id = None` in results; `-1` in CSV files | |
| Times | seconds (float), never spectrogram frames, in every interface | |
| Speed error | percent: `100 * abs(pred - true) / true` | |
| Running code | from the repo root: `python -m eval.run_eval`, `streamlit run app/streamlit_app.py`, `pytest` | |

## 2. Engine API (`from engine import ...`)

```python
build_index(songs_csv=config.SONGS_CSV, out_path=config.INDEX_PATH) -> None
    # Fingerprints every song in songs.csv and saves the index file.

load_index(path=config.INDEX_PATH) -> Index
    # Returns an opaque object. Load ONCE and reuse (app: st.cache_resource).

recognise(audio, index, stage: int = 3, speeds: list[float] | None = None) -> RecognitionResult
    # stage 0: plain matching at speed 1.0 only (speeds ignored, n_candidates = 1)
    # stage 1: speed search, resampling the audio at every speed in `speeds` (default config.SPEED_GRID)
    # stage 2: speed search by warping peaks (same answers as stage 1, much faster)
    # stage 3: stage 2 + speed refinement from the slope of matched points + re-match at that speed

USING_STUB: bool   # True while the stand-in engine is active. Eval and app must show/record it.
```

`RecognitionResult` fields are defined in `engine/types.py` (read that file). Key rules:

- `speed` follows the speed convention. Stage 0 always returns 1.0.
- `confidence` is in [0, 1]. Initial definition: `(score - runner_up_score) / score`, and `song_id = None`
  when `score` is below the engine's minimum (in `engine/settings.py`). Person A may improve the formula
  but must keep the range and "higher = surer".
- `speed_scores` is sorted by speed. `matched_points` use the clip's own time axis.

## 3. CSV files (exact column order in `common/schemas.py`)

**`data/songs.csv`** (Person B owns the content): `song_id, title, film, language, year, filename`.
Audio files live in `data/songs/` named `001.mp3`, `002.mp3`, ... (not committed; shared via Drive).

**`data/queries.csv`** (Person B): one row per test clip. `song_id = -1` means the song is deliberately not
in the index. `speed_known = 0` for real Reels labelled by ear. `length_s` is the clip length after the speed
change. See `common/schemas.py` for every column.

**`results/results.csv`** (Person B): one row per (query, stage). Graphs use only rows with `engine = real`.

## 4. Shared acceptance test

`pytest` must pass before every push. With the real engine and a built index, `test_real_roundtrip` checks:
a 10 s excerpt of the first song at 1.0×, 0.873× and 1.25× must return that song with speed error < 1%.
