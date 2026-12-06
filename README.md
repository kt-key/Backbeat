# ReelShazam

Recognise songs in sped-up, slowed and "slowed + reverb" short-video audio, and report the detected speed.
Built on the Shazam-style fingerprinting method as implemented in
[abracadabra](https://github.com/notexactlyawe/abracadabra) (MIT licence, Cameron MacLeod).

## Setup

```bash
git clone https://github.com/ujjwal-dev23/btp-1-definitive-edition.git
cd btp-1-definitive-edition
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# ffmpeg is needed to read mp3/m4a/mp4:
#   Windows: winget install ffmpeg   macOS: brew install ffmpeg   Ubuntu: sudo apt install ffmpeg
pytest                             # should pass (some tests skip until data and engine exist)
```

Download the song audio from the team Drive into `data/songs/` (`001.mp3`… for `data/songs.csv`,
`h01.mp3`… for `data/holdout.csv`), then either download `index.pkl` from the Drive into `data/` or build it
yourself with `python -m engine.build`. Without `data/index.pkl` the real engine answers "No match" to everything.
Once the index exists, `pytest` also runs `test_real_roundtrip`, which decodes an mp3: ffmpeg must be on PATH.

## Status

| Module | State |
| --- | --- |
| Engine (A) | Real engine live on `main` (stages 0-3, `USING_STUB = False`). Last checked on the earlier 30-song index (14/16 real Reels recognised); the index must be rebuilt for the 100-song dataset. Thresholds provisional (tuned on 4 songs). See `engine/README.md`, `engine/docs/PROGRESS.md` |
| Data + eval (B) | Generator, YouTube fetcher, real-clip registration, speed measurement, eval runner and plots written. Local testing dataset (100 indexed + 30 holdout songs, 60 real clips) in use, not committed. Synthetic clips not yet regenerated for 100 songs; real evaluation not run yet. See `eval/TASKS.md` |
| App + slides (C) | App complete on the public API; slide outline written with `{{placeholders}}` until `results/summary.md` exists. See `app/TASKS.md` |

## Layout

| Path | Owner | What |
| --- | --- | --- |
| `docs/IMPLEMENTATION_PLAN.md` | all | the original three-person plan (one person now does all roles) |
| `CONTRACT.md` | all (frozen) | interfaces between modules — read first |
| `CLAUDE.md` | all (frozen) | rules for Claude sessions |
| `config.py`, `common/` | all (frozen) | shared constants, audio helpers, CSV layouts |
| `engine/` | Person A | fingerprinting, index, recognition stages 0-3 |
| `data/`, `eval/`, `results/` | Person B | test clips, evaluation runs, graphs |
| `app/`, `slides/` | Person C | Streamlit demo, slide deck |

## Commands (run from the repo root)

```bash
python -m engine.build                                       # build data/index.pkl from data/songs.csv
python -m engine.tools.bench                                 # engine accuracy / speed error / time per stage
python -m engine.tools.tune                                  # choose MIN_SCORE / MIN_CONFIDENCE
python -m data.make_queries                                  # generate synthetic test clips
python -m data.fetch_dataset                                 # download songs + real clips from data/fetch_list.csv (local)
python -m data.measure_speed --write                         # measure real clips' speed into data/reels.csv
python -m data.add_reels                                     # register real clips from data/reels.csv
python -m eval.run_eval --stages 0 2 3                       # write results/results.csv
python -m eval.run_eval --stages 1 --limit 300               # stage 1 is slow: fixed subset
python -m eval.plots                                         # write results/figures/*.png + results/summary.md
streamlit run app/streamlit_app.py                           # demo app
RS_USE_STUB=1 streamlit run app/streamlit_app.py             # force the stand-in engine
```
