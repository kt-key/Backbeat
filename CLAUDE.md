# Instructions for every Claude session in this repo

Project: recognise songs in sped-up / slowed / reverbed short-video audio (Reels, Shorts), and report the
detected speed. Built on the Shazam-style method from abracadabra (MIT, Cameron MacLeod).

The project was planned for three people (A, B, C). **One person now does all three roles**, so a session
may work in any module. The A/B/C split is kept as the module layout and task lists:

| Role | Module | Task list |
| --- | --- | --- |
| A | `engine/` | `engine/TASKS.md` |
| B | `data/`, `eval/`, `results/` | `eval/TASKS.md` |
| C | `app/`, `slides/` | `app/TASKS.md` |

## Rules

1. Read `CONTRACT.md` and `engine/types.py` before writing code. They are the only things you may assume
   about the other modules.
2. Any module may be edited, but keep each commit to one module. Frozen files (`CONTRACT.md`, `CLAUDE.md`,
   `config.py`, `common/`, `engine/__init__.py`, `engine/types.py`, `tests/test_contract.py`) change only when
   the human asks, in a commit titled `contract: ...`. If you think the contract must change, ask first.
3. Other modules: use only the public API (`from engine import build_index, load_index, recognise,
   RecognitionResult, USING_STUB`). Never import from `engine.search`, `engine.index` or `engine.stub` directly.
4. Use `common.audio` for loading, saving, speed changes and excerpts. Never write a second version.
5. Run `pytest` before every commit. Do not commit if it fails.
6. Never commit audio files, `data/index.pkl`, or anything in `.gitignore`. The dataset is final (2026-12-06):
   the data CSVs (`data/songs.csv`, `data/holdout.csv`, `data/queries.csv`, `data/reels.csv`,
   `data/fetch_list.csv`, `data/fetch_log.csv`) and `results/` outputs are committed. Do not add songs or fetch
   more clips unless the human asks; audio and the index are shared as a zip (README, "Getting the dataset").
7. Small commits, message prefixed with the module: `engine: ...`, `eval: ...`, `app: ...`.
   Before pushing: `git pull --rebase`.
8. Run code from the repo root (`python -m eval.run_eval`, `streamlit run app/streamlit_app.py`).
9. Keep code readable: the human who owns the module must be able to explain every function in the viva.
   Prefer short, commented functions over clever ones.
