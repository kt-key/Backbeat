"""Engine tuning knobs (owned by Person A).

Values in the first block come from abracadabra's settings.py. Everything below them is derived
from those values so that the rest of the engine can work on the integer spectrogram grid
(frequency bins and frames) instead of Hz and seconds. See engine/docs/DESIGN.md, "Grid".

If you change any value that affects fingerprints, the index must be rebuilt; load_index()
checks this automatically (see fingerprint_settings()).
"""
import math

import config

# ---- Knobs from abracadabra (engine/TASKS.md) ---------------------------------------------
FFT_WINDOW_SIZE = 0.2     # seconds of audio per spectrogram column
PEAK_BOX_SIZE = 30        # a peak must be the maximum of a 30 x 30 (bins x frames) box
POINT_EFFICIENCY = 0.8    # fraction of the theoretical peak count to keep
TARGET_START = 0.05       # target zone starts this many seconds after the anchor
TARGET_T = 1.8            # target zone width, seconds
TARGET_F = 4000           # target zone height, Hz (centred on the anchor's frequency)
HIST_BIN_S = 0.5          # offset histogram bin width, seconds

# ---- Decision thresholds (ADR-18; provisional, from leave-one-out on 4 songs) ---------------
# Retune with `python -m engine.tools.tune` when the 30-50 song list and B's holdout clips exist.
MIN_SCORE = 10            # below this best-window count the answer is "no match"
MIN_CONFIDENCE = 0.5      # below this confidence, (score - runner_up) / score, the answer is "no match"

# ---- Hash quantisation (ADR-16, replaces ADR-11's linear 20 Hz cells) -----------------------
# A clip whose speed falls between two grid speeds is up to 0.5% off the nearest grid speed, which moves
# every frequency by up to 0.5%: 1 Hz at 200 Hz but 40 Hz at 8 kHz (real songs: median peak 5 kHz).
# So the anchor frequency goes into LOG cells (same tolerance at every frequency), and the target is stored
# as the ratio f2 / f1, which a speed change does not alter at all.
HASH_F1_STEP = 0.02       # anchor frequency cells are 2% wide (log scale)
HASH_RATIO_STEP = 0.003   # target / anchor frequency ratio cells are 0.3% wide (log scale); 12 bits allow >= 0.003
HASH_DT_QUANT = 1         # frames per hash cell for the anchor-target gap

# ---- Stage 3 refinement (ADR-17) -----------------------------------------------------------
REFINE_RANGE = 0.012      # search speeds within +-0.012 of the Stage 2 speed (a bit more than a grid step)...
REFINE_STEP = 0.001       # ...in steps of 0.001 (25 cheap peak warps)

# ---- Index -------------------------------------------------------------------------------
INDEX_FORMAT_VERSION = 1  # bump when the Index layout changes
BUILD_WORKERS = None      # processes for build_index; None = number of CPUs, 1 = no pool

# ---- Derived grid constants (do not edit; change the knobs above) -------------------------
SAMPLE_RATE = config.SAMPLE_RATE
NPERSEG = int(SAMPLE_RATE * FFT_WINDOW_SIZE)      # 4410 samples per FFT window
NOVERLAP = NPERSEG // 8                           # scipy.signal.spectrogram's default, as abracadabra
HOP = NPERSEG - NOVERLAP                          # 3859 samples between frames
HZ_PER_BIN = SAMPLE_RATE / NPERSEG                # 5.0 Hz per frequency bin
S_PER_FRAME = HOP / SAMPLE_RATE                   # ~0.175 s per frame

# Target zone in grid units: a target is paired with an anchor when
#   TARGET_DT_MIN <= target.frame - anchor.frame <= TARGET_DT_MAX  and
#   |target.bin - anchor.bin| <= TARGET_DF_MAX
TARGET_DT_MIN = max(1, math.ceil(TARGET_START / S_PER_FRAME))            # 1 frame
TARGET_DT_MAX = math.floor((TARGET_START + TARGET_T) / S_PER_FRAME)      # 10 frames
TARGET_DF_MAX = int(round(TARGET_F / 2 / HZ_PER_BIN))                    # 400 bins


def fingerprint_settings() -> dict:
    """Every value that changes the fingerprints. Stored inside index.pkl so that an index built
    with different settings is detected instead of silently giving bad matches."""
    return {
        "format_version": INDEX_FORMAT_VERSION,
        "sample_rate": SAMPLE_RATE,
        "nperseg": NPERSEG,
        "noverlap": NOVERLAP,
        "peak_box_size": PEAK_BOX_SIZE,
        "point_efficiency": POINT_EFFICIENCY,
        "target_dt": (TARGET_DT_MIN, TARGET_DT_MAX),
        "target_df_max": TARGET_DF_MAX,
        "hash_quant": ("log f1 + log ratio", HASH_F1_STEP, HASH_RATIO_STEP, HASH_DT_QUANT),
    }
