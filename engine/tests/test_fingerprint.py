"""Unit tests for engine/fingerprint.py. Synthetic audio only."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # repo root
sys.path.insert(0, str(Path(__file__).resolve().parent))       # for synth

from common.audio import change_speed, excerpt  # noqa: E402
from engine import settings as S  # noqa: E402
from engine.fingerprint import (N_BINS, expand_ranges, fingerprint, hash_peaks,  # noqa: E402
                                pack_hash, peaks_to_hz_s, warp_peaks)
from synth import synth_song  # noqa: E402


def test_expand_ranges():
    owner, pos = expand_ranges(np.array([0, 5, 3]), np.array([2, 6, 3]))
    assert owner.tolist() == [0, 0, 1]
    assert pos.tolist() == [0, 1, 5]


def test_peaks_are_ints_on_the_grid_and_sorted():
    peaks, _ = fingerprint(synth_song(1, seconds=10))
    assert peaks.dtype == np.int64 and peaks.shape[1] == 2 and len(peaks) > 20
    assert peaks[:, 0].min() >= 0 and peaks[:, 0].max() < N_BINS
    assert np.all(np.diff(peaks[:, 1]) >= 0)


def test_silence_and_short_audio_give_no_peaks():
    for audio in (np.zeros(10 * S.SAMPLE_RATE, np.float32), np.zeros(100, np.float32)):
        peaks, h = fingerprint(audio)
        assert peaks.shape == (0, 2) and len(h.hashes) == 0


def test_hashes_deterministic_and_gap_in_target_zone():
    audio = synth_song(2, seconds=10)
    p1, h1 = fingerprint(audio)
    _, h2 = fingerprint(audio.copy())
    assert np.array_equal(h1.hashes, h2.hashes)
    dt = p1[h1.target_idx, 1] - p1[h1.anchor_idx, 1]
    assert dt.min() >= S.TARGET_DT_MIN >= 1          # bug fix 1: gap is never 0
    assert dt.max() <= S.TARGET_DT_MAX
    assert np.all(np.abs(p1[h1.target_idx, 0] - p1[h1.anchor_idx, 0]) <= S.TARGET_DF_MAX)
    assert np.array_equal(h1.anchor_frames, p1[h1.anchor_idx, 1])


def test_warp_there_and_back():
    peaks, _ = fingerprint(synth_song(3, seconds=10))
    warped, kept = warp_peaks(peaks, 1.25)
    back, kept2 = warp_peaks(warped, 1 / 1.25)
    assert np.allclose(back, peaks[kept][kept2])        # warping is exact (no rounding)
    assert np.all(np.diff(warped[:, 1]) >= 0)          # still sorted for hash_peaks
    hash_peaks(warped)                                   # does not fail


def test_warped_clip_shares_hashes_with_song():
    """The idea behind Stage 2: peaks of a sped-up clip, warped back by the speed, give hashes the
    original audio also has. Only ~10% survive (the clip's spectrogram picks partly different peaks),
    which is enough to recognise, and ~100x more than without warping. See EXPERIMENTS.md."""
    song = synth_song(4, seconds=30)
    original = excerpt(song, 5.0, 12.5)
    _, h_orig = fingerprint(original)
    clip_peaks, h_clip = fingerprint(change_speed(original, 1.25))
    warped, _ = warp_peaks(clip_peaks, 1.25)
    shared_warped = np.isin(hash_peaks(warped).hashes, h_orig.hashes).mean()
    shared_unwarped = np.isin(h_clip.hashes, h_orig.hashes).mean()
    assert shared_warped > 0.05
    assert shared_warped > 10 * shared_unwarped


def test_peaks_to_hz_s():
    out = peaks_to_hz_s(np.array([[100, 10]]))
    assert np.allclose(out, [[100 * S.HZ_PER_BIN, 10 * S.S_PER_FRAME]])
    assert peaks_to_hz_s(np.zeros((0, 2), np.int64)).shape == (0, 2)


def test_hash_ratio_is_speed_invariant_and_anchor_tolerant():
    """ADR-16: scaling both frequencies keeps the ratio cell; a 0.3% error mostly keeps the anchor cell,
    at low AND high frequencies."""
    rng = np.random.default_rng(0)
    for lo, hi in ((40, 400), (800, 2000)):           # bins: 200-2000 Hz and 4-10 kHz
        f1 = rng.uniform(lo, hi, 2000)
        f2 = f1 + rng.uniform(-400, 400, 2000)
        f2 = np.clip(f2, 1, N_BINS - 1)
        dt = np.full(2000, 5)
        h, h_scaled = pack_hash(f1, f2, dt), pack_hash(f1 * 1.003, f2 * 1.003, dt)
        assert np.mean(((h >> 8) & 0xFFF) == ((h_scaled >> 8) & 0xFFF)) > 0.99    # ratio cell
        assert np.mean(h == h_scaled) > 0.8                                          # whole hash
    assert np.all(pack_hash(np.array([0.0, N_BINS - 1]), np.array([400.0, N_BINS - 401]), np.array([1, 10])) >= 0)
