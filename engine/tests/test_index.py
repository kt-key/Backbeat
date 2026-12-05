"""Unit tests for engine/index.py. Synthetic audio only: no song files, no ffmpeg."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # repo root
sys.path.insert(0, str(Path(__file__).resolve().parent))       # for synth

from common.audio import excerpt  # noqa: E402
from engine import index as I  # noqa: E402
from engine import settings as S  # noqa: E402
from engine.fingerprint import fingerprint  # noqa: E402
from synth import synth_song  # noqa: E402


@pytest.fixture(scope="module")
def songs():
    return {1: synth_song(1), 2: synth_song(2), 3: synth_song(3)}


@pytest.fixture(scope="module")
def index(songs):
    return I.index_from_audio(songs)


def save(index, path):
    import pickle
    with open(path, "wb") as f:
        pickle.dump(index, f)


# 1. Build in memory
def test_build_from_synthetic_songs(index):
    assert len(index) > 0
    assert np.all(np.diff(index.hashes) >= 0)                       # sorted
    assert len(index.hashes) == len(index.song_frames) == len(index.song_ids)
    assert index.hashes.dtype == np.int64
    assert index.song_frames.dtype == np.int32 and index.song_ids.dtype == np.int32
    assert set(index.song_ids.tolist()) == {1, 2, 3}
    assert index.indexed_song_ids == [1, 2, 3]
    assert index.settings == S.fingerprint_settings()
    assert index.format_version == S.INDEX_FORMAT_VERSION


# 2. Save / load round trip
def test_save_load_round_trip(index, tmp_path):
    path = tmp_path / "index.pkl"
    save(index, path)
    loaded = I.load_index(path)
    assert np.array_equal(loaded.hashes, index.hashes)
    assert np.array_equal(loaded.song_frames, index.song_frames)
    assert np.array_equal(loaded.song_ids, index.song_ids)
    assert loaded.indexed_song_ids == index.indexed_song_ids
    assert loaded.settings == index.settings


# 3. lookup
def test_lookup_excerpt_finds_its_song(songs, index):
    _, h = fingerprint(excerpt(songs[2], 12.0, 10.0))
    pairs = I.lookup(index, h.hashes, h.anchor_frames)
    assert len(pairs.song_ids) > 0
    assert (pairs.song_ids == 2).mean() > 0.5                        # majority of matches
    assert len(pairs.song_ids) == len(pairs.song_frames) == len(pairs.query_frames) == len(pairs.query_idx)
    # query_idx traces each pair back to the query hash it came from
    assert np.array_equal(pairs.query_frames, h.anchor_frames[pairs.query_idx])


def test_lookup_keeps_every_occurrence():
    """Bug fix 2: a hash stored twice in the index, queried twice, gives 2 x 2 = 4 pairs."""
    tiny = I.Index(hashes=[5, 7, 7, 9], song_frames=[10, 20, 30, 40], song_ids=[1, 1, 2, 3],
                   indexed_song_ids=[1, 2, 3])
    pairs = I.lookup(tiny, np.array([7, 8, 7]), np.array([100, 200, 300]))
    got = sorted(zip(pairs.song_ids.tolist(), pairs.song_frames.tolist(), pairs.query_frames.tolist()))
    assert got == [(1, 20, 100), (1, 20, 300), (2, 30, 100), (2, 30, 300)]


# 4. Stale settings
@pytest.mark.parametrize("knob, value", [("PEAK_BOX_SIZE", 20), ("INDEX_FORMAT_VERSION", 999)])
def test_stale_settings_ask_for_rebuild(index, tmp_path, monkeypatch, knob, value):
    path = tmp_path / "index.pkl"
    save(index, path)
    monkeypatch.setattr(S, knob, value)
    with pytest.raises(ValueError, match="rebuild"):
        I.load_index(path)


def test_stale_settings_message_names_the_knob(index, tmp_path, monkeypatch):
    path = tmp_path / "index.pkl"
    save(index, path)
    monkeypatch.setattr(S, "PEAK_BOX_SIZE", 20)
    with pytest.raises(ValueError, match="peak_box_size"):
        I.load_index(path)


# 5. Missing index file
def test_missing_index_file_gives_empty_index(tmp_path, capsys):
    empty = I.load_index(tmp_path / "nope.pkl")
    assert "WARNING" in capsys.readouterr().out
    assert len(empty) == 0 and empty.indexed_song_ids == []
    pairs = I.lookup(empty, np.array([1, 2, 3], dtype=np.int64), np.array([0, 1, 2]))
    assert all(len(a) == 0 for a in pairs)


# 6. Missing song file in songs.csv
def test_build_skips_missing_song_file(tmp_path, monkeypatch, capsys):
    present = tmp_path / "present.mp3"
    present.write_bytes(b"")                     # only needs to exist: load_audio is replaced below
    csv = tmp_path / "songs.csv"
    csv.write_text("song_id,title,film,language,year,filename\n"
                   f"1,Present,,,,{present}\n"
                   f"2,Missing,,,,{tmp_path / 'missing.mp3'}\n", encoding="utf-8")
    monkeypatch.setattr(S, "BUILD_WORKERS", 1)  # serial: no pool, so the fake loader below is used
    monkeypatch.setattr(I, "load_audio", lambda path: synth_song(1, seconds=10))

    out = tmp_path / "sub" / "index.pkl"        # parent directory does not exist yet
    I.build_index(songs_csv=csv, out_path=out)

    printed = capsys.readouterr().out
    assert "WARNING" in printed and "song 2" in printed
    loaded = I.load_index(out)
    assert loaded.indexed_song_ids == [1]
    assert len(loaded) > 0 and set(loaded.song_ids.tolist()) == {1}


# Public API and module boundaries
def test_public_api_and_no_search_import():
    from engine import build_index, load_index  # noqa: F401  (frozen __init__ still imports cleanly)
    from engine.index import build_index, load_index  # noqa: F401,F811  (what __init__ uses once search.py exists)
    lines = Path(I.__file__).read_text(encoding="utf-8").splitlines()
    imports = [line for line in lines if line.startswith(("import ", "from "))]
    assert not any("search" in line for line in imports)
