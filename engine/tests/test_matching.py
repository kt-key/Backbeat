"""Unit tests for engine/matching.py (offset-histogram scoring)."""
import numpy as np

from common.audio import excerpt
from engine import settings as S
from engine.fingerprint import fingerprint
from engine.index import Index, Pairs
from engine.matching import (best_other_score, best_song, inlier_mask, match_hashes, pair_offsets,
                             window_scores)


def frames(seconds):
    return np.asarray(seconds) / S.S_PER_FRAME


def test_pair_offsets_in_seconds():
    pairs = Pairs(np.array([1, 1]), frames([0.0, 0.3]), frames([0.3, 0.0]), np.array([0, 1]))
    assert np.allclose(pair_offsets(pairs), [-0.3, 0.3])


def test_window_scores_best_window_per_song():
    songs = np.array([1, 1, 1, 1, 2, 2, 2])
    offsets = np.array([5.0, 5.2, 5.4, 9.0, 3.0, 3.1, 8.0])
    s, scores, starts = window_scores(songs, offsets, 0.5)
    assert s.tolist() == [1, 2]
    assert scores.tolist() == [3, 2]
    assert np.allclose(starts, [5.0, 3.0])
    assert [len(a) for a in window_scores(np.zeros(0, int), np.zeros(0), 0.5)] == [0, 0, 0]


def test_window_does_not_split_at_bin_edges():
    """Matches at 29.9 s and 30.1 s are one cluster. Fixed 0.5 s bins split them 2 + 2 (the old bug)."""
    s, scores, _ = window_scores(np.array([1, 1, 1, 1]), np.array([29.9, 29.95, 30.05, 30.1]), 0.5)
    assert scores.tolist() == [4]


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
    assert inlier_mask(m, 3).sum() == score


def test_nothing_matched():
    m = match_hashes(Index.empty(), np.array([1, 2], dtype=np.int64), np.array([0, 1]))
    assert best_song(m) == (None, 0)
    assert best_other_score(m, None) == 0
    assert len(m.pairs.song_ids) == 0 and not inlier_mask(m, None).any()
