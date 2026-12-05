"""Unit tests for recognise() on synthetic audio (no song files, no ffmpeg)."""
import numpy as np
import pytest

from common.audio import excerpt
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


@pytest.mark.parametrize("stage", [0])
def test_never_prints(synth_songs, synth_index, capsys, stage):
    recognise(excerpt(synth_songs[1], 5.0, 5.0), synth_index, stage=stage)
    assert capsys.readouterr().out == ""
