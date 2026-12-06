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

### Getting the dataset

The dataset is final. Its CSVs are in Git; the audio and the index are shared as one zip on the team Drive,
`reelshazam-dataset-final.zip` (~810 MB). Unzip it **at the repo root**; it fills in `data/songs/` (100 indexed
songs `001.mp3`…, 30 holdout songs `h01.mp3`…), `data/reels/indexed/` and `data/reels/holdout/` (103 real clips)
and `data/index.pkl`, and carries the same CSVs as Git:

```bash
unzip reelshazam-dataset-final.zip -d .     # from the repo root; say "no" if asked to overwrite the CSVs
python -m data.make_queries                 # regenerate the 5,100 synthetic clips into data/queries/ (fixed seed)
```

The synthetic clips (`data/queries/`, ~2 GB) are not in the zip: `make_queries` rebuilds them exactly.
`data/index.pkl` can also be rebuilt with `python -m engine.build`. Without it the real engine answers
"No match" to everything. Do not run `python -m data.fetch_dataset`: the song list is closed.
Once the index exists, `pytest` also runs `test_real_roundtrip`, which decodes an mp3: ffmpeg must be on PATH.

## Status

| Module | State |
| --- | --- |
| Engine (A) | Real engine live on `main` (stages 0-3, `USING_STUB = False`). Index built on the final 100-song dataset; thresholds confirmed on 30 real holdout songs. Clean speed changes: stage 3 98.6% correct in 0.14 s per clip. See `engine/README.md`, `engine/docs/PROGRESS.md` |
| Data + eval (B) | Final dataset (100 indexed + 30 holdout songs, 5,100 synthetic clips, 103 real clips) evaluated on all four stages; CSVs, `results/results.csv`, figures and `results/summary.md` committed. See `eval/TASKS.md` |
| App + slides (C) | App complete on the public API; demo clips rechecked on the 100-song index. Slide outline written with every number from `results/summary.md`; deck not built yet. See `app/TASKS.md` |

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
python -m data.fetch_dataset                                 # (closed) how the songs + real clips were fetched
python -m data.measure_speed --write                         # measure real clips' speed into data/reels.csv
python -m data.add_reels                                     # register real clips from data/reels.csv
python -m eval.run_eval --stages 0 2 3                       # write results/results.csv
python -m eval.run_eval --stages 1 --limit 300               # stage 1 is slow: fixed subset
python -m eval.plots                                         # write results/figures/*.png + results/summary.md
streamlit run app/streamlit_app.py                           # demo app
RS_USE_STUB=1 streamlit run app/streamlit_app.py             # force the stand-in engine
```
