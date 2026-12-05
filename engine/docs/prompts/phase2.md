Written for: a fresh Claude Code session working as Person A on this repo.

# Prompt: Phase 2 — fingerprint index (A2)

I am Person A on this project (ReelShazam). You own `engine/` only.

Before writing any code, read in this order:
1. `CLAUDE.md` (repo root) and `engine/CLAUDE.md`
2. `engine/docs/PROGRESS.md`: status and the Phase 2 checklist
3. `engine/docs/DESIGN.md` §3 (index) and §6 (guarantees to B and C)
4. `engine/docs/DECISIONS.md`: ADR-3, ADR-4, ADR-5, ADR-6 and ADR-11
5. `CONTRACT.md`, `engine/types.py`, `config.py`, `common/songs.py`, `common/audio.py`
6. `engine/fingerprint.py` and `engine/settings.py` (already written and tested; do not change them unless a test shows a bug, and then tell me first)

## Goal
Implement `engine/index.py`: `Index`, `build_index`, `load_index`, `lookup`, `index_from_audio`, and the command
`python -m engine.index`. Do NOT create `engine/search.py` or `search_wip.py` in this phase (that is Phase 3).

## Requirements (from the approved plan and ADRs)
- **Index layout** (`Index`, module-level class so it pickles across processes):
  - `hashes`: int64, sorted ascending
  - `song_frames`: int32, anchor frame of each hash in its song
  - `song_ids`: int32, matching song of each hash
  - `indexed_song_ids`: list of ints actually fingerprinted
  - `settings`: `settings.fingerprint_settings()` at build time
  - `format_version`: `settings.INDEX_FORMAT_VERSION`
- **`lookup(index, query_hashes, query_frames)`**: one `np.searchsorted` for left and right edges, then
  `expand_ranges` (from `fingerprint.py`). Keep EVERY occurrence (abracadabra bug fix 2). Return the arrays the
  matcher needs: song id, song frame, query frame, for each pair. Do not score here; scoring is Phase 3.
- **`index_from_audio({song_id: audio})`**: the pure logic, no file IO. Calls `fingerprint.fingerprint` per song.
  It must work with synthetic audio (ADR-6).
- **`build_index(songs_csv=config.SONGS_CSV, out_path=config.INDEX_PATH)`**:
  - Reads songs with `common.songs.load_songs(songs_csv)`.
  - Resolves each `filename` against `config.SONGS_DIR`. Loads audio with `common.audio.load_audio`.
  - Missing file → print a warning and skip that song (do not fail). Record only the songs actually indexed.
  - Uses `multiprocessing.Pool(settings.BUILD_WORKERS)` for loading and fingerprinting. `BUILD_WORKERS = 1` must
    run serially with no pool. Put the worker function at module top level. The `python -m engine.index` entry point
    must be guarded by `if __name__ == "__main__":` (Windows uses spawn).
  - Prints progress and a final summary: songs indexed, songs skipped, hashes, time taken.
  - Pickles the `Index` to `out_path`, creating the parent directory.
- **`load_index(path=config.INDEX_PATH)`**:
  - File exists: unpickle, check `index.settings == settings.fingerprint_settings()` and `format_version`. On mismatch
    raise `ValueError` whose message contains "rebuild" and says which settings differ.
  - File missing: print a warning and return an EMPTY `Index` (ADR-5). Every lookup then returns nothing.
- Use `float`/`int` plainly; no printing inside `lookup` or `index_from_audio`.
- `engine/__init__.py` (frozen) must keep importing `build_index` and `load_index` from `.index`. Verify
  `from engine import build_index, load_index` still works and that `index.py` does not import `search`.

## Tests (`engine/tests/test_index.py`, synthetic audio only, use `engine/tests/synth.py`)
1. Build from three synthetic songs (seeds 1, 2, 3) in memory: `hashes` sorted; array lengths equal; `song_ids`
   are the three ids.
2. Save and load round trip gives identical arrays and settings.
3. `lookup`: a 10 s excerpt of song 2 returns pairs whose song id is 2 for the majority of matches.
   Every occurrence is kept: build a tiny hand-made index with a hash repeated twice and check both come back.
4. Stale settings: change a knob with `monkeypatch`, then `load_index` raises `ValueError` mentioning "rebuild".
5. Missing file → empty index, no exception, `lookup` returns empty arrays.
6. A missing song file in `songs.csv` is skipped with a warning (use a temporary CSV in pytest's `tmp_path`).

## Real-data step (after tests pass)
- Four development songs are in `data/songs/` as `001.mp3`–`004.mp3` (2–6 min each), listed in `data/songs.csv`.
  That `songs.csv` edit is LOCAL and uncommitted on purpose: Person B owns the file. Never stage `data/songs.csv`.
  The team's final 30–50 song list will replace it later.
- `load_audio` needs ffmpeg on PATH (installed via winget). If `pydub` warns that it can't find ffmpeg, open a new
  terminal or restart VS Code.
- Build the index: `.venv\Scripts\python -m engine.index`. Record build time, file size, number of songs, number of hashes,
  and songs skipped in `engine/docs/EXPERIMENTS.md` (new dated entry, "Index build").
- Sanity check: `python -c "from engine.index import load_index; ..."` loads it in well under a second.
- Do NOT commit `data/index.pkl` or any audio. `.gitignore` already covers them; check with `git status`.

## Done means
- `.venv\Scripts\python -m pytest -q` passes: the new tests, the existing 15 passing, and the 5 skips unchanged.
- `engine/docs/PROGRESS.md` updated: Phase 2 ticked, next step set to Phase 3, log entry added.
- `engine/docs/DESIGN.md` §3 updated if anything differs from the design; new ADR in `DECISIONS.md` for any new choice
  (for example, how missing songs are handled).
- Stop and report to me before committing. Show the `git status`, the pytest summary, and the index build numbers.
  I will say when to commit; the commit message is `engine: fingerprint index (phase 2)` and ends with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Stage only `engine/` files.

## Working style
- Short, commented functions. Every function must be explainable in the viva.
- Stop after tests and after the real-data build, and tell me what to check.
