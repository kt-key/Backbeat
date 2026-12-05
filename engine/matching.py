"""Offset scoring (Shazam paper, Wang 2003; abracadabra's recognise.py), for all songs at once.

If a query really is a piece of song X, every true hash match has (almost) the same time offset
    offset = song_time - query_time
(the place in the song where the query starts). Random collisions spread over many offsets.
A song's score is the largest number of its pairs whose offsets fit inside one window of HIST_BIN_S seconds.

abracadabra counts pairs in fixed histogram bins instead. When the true offset lies near a bin edge (for example
a clip cut at exactly 30.0 s), its matches split over two bins and the score halves. A sliding window has no
edges (ADR-7, amended). Query frames must already be on the song's time scale (Stage 1 resamples the audio,
Stage 2 warps the peaks).
"""
from typing import NamedTuple

import numpy as np

from . import settings as S
from .index import Index, Pairs, lookup


class Match(NamedTuple):
    """One set of query hashes matched against the whole index."""
    pairs: Pairs              # every (query hash, index hash) pair with equal value
    offsets: np.ndarray       # float64 offset of each pair in seconds (song time - query time)
    song_ids: np.ndarray      # int64 songs with at least one pair, ascending
    scores: np.ndarray        # int64 best window count of each of those songs
    window_starts: np.ndarray # float64 where that song's best window starts (seconds)


def pair_offsets(pairs: Pairs) -> np.ndarray:
    """Offset of each pair in seconds."""
    frames = pairs.song_frames - np.asarray(pairs.query_frames, dtype=np.float64)
    return frames * S.S_PER_FRAME


def window_scores(song_ids: np.ndarray, offsets: np.ndarray, width: float):
    """For every song: the most pairs whose offsets lie in one window [start, start + width).
    Returns (songs ascending, scores, window starts). The best window always starts at a pair's offset,
    so it is enough to try a window starting at every pair. Ties: the earliest window wins."""
    if len(song_ids) == 0:
        empty = np.zeros(0, dtype=np.int64)
        return empty, empty, np.zeros(0)
    songs = song_ids.astype(np.int64)
    # one sorted line of numbers: each song gets its own stretch, separated by more than a window
    shifted = offsets - offsets.min()
    stretch = shifted.max() + 2 * width + 1.0
    by_song = np.lexsort((shifted, songs))                     # sort by song, then offset
    key = songs[by_song] * stretch + shifted[by_song]          # ascending
    counts = np.searchsorted(key, key + width, side="left") - np.arange(len(key))   # pairs in each window
    # sort by song, then count descending (stable: earliest window first): first row per song is its best
    order = np.lexsort((-counts, songs[by_song]))
    uniq, first = np.unique(songs[by_song][order], return_index=True)
    best = order[first]
    return uniq, counts[best].astype(np.int64), offsets[by_song][best]


def match_hashes(index: Index, hashes: np.ndarray, query_frames: np.ndarray) -> Match:
    """Look up the query hashes and score every song that shares at least one hash with the query."""
    pairs = lookup(index, hashes, query_frames)
    offsets = pair_offsets(pairs)
    songs, scores, starts = window_scores(pairs.song_ids, offsets, S.HIST_BIN_S)
    return Match(pairs, offsets, songs, scores, starts)


def best_song(match: Match):
    """(song_id, score) of the highest-scoring song; (None, 0) when nothing matched.
    Ties: the lower song id (np.argmax takes the first)."""
    if len(match.scores) == 0:
        return None, 0
    i = int(np.argmax(match.scores))
    return int(match.song_ids[i]), int(match.scores[i])


def best_other_score(match: Match, song_id) -> int:
    """Best score of any song other than song_id (0 if there is none)."""
    others = match.scores[match.song_ids != song_id] if song_id is not None else match.scores
    return int(others.max()) if len(others) else 0


def song_pair_count(match: Match, song_id) -> int:
    """How many pairs (at any offset) belong to song_id: a tie-breaker between candidate speeds."""
    return int(np.count_nonzero(match.pairs.song_ids == song_id)) if song_id is not None else 0


def inlier_mask(match: Match, song_id) -> np.ndarray:
    """Pairs of song_id inside its best offset window: the 'true' matches."""
    where = np.nonzero(match.song_ids == song_id)[0] if song_id is not None else []
    if len(where) == 0:
        return np.zeros(len(match.offsets), dtype=bool)
    start = match.window_starts[where[0]]
    return ((match.pairs.song_ids == song_id) & (match.offsets >= start)
            & (match.offsets < start + S.HIST_BIN_S))
