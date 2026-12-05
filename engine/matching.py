"""Offset-histogram scoring (Shazam paper, Wang 2003; abracadabra's recognise.py), for all songs at once.

If a query really is a piece of song X, every true hash match has the same time offset
    offset = song_time - query_time
(the place in the song where the query starts). Random collisions spread over many offsets.
So for each song we count pairs per offset bin; the song's score is its fullest bin (ADR-7).

Query frames must already be on the song's time scale (Stage 1 resamples the audio, Stage 2 warps the peaks).
"""
from typing import NamedTuple

import numpy as np

from . import settings as S
from .index import Index, Pairs, lookup


class Match(NamedTuple):
    """One set of query hashes matched against the whole index."""
    pairs: Pairs              # every (query hash, index hash) pair with equal value
    offset_bins: np.ndarray   # int64 offset bin of each pair
    song_ids: np.ndarray      # int64 songs with at least one pair, ascending
    scores: np.ndarray        # int64 best bin count of each of those songs
    best_bins: np.ndarray     # int64 the bin that gave that count


def offset_bins(pairs: Pairs) -> np.ndarray:
    """Offset of each pair in seconds, put into HIST_BIN_S-wide bins with floor (not int(), which
    rounds negative offsets toward zero and shifts the bin edges: abracadabra's bug, ADR-7)."""
    offset_s = (pairs.song_frames - np.asarray(pairs.query_frames, dtype=np.float64)) * S.S_PER_FRAME
    return np.floor(offset_s / S.HIST_BIN_S).astype(np.int64)


def histogram_scores(song_ids: np.ndarray, bins: np.ndarray):
    """Count pairs per (song, bin) and keep each song's fullest bin.
    Returns (songs, scores, best_bins), songs ascending. Ties: the lowest bin wins."""
    if len(song_ids) == 0:
        empty = np.zeros(0, dtype=np.int64)
        return empty, empty, empty
    pairs = np.stack([song_ids.astype(np.int64), bins], axis=1)
    cells, counts = np.unique(pairs, axis=0, return_counts=True)      # rows sorted by (song, bin)
    # sort by song, then count descending: the first row of each song is its fullest bin
    order = np.lexsort((-counts, cells[:, 0]))
    cells, counts = cells[order], counts[order]
    songs, first = np.unique(cells[:, 0], return_index=True)
    return songs, counts[first].astype(np.int64), cells[first, 1]


def match_hashes(index: Index, hashes: np.ndarray, query_frames: np.ndarray) -> Match:
    """Look up the query hashes and score every song that shares at least one hash with the query."""
    pairs = lookup(index, hashes, query_frames)
    bins = offset_bins(pairs)
    songs, scores, best = histogram_scores(pairs.song_ids, bins)
    return Match(pairs, bins, songs, scores, best)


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
    """How many pairs (in any bin) belong to song_id: a tie-breaker between candidate speeds."""
    return int(np.count_nonzero(match.pairs.song_ids == song_id)) if song_id is not None else 0


def inlier_mask(match: Match, song_id) -> np.ndarray:
    """Pairs of song_id that fall in its winning offset bin: the 'true' matches."""
    mask = np.zeros(len(match.offset_bins), dtype=bool)
    where = np.nonzero(match.song_ids == song_id)[0]
    if song_id is None or len(where) == 0:
        return mask
    return (match.pairs.song_ids == song_id) & (match.offset_bins == match.best_bins[where[0]])
