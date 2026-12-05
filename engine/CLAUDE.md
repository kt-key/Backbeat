# engine/ — Person A's module

Before working here, read in this order:
1. `engine/docs/PROGRESS.md`: current phase, next step, blockers. Update it at the end of every session.
2. `engine/docs/DESIGN.md`: architecture, grid maths, data structures, what B and C rely on.
3. `engine/docs/DECISIONS.md`: why things are the way they are. Add an ADR for every new design choice.

Rules on top of the root `CLAUDE.md`:
- Develop search logic in `engine/search_wip.py` until Stage 0 passes. Creating `engine/search.py` switches the
  whole team from the stub to the real engine.
- `recognise()` must never start processes (Person B runs it inside a process pool).
- Every `RecognitionResult` field must be a plain Python `int`/`float`/`None`, and every array must be shaped `(n, 2)`.
- Engine unit tests live in `engine/tests/` and must run without ffmpeg or song files (use synthetic audio).
- Record benchmark and tuning numbers in `engine/docs/EXPERIMENTS.md`, with the date and settings used.
