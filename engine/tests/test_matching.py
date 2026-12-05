"""Unit tests for engine/matching.py (offset-histogram scoring)."""
import numpy as np

from common.audio import excerpt
from engine import settings as S
from engine.fingerprint import fingerprint
from engine.index import Index, Pairs
from engine.matching import (best_other_score, best_song, histogram_scores, inlier_mask, match_hashes,
                             offset_bins)


def frames(seconds):
    return np.asarray(seconds) / S.S_PER_FRAME


def test_offset_bins_use_floor_for_negative_offsets():
    """abracadabra's int() would put -0.3 s and +0.3 s in the same bin 0."""
    pairs = Pairs(np.array([1, 1]), frames([0.0, 0.3]), frames([0.3, 0.0]), np.array([0, 1]))
    assert offset_bins(pairs).tolist() == [-1, 0]


def test_histogram_scores_takes_fullest_bin_per_song():
    songs = np.array([1, 1, 1, 2, 2, 1, 2])
    bins = np.array([5, 5, 7, 3, 3, 7, 9])
    s, scores, best = histogram_scores(songs, bins)
    assert s.tolist() == [1, 2]
    assert scores.tolist() == [2, 2]
    assert best.tolist() == [5, 3]          # song 1: bins 5 and 7 tie at 2 -> lowest bin
    assert [a.tolist() for a in histogram_scores(np.zeros(0, int), np.zeros(0, int))] == [[], [], []]


def test_true_offset_beats_more_scattered_pairs():
    """Song 2 has more pairs in total, but song 1's pairs line up at one offset: song 1 wins."""
    tiny = Index(hashes=[1, 2, 3, 4, 4, 5, 5, 6, 6], song_frames=[10, 11, 12, 40, 3, 90, 7, 60, 1],
                 song_ids=[1, 1, 1, 2, 2, 2, 2, 2, 2], indexed_song_ids=[1, 2])
    m = match_hashes(tiny, np.array([1, 2, 3, 4, 5, 6]), np.array([0, 1, 2, 3, 4, 5]))
    assert best_song(m) == (1, 3)
    assert best_other_score(m, 1) == 1
    inl = inlier_mask(m, 1)
    assert inl.sum() == 3 and set(m.pairs.song_ids[inl].tolist()) == {1}


def test_excerpt_scores_far_above_other_songs(synth_songs, synth_index):
    _, h = fingerprint(excerpt(synth_songs[3], 15.0, 10.0))
    m = match_hashes(synth_index, h.hashes, h.anchor_frames)
    song, score = best_song(m)
    assert song == 3
    assert score > 5 * max(best_other_score(m, 3), 1)


def test_nothing_matched():
    m = match_hashes(Index.empty(), np.array([1, 2], dtype=np.int64), np.array([0, 1]))
    assert best_song(m) == (None, 0)
    assert best_other_score(m, None) == 0
    assert len(m.pairs.song_ids) == 0 and not inlier_mask(m, None).any()
