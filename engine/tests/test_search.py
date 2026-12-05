"""Unit tests for recognise() on synthetic audio (no song files, no ffmpeg)."""
import numpy as np
import pytest

import config
from common.audio import change_speed, excerpt
from engine import settings as S
from engine.index import Index
from engine.search_wip import recognise
from engine.types import RecognitionResult


def check_plain_types(r: RecognitionResult):
    """The guarantees of DESIGN.md §6: plain Python scalars, (n, 2) arrays, consistent no-match."""
    assert r.song_id is None or type(r.song_id) is int
    for v in (r.speed, r.confidence, r.elapsed_s):
        assert type(v) is float
    for v in (r.score, r.runner_up_score, r.stage, r.n_candidates):
        assert type(v) is int
    assert 0.0 <= r.confidence <= 1.0
    assert all(type(s) is float and type(n) is int for s, n in r.speed_scores)
    for arr in (r.matched_points, r.query_peaks, r.matched_query_peaks):
        assert arr.ndim == 2 and arr.shape[1] == 2
    if r.song_id is None:
        assert len(r.matched_points) == 0 and len(r.matched_query_peaks) == 0


def is_subset(rows, of):
    return all(any(np.allclose(r, o) for o in of) for r in rows)


# ---- Stage 0 ---------------------------------------------------------------------------------

def test_stage0_finds_excerpt(synth_songs, synth_index):
    r = recognise(excerpt(synth_songs[2], 20.0, 10.0), synth_index, stage=0)
    check_plain_types(r)
    assert r.song_id == 2 and r.speed == 1.0 and r.n_candidates == 1
    assert r.score >= S.MIN_SCORE and r.score > r.runner_up_score
    assert r.speed_scores == [(1.0, r.score)]
    # matched points lie on song_t = clip_t + 20 s (within one histogram bin)
    offsets = r.matched_points[:, 1] - r.matched_points[:, 0]
    assert len(offsets) == r.score and np.all(np.abs(offsets - 20.0) < S.HIST_BIN_S + S.S_PER_FRAME)
    assert len(r.matched_query_peaks) > 0 and is_subset(r.matched_query_peaks, r.query_peaks)


def test_stage0_silence_and_short_clip_are_no_match(synth_index):
    for audio in (np.zeros(10 * S.SAMPLE_RATE, np.float32), np.zeros(50, np.float32)):
        r = recognise(audio, synth_index, stage=0)
        check_plain_types(r)
        assert r.song_id is None and r.score == 0 and r.speed == 1.0 and len(r.query_peaks) == 0


def test_stage0_empty_index_is_no_match(synth_songs):
    r = recognise(excerpt(synth_songs[1], 5.0, 10.0), Index.empty(), stage=0)
    check_plain_types(r)
    assert r.song_id is None and r.score == 0 and len(r.query_peaks) > 0


def test_unknown_song_is_no_match(synth_index):
    """A song that is not in the index must not reach MIN_SCORE."""
    from synth import synth_song
    r = recognise(excerpt(synth_song(99), 10.0, 10.0), synth_index, stage=0)
    check_plain_types(r)
    assert r.song_id is None and r.score < S.MIN_SCORE


def sped_clip(song, start, seconds, speed):
    """`seconds` of clip at `speed`: cut seconds * speed of song, then change the speed (like Person B)."""
    return change_speed(excerpt(song, start, seconds * speed), speed)


def on_line(r, speed, tol_s):
    """matched_points lie on song_t = speed * clip_t + start (CONTRACT, types.py)."""
    p = r.matched_points
    start = np.median(p[:, 1] - speed * p[:, 0])
    return np.all(np.abs(p[:, 1] - speed * p[:, 0] - start) < tol_s)


def test_stage0_fails_on_sped_up_clip(synth_songs, synth_index):
    """Plain Shazam breaks at 1.1x: the motivation for stages 1-3."""
    r = recognise(sped_clip(synth_songs[4], 10.0, 10.0, 1.1), synth_index, stage=0)
    assert r.song_id is None


# ---- Stages 1-3 --------------------------------------------------------------------------------

def test_stage1_finds_song_and_speed(synth_songs, synth_index):
    speeds = [1.25, 0.8, 0.9, 1.0, 1.1, 1.2]                 # unsorted on purpose
    r = recognise(sped_clip(synth_songs[3], 8.0, 10.0, 1.2), synth_index, stage=1, speeds=speeds)
    check_plain_types(r)
    assert r.song_id == 3 and r.speed == 1.2 and r.n_candidates == 6
    assert [s for s, _ in r.speed_scores] == sorted(speeds)
    assert dict(r.speed_scores)[1.2] == r.score
    assert on_line(r, 1.2, S.HIST_BIN_S + 2 * S.S_PER_FRAME)
    # query peaks are in the clip's own axes: all inside a 10 s clip and below Nyquist
    assert r.query_peaks[:, 1].max() <= 10.0 and r.query_peaks[:, 0].max() <= S.SAMPLE_RATE / 2 * 1.2
    assert len(r.matched_query_peaks) > 0 and is_subset(r.matched_query_peaks, r.query_peaks)


@pytest.mark.parametrize("stage, max_err", [(2, 0.01), (3, 0.005)])
def test_stages_2_and_3_off_grid_speed(synth_songs, synth_index, stage, max_err):
    """0.873 lies between grid speeds 0.87 and 0.88: Stage 2 must still find the song within 1%;
    Stage 3's finer search must get closer."""
    r = recognise(sped_clip(synth_songs[5], 12.0, 10.0, 0.873), synth_index, stage=stage)
    check_plain_types(r)
    assert r.song_id == 5 and r.stage == stage
    assert r.n_candidates == len(config.SPEED_GRID) and len(r.speed_scores) == len(config.SPEED_GRID)
    assert abs(r.speed - 0.873) / 0.873 < max_err
    assert on_line(r, r.speed, S.HIST_BIN_S + 2 * S.S_PER_FRAME)
    assert is_subset(r.matched_query_peaks, r.query_peaks)


def test_stage3_never_worse_than_stage2_song(synth_songs, synth_index):
    clip = sped_clip(synth_songs[2], 20.0, 10.0, 1.217)
    r2 = recognise(clip, synth_index, stage=2)
    r3 = recognise(clip, synth_index, stage=3)
    assert r2.song_id == r3.song_id == 2
    assert r3.speed_scores == r2.speed_scores                  # Stage 3 reports the Stage 2 curve
    assert abs(r3.speed - 1.217) <= abs(r2.speed - 1.217) + 0.002


@pytest.mark.parametrize("stage", [1, 2, 3])
def test_silence_and_empty_index_all_stages(synth_songs, synth_index, stage):
    speeds = [0.9, 1.0, 1.1]
    for audio, index in ((np.zeros(5 * S.SAMPLE_RATE, np.float32), synth_index),
                         (np.zeros(10, np.float32), synth_index),
                         (excerpt(synth_songs[1], 5.0, 5.0), Index.empty())):
        r = recognise(audio, index, stage=stage, speeds=speeds)
        check_plain_types(r)
        assert r.song_id is None and r.score == 0 and r.n_candidates == 3 and r.speed == 1.0


def test_bad_stage_raises(synth_index):
    with pytest.raises(ValueError):
        recognise(np.zeros(1000, np.float32), synth_index, stage=4)


@pytest.mark.parametrize("stage", [0, 1, 2, 3])
def test_never_prints(synth_songs, synth_index, capsys, stage):
    recognise(excerpt(synth_songs[1], 5.0, 5.0), synth_index, stage=stage, speeds=[0.9, 1.0])
    assert capsys.readouterr().out == ""
