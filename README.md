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

Download the song audio from the team Drive into `data/songs/` and, once Person A shares it,
`index.pkl` into `data/`.

## Layout

| Path | Owner | What |
| --- | --- | --- |
| `docs/IMPLEMENTATION_PLAN.md` | all | the team plan: who does what, schedule, setup |
| `CONTRACT.md` | all (frozen) | interfaces between modules — read first |
| `CLAUDE.md` | all (frozen) | rules for Claude sessions |
| `config.py`, `common/` | all (frozen) | shared constants, audio helpers, CSV layouts |
| `engine/` | Person A | fingerprinting, index, recognition stages 0-3 |
| `data/`, `eval/`, `results/` | Person B | test clips, evaluation runs, graphs |
| `app/`, `slides/` | Person C | Streamlit demo, slide deck |

## Commands (run from the repo root)

```bash
python -c "from engine import build_index; build_index()"   # build data/index.pkl
python -m data.make_queries                                  # generate test clips
python -m eval.run_eval --stages 0 1 2 3                     # write results/results.csv
python -m eval.plots                                         # write results/figures/*.png
streamlit run app/streamlit_app.py                           # demo app
RS_USE_STUB=1 streamlit run app/streamlit_app.py             # force the stand-in engine
```
