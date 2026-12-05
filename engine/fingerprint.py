"""Audio -> spectrogram -> peaks -> hashes.

Adapted from abracadabra's fingerprint.py (MIT, Cameron MacLeod; see engine/LICENSE-abracadabra.md).
Differences from abracadabra:
  * Peaks are kept as INTEGER grid positions (freq_bin, frame) so Stage 2 can warp them and snap back
    to the same grid the songs were indexed on (ADR-1).
  * The hash uses the real anchor->target time gap. abracadabra hashed p2[1]-p2[1], which is always 0
    (bug fix 1, ADR-2). Frequencies are stored speed-tolerantly: log anchor cell + f2/f1 ratio (ADR-16).
  * Digital silence does not produce peaks (ADR-7), and the target-zone search is vectorised with numpy.
"""
from typing import NamedTuple

import numpy as np
from scipy.ndimage import maximum_filter
from scipy.signal import spectrogram as scipy_spectrogram

from . import settings as S

N_BINS = S.NPERSEG // 2 + 1          # frequency bins in one spectrogram column (0 Hz .. Nyquist)


class Hashes(NamedTuple):
    """All hashes of one set of peaks. Arrays of equal length, one entry per (anchor, target) pair."""
    hashes: np.ndarray         # int64 hash values
    anchor_frames: np.ndarray  # int64 frame of the anchor peak (the hash's time)
    anchor_idx: np.ndarray     # int64 index of the anchor peak in the peaks array
    target_idx: np.ndarray     # int64 index of the target peak in the peaks array


# ---- Spectrogram and peaks ---------------------------------------------------------------

def spectrogram(audio: np.ndarray) -> np.ndarray:
    """Power spectrogram, shape (N_BINS, n_frames). Column k starts at sample k * HOP."""
    if len(audio) < S.NPERSEG:           # too short for a single FFT window
        return np.zeros((N_BINS, 0), dtype=np.float32)
    _, _, sxx = scipy_spectrogram(audio, S.SAMPLE_RATE, nperseg=S.NPERSEG, noverlap=S.NOVERLAP)
    return sxx


def find_peaks(sxx: np.ndarray) -> np.ndarray:
    """Local maxima of the spectrogram, as an int64 array of shape (n, 2): columns (freq_bin, frame),
    sorted by frame. Same rule as abracadabra: a peak is the maximum of a PEAK_BOX_SIZE square, and we
    keep the strongest (area / PEAK_BOX_SIZE^2) * POINT_EFFICIENCY of them."""
    if sxx.size == 0:
        return np.zeros((0, 2), dtype=np.int64)
    box_max = maximum_filter(sxx, size=S.PEAK_BOX_SIZE, mode="constant", cval=0.0)
    is_peak = (sxx == box_max) & (sxx > 0)       # "> 0": silence is all zeros, every pixel would "peak"
    bins, frames = np.nonzero(is_peak)

    # keep the strongest peaks, as many as would fit on a grid with PEAK_BOX_SIZE spacing
    n_keep = int(sxx.size / S.PEAK_BOX_SIZE ** 2 * S.POINT_EFFICIENCY)
    strongest = np.argsort(-sxx[bins, frames], kind="stable")[:n_keep]
    peaks = np.stack([bins[strongest], frames[strongest]], axis=1).astype(np.int64)
    return sort_by_frame(peaks)


def sort_by_frame(peaks: np.ndarray) -> np.ndarray:
    """Sort peaks by frame (then bin). hash_peaks needs this order."""
    order = np.lexsort((peaks[:, 0], peaks[:, 1]))
    return peaks[order]


# ---- Hashing -------------------------------------------------------------------------------

def expand_ranges(lo: np.ndarray, hi: np.ndarray):
    """For ranges [lo[i], hi[i]) return (owner, position): one entry per element of every range.
    Example: lo=[0, 5], hi=[2, 6] -> owner=[0, 0, 1], position=[0, 1, 5].
    A vectorised replacement for `for i: for p in range(lo[i], hi[i])`."""
    counts = hi - lo
    owner = np.repeat(np.arange(len(lo)), counts)
    start_of_each = np.repeat(np.cumsum(counts) - counts, counts)   # where each range starts in the output
    position = np.arange(counts.sum()) - start_of_each + np.repeat(lo, counts)
    return owner, position


RATIO_OFFSET = 2048   # ratio cells are negative when the target is below the anchor; shift them to >= 0


