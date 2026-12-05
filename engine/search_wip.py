"""recognise(): clip audio -> RecognitionResult, stages 0-3 (CONTRACT.md §2, DESIGN.md §4-6).

Every stage produces one Candidate per speed it tries; a Candidate is "the clip's hashes, put on the
song's scale for that speed, matched against the index". Then the same code picks the winner and fills
the result, so all stages report the same way.

    stage 0: one candidate, speed 1.0, the clip as it is
    stage 1: for each speed s, resample the clip back to the song's speed (change_speed(clip, 1/s)) and
             fingerprint it again
    stage 2: fingerprint the clip once; for each speed s, warp the peaks (bin / s, frame * s) and re-hash
    stage 3: stage 2, then fit a line through the winner's matched points; its slope is the speed.
             Re-match once at that speed with the stage 1 method.

recognise() never starts processes and never prints (ADR-6).
"""
import time
from typing import NamedTuple

import numpy as np

from . import settings as S
from .fingerprint import find_peaks, hash_peaks, peaks_to_hz_s, spectrogram
from .matching import (Match, best_other_score, best_song, inlier_mask, match_hashes,
                       song_pair_count)
from .types import RecognitionResult


class Candidate(NamedTuple):
    """The clip matched against the index at one candidate speed."""
    speed: float              # assumed clip speed
    match: Match              # pairs; their query frames are on the song's time scale
    hashes_peak_ids: tuple    # (anchor peak, target peak) of each query hash, as indices into peaks_hz_s
    peaks_hz_s: np.ndarray    # (m, 2) peaks of this fingerprint in the CLIP's axes: (Hz, s)
    song_id: object           # best song at this speed (None if nothing matched)
    score: int                # its score


def make_candidate(index, peaks, peak_ids, peaks_hz_s, speed) -> Candidate:
    """Hash `peaks` (already on the song's scale), match, and remember how to trace pairs back to
    the clip's peaks. peak_ids[i] = row of peaks_hz_s that peaks[i] came from."""
    h = hash_peaks(peaks)
    match = match_hashes(index, h.hashes, h.anchor_frames)
    song_id, score = best_song(match)
    trace = (peak_ids[h.anchor_idx], peak_ids[h.target_idx])
    return Candidate(float(speed), match, trace, peaks_hz_s, song_id, score)


# ---- Stage 0 ---------------------------------------------------------------------------------

def clip_peaks(audio):
    """The clip's own peaks (integer grid) and the same peaks in (Hz, s)."""
    peaks = find_peaks(spectrogram(audio))
    return peaks, peaks_to_hz_s(peaks)


def stage0_candidates(audio, index):
    """Plain Shazam: the clip is assumed to play at speed 1.0."""
    peaks, hz_s = clip_peaks(audio)
    return [make_candidate(index, peaks, np.arange(len(peaks)), hz_s, 1.0)]


# ---- Choosing the winner and filling the result ----------------------------------------------

def pick_winner(candidates) -> Candidate:
    """Highest score wins. Ties: the speed whose winning song matched more hashes in total, then the
    speed closest to 1.0 (so a clip with no matches at all reports 1.0 if it was tried)."""
    def key(c):
        return (c.score, song_pair_count(c.match, c.song_id), -abs(c.speed - 1.0))
    return max(candidates, key=key)


def runner_up(candidates, song_id) -> int:
    """Best score of any song other than the winner, over every speed tried."""
    return max((best_other_score(c.match, song_id) for c in candidates), default=0)


def matched_arrays(c: Candidate, song_id):
    """matched_points (clip_t, song_t) and matched_query_peaks (Hz, s) of the winner's inlier pairs.
    Query frames are on the song's scale; dividing by the speed gives the clip's own time axis."""
    if song_id is None:
        return np.zeros((0, 2)), np.zeros((0, 2))
    inl = inlier_mask(c.match, song_id)
    pairs = c.match.pairs
    clip_t = np.asarray(pairs.query_frames[inl], dtype=np.float64) * S.S_PER_FRAME / c.speed
    song_t = pairs.song_frames[inl].astype(np.float64) * S.S_PER_FRAME
    q = pairs.query_idx[inl]
    peak_rows = np.unique(np.concatenate([c.hashes_peak_ids[0][q], c.hashes_peak_ids[1][q]]))
    return np.stack([clip_t, song_t], axis=1), c.peaks_hz_s[peak_rows].reshape(-1, 2)


def speed_curve(candidates):
    """[(speed, best score of any song at that speed)], sorted by speed."""
    return sorted((float(c.speed), int(c.score)) for c in candidates)


def build_result(winner, score, runner, stage, n_candidates, curve, t0) -> RecognitionResult:
    """Apply the decision rule (MIN_SCORE, MIN_CONFIDENCE) and fill every field with plain types."""
    confidence = (score - runner) / score if score > 0 else 0.0
    song_id = winner.song_id
    if score < S.MIN_SCORE or confidence < S.MIN_CONFIDENCE:
        song_id = None
    points, matched_peaks = matched_arrays(winner, song_id)
    return RecognitionResult(
        song_id=None if song_id is None else int(song_id),
        speed=float(winner.speed),
        score=int(score),
        runner_up_score=int(runner),
        confidence=float(min(max(confidence, 0.0), 1.0)),
        stage=int(stage),
        n_candidates=int(n_candidates),
        elapsed_s=float(time.perf_counter() - t0),
        speed_scores=curve,
        matched_points=points,
        query_peaks=winner.peaks_hz_s.reshape(-1, 2),
        matched_query_peaks=matched_peaks,
    )


# ---- Public entry point ------------------------------------------------------------------------

def recognise(audio, index, stage: int = 3, speeds=None) -> RecognitionResult:
    """Identify the song in `audio` (mono float32 at config.SAMPLE_RATE) and its playback speed."""
    t0 = time.perf_counter()
    audio = np.asarray(audio, dtype=np.float32)
    if stage != 0:
        raise NotImplementedError(f"stage {stage} not implemented yet")
    candidates = stage0_candidates(audio, index)
    winner = pick_winner(candidates)
    return build_result(winner, winner.score, runner_up(candidates, winner.song_id), stage,
                        len(candidates), speed_curve(candidates), t0)
