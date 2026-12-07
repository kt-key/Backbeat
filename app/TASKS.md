# Person C — App and presentation (`app/`, `slides/`)

Goal: a Streamlit demo that uses only the public engine API, plus the slide deck and pitch.
Build against the stub engine from the first hour; nothing should change when the real engine arrives.

## Status

| Task | Code | Still to do |
| --- | --- | --- |
| C1 Skeleton | done (`app/streamlit_app.py`) | - |
| C2 Result views | done (`app/plots.py`; clips under 1 s are rejected) | - |
| C3 Real engine | live; demo clips rechecked on the 100-song index (all right at stage 3, confidence 0.80-0.91; `app/demo_clips/README.md`); app loads headless without errors | record a live-mic demo clip (in the room) |
| UI redesign | done 2026-12-06 (`app/DESIGN.md`): Console theme, two-column layout, pitch scale, restyled plots; behaviour unchanged | recheck the demo clips on the real index |
| C4 Slides | outline done (`slides/outline.md`), stage slides aligned with `engine/docs/SLIDES.md`; every number filled from the final dataset's `results/summary.md` | build the deck; record the backup video |

## Files to create

| File | Contents |
| --- | --- |
| `app/streamlit_app.py` | the app (start with `import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))`) |
| `app/plots.py` | matplotlib/plotly figure helpers used by the app |
| `app/demo_clips/README.md` | which demo clips to use and what each shows (clips themselves not committed) |
| `slides/outline.md` | slide-by-slide outline and speaker notes |

## Tasks, in order

### C1. App skeleton on the stub (~1.5 h)
- `@st.cache_resource` around `load_index()`.
- Inputs: `st.file_uploader` (mp3, wav, m4a, mp4) and microphone (`st.audio_input`).
  Save to a temp file, then `common.audio.load_audio`. Video files work the same way (ffmpeg).
- **Reel mode** toggle: off -> `recognise(audio, index, stage=0)`; on -> `stage=3`.
- Banner "STUB ENGINE — fake results" whenever `USING_STUB` is True.

### C2. Result views (~1.5 h)
- Result card: title, film, language (`common.songs.get_song`), detected speed (e.g. "1.25x — sped up",
  "0.80x — slowed"), confidence as %, query time, speeds tried. "No match" when `song_id is None`.
- **Speed curve:** `speed_scores` as a line chart with the detected speed marked.
- **Match scatter:** `matched_points` (clip time vs song time) with the fitted line; caption that its
  slope is the speed.
- **Spectrogram:** clip spectrogram with `query_peaks` (grey) and `matched_query_peaks` (highlighted).
- **"Play at normal speed"** button: `change_speed(audio, 1 / result.speed)` -> `st.audio`.
- **Side-by-side mode:** run stage 0 and stage 3 on the same clip and show both cards. This is the demo moment.

### C3. Real engine switch-over (~30 min, after A's Checkpoint 1/2)
- Pull, check the banner disappears, test with 3-4 real clips, fix any display issues.
- Pick 3 reliable demo clips (one sped up, one slowed + reverb, one live mic) and note them in
  `app/demo_clips/README.md`.

### C4. Slides and pitch (~3 h, Day 2, with input from A and B)
- Outline in `slides/outline.md`: problem -> why Shazam breaks (B's graph) -> pipeline, one slide per stage
  (A writes the content) -> results (B's figures) -> live demo -> related work (Panako) -> future work.
- Own the overall story and look so the deck reads as one piece. Check every number against
  `results/summary.md`.
- Record a 1-minute screen capture of the demo as a backup in case the live demo fails.