def pack_hash(f1: np.ndarray, f2: np.ndarray, dt: np.ndarray) -> np.ndarray:
    """One int64 per (anchor frequency, target/anchor frequency ratio, gap in frames). ADR-16.
    A speed estimate that is off by up to half a grid step (0.5%) must still give the same hash:
      * anchor frequency: log cells HASH_F1_STEP (2%) wide, so a 0.5% error is a quarter of a cell at
        ANY frequency (linear 20 Hz cells were too narrow above ~2 kHz, where most peaks of real songs are);
      * f2 / f1: a speed change multiplies both frequencies by the same factor, so the ratio does not
        depend on speed at all and can use much finer cells (HASH_RATIO_STEP, 0.3%).
    Bits: anchor cell < 4096 (12), ratio cell + RATIO_OFFSET in [0, 4096) (12), gap < 256 (8).
    Inputs are frequency bins and may be floats (warped peaks)."""
    f1 = np.maximum(np.asarray(f1, dtype=np.float64), 1.0)     # bin 0 (DC) would give log(0)
    f2 = np.maximum(np.asarray(f2, dtype=np.float64), 1.0)
    anchor_cell = np.floor(np.log(f1) / np.log1p(S.HASH_F1_STEP)).astype(np.int64)
    ratio_cell = np.floor(np.log(f2 / f1) / np.log1p(S.HASH_RATIO_STEP)).astype(np.int64) + RATIO_OFFSET
    dt = (np.asarray(dt) // S.HASH_DT_QUANT).astype(np.int64)
    return (anchor_cell << 20) | (ratio_cell << 8) | dt


def hash_peaks(peaks: np.ndarray) -> Hashes:
    """Pair every anchor peak with every target peak in its target zone (Shazam paper, Wang 2003):
    TARGET_DT_MIN..TARGET_DT_MAX frames later and at most TARGET_DF_MAX bins away.
    `peaks` is (n, 2) = (freq_bin, frame), sorted by frame. Integers for real spectrogram peaks,
    floats for warped peaks (Stage 2): positions are rounded only here, once."""
    bins, frames = peaks[:, 0], peaks[:, 1]
    # candidate targets of anchor i are peaks[lo[i]:hi[i]] (time window, half a frame of slack for floats)
    lo = np.searchsorted(frames, frames + S.TARGET_DT_MIN - 0.5, side="left")
    hi = np.searchsorted(frames, frames + S.TARGET_DT_MAX + 0.5, side="right")
    anchor, target = expand_ranges(lo, hi)

    dt = np.floor(frames[target] - frames[anchor] + 0.5).astype(np.int64)   # bug fix 1: the real gap
    in_zone = ((dt >= S.TARGET_DT_MIN) & (dt <= S.TARGET_DT_MAX)
               & (np.abs(bins[target] - bins[anchor]) <= S.TARGET_DF_MAX))
    anchor, target, dt = anchor[in_zone], target[in_zone], dt[in_zone]
    return Hashes(
        hashes=pack_hash(bins[anchor], bins[target], dt),
        anchor_frames=frames[anchor],
        anchor_idx=anchor,
        target_idx=target,
    )


def fingerprint(audio: np.ndarray):
    """audio -> (peaks, Hashes). The whole pipeline for one clip or song."""
    peaks = find_peaks(spectrogram(audio))
    return peaks, hash_peaks(peaks)


# ---- Stage 2: warping peaks to another speed ------------------------------------------------

def warp_peaks(peaks: np.ndarray, speed: float):
    """Move clip peaks onto the song's scale, assuming the clip plays `speed` times faster:
    song bin = clip bin / speed, song frame = clip frame * speed.
    The result is float and NOT rounded: hash_peaks rounds once. Rounding here as well would add a
    second rounding error and lose many more hashes (measured in engine/docs/EXPERIMENTS.md).
    Returns (warped_peaks, kept): warped peaks still below Nyquist, and their indices in `peaks`,
    so matched peaks can be traced back to the original clip."""
    bins = peaks[:, 0] / speed
    frames = peaks[:, 1] * speed
    kept = np.nonzero(bins < N_BINS)[0]
    # multiplying a sorted sequence by a positive number keeps it sorted by frame
    return np.stack([bins[kept], frames[kept]], axis=1), kept


# ---- Unit conversions (only used when filling RecognitionResult) ----------------------------

def frames_to_seconds(frames) -> np.ndarray:
    return np.asarray(frames, dtype=np.float64) * S.S_PER_FRAME


def peaks_to_hz_s(peaks: np.ndarray) -> np.ndarray:
    """(freq_bin, frame) int peaks -> float array (n, 2) with columns (freq_hz, time_s)."""
    if len(peaks) == 0:
        return np.zeros((0, 2))
    return np.stack([peaks[:, 0] * S.HZ_PER_BIN, frames_to_seconds(peaks[:, 1])], axis=1)
