# Instructions for every Claude session in this repo

Project: recognise songs in sped-up / slowed / reverbed short-video audio (Reels, Shorts), and report the
detected speed. Built on the Shazam-style method from abracadabra (MIT, Cameron MacLeod).

Three people work in parallel, each with their own Claude session:

| Person | Owns | Task list |
| --- | --- | --- |
| A | `engine/` | `engine/TASKS.md` |
| B | `data/`, `eval/`, `results/` | `eval/TASKS.md` |
| C | `app/`, `slides/` | `app/TASKS.md` |

## Rules

1. Read `CONTRACT.md` and `engine/types.py` before writing code. They are the only things you may assume
   about the other modules.
2. Edit only files in your own person's folders. Never edit frozen files (`CONTRACT.md`, `CLAUDE.md`,
   `config.py`, `common/`, `engine/__init__.py`, `engine/types.py`, `tests/test_contract.py`).
   If you think the contract must change, stop and tell your human; they agree it with the team.
3. Other modules: use only the public API (`from engine import build_index, load_index, recognise,
   RecognitionResult, USING_STUB`). Never import from `engine.search`, `engine.index` or `engine.stub` directly.
4. Use `common.audio` for loading, saving, speed changes and excerpts. Never write a second version.
5. Run `pytest` before every commit. Do not commit if it fails.
6. Never commit audio files, `data/index.pkl`, or anything in `.gitignore`.
7. Small commits, message prefixed with the module: `engine: ...`, `eval: ...`, `app: ...`.
   Before pushing: `git pull --rebase`.
8. Run code from the repo root (`python -m eval.run_eval`, `streamlit run app/streamlit_app.py`).
9. Keep code readable: the human who owns the module must be able to explain every function in the viva.
   Prefer short, commented functions over clever ones.
