"""Contract tests. Everyone runs `pytest` before every push.

- Shape tests run against whichever engine is active (stub or real).
- The round-trip test runs only with the real engine and a built index.
"""
import csv
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config  # noqa: E402
from common import schemas  # noqa: E402
from common.audio import change_speed, excerpt  # noqa: E402
from engine import RecognitionResult, USING_STUB, load_index, recognise  # noqa: E402


def _tone(seconds=10.0):
    t = np.arange(int(seconds * config.SAMPLE_RATE)) / config.SAMPLE_RATE
    return (0.3 * np.sin(2 * np.pi * 440 * t) + 0.2 * np.sin(2 * np.pi * 660 * t)).astype(np.float32)


def test_change_speed_length_and_convention():
    a = _tone(10.0)
    fast = change_speed(a, 1.25)
    assert abs(len(fast) - len(a) / 1.25) <= 2          # sped up -> shorter
    slow = change_speed(a, 0.8)
    assert abs(len(slow) - len(a) / 0.8) <= 2           # slowed -> longer
    back = change_speed(fast, 1 / 1.25)
    assert abs(len(back) - len(a)) <= 4


def test_speed_grid():
    assert config.SPEED_GRID[0] == config.SPEED_MIN
    assert config.SPEED_GRID[-1] == config.SPEED_MAX
    assert 1.0 in config.SPEED_GRID


@pytest.mark.parametrize("stage", [0, 1, 2, 3])
def test_result_shape(stage):
    index = load_index()
    r = recognise(_tone(), index, stage=stage)
    assert isinstance(r, RecognitionResult)
    assert r.stage == stage
    assert r.song_id is None or isinstance(r.song_id, int)
    assert isinstance(r.speed, float)
    assert 0.0 <= r.confidence <= 1.0
    assert r.n_candidates == (1 if stage == 0 else len(config.SPEED_GRID))
    if stage == 0:
        assert r.speed == 1.0
    for arr in (r.matched_points, r.query_peaks, r.matched_query_peaks):
        assert arr.ndim == 2 and arr.shape[1] == 2
    speeds = [s for s, _ in r.speed_scores]
    assert speeds == sorted(speeds)


def test_custom_speed_list():
    r = recognise(_tone(), load_index(), stage=1, speeds=[0.9, 1.0, 1.1])
    assert r.n_candidates == 3


def _check_header(path, expected):
    if not Path(path).exists():
        pytest.skip(f"{path} not created yet")
    with open(path, newline="", encoding="utf-8") as f:
        header = next(csv.reader(f))
    assert header == expected, f"{path} columns must be exactly {expected}"


def test_songs_csv_schema():
    _check_header(config.SONGS_CSV, schemas.SONGS_COLUMNS)


def test_queries_csv_schema():
    _check_header(config.QUERIES_CSV, schemas.QUERIES_COLUMNS)


def test_results_csv_schema():
    _check_header(config.RESULTS_CSV, schemas.RESULTS_COLUMNS)


@pytest.mark.skipif(USING_STUB or not config.INDEX_PATH.exists(),
                    reason="needs the real engine and a built index")
@pytest.mark.parametrize("speed", [1.0, 0.873, 1.25])
def test_real_roundtrip(speed):
    from common.audio import load_audio
    from common.songs import load_songs, song_path
    sid = min(load_songs())
    clip = change_speed(excerpt(load_audio(song_path(sid)), 30.0, 10.0), speed)
    r = recognise(clip, load_index(), stage=3)
    assert r.song_id == sid
    assert abs(r.speed - speed) / speed < 0.01
