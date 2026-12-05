"""Stand-in engine with the exact contract signatures and FAKE results.

Lets eval/ and app/ run end to end before the real engine exists.
Used automatically while engine/search.py does not exist, or when RS_USE_STUB=1.
Results are deterministic for a given clip so tests are stable. They are NOT real.
"""
import time

import numpy as np

import config
from common.songs import load_songs
from .types import RecognitionResult


def build_index(songs_csv=None, out_path=None) -> None:
    print("[stub engine] build_index does nothing; real engine not available yet.")


def load_index(path=None):
    try:
        return {"stub": True, "song_ids": sorted(load_songs().keys())}
    except FileNotFoundError:
        return {"stub": True, "song_ids": [1]}


def recognise(audio, index, stage: int = 3, speeds=None) -> RecognitionResult:
    t0 = time.perf_counter()
    audio = np.asarray(audio, dtype=np.float32)
    seed = int(abs(float(np.sum(audio[::997]))) * 1000) % (2**32) if len(audio) else 0
    rng = np.random.default_rng(seed)
    ids = index.get("song_ids") or [1]
    song_id = int(ids[seed % len(ids)])

    grid = [1.0] if stage == 0 else list(speeds or config.SPEED_GRID)
    true = float(rng.choice(grid))
    speed = true if stage < 3 else round(true + rng.uniform(-0.004, 0.004), 4)
    score = int(rng.integers(25, 80))
    runner = int(rng.integers(3, 12))
    speed_scores = [(float(s), int(score * np.exp(-((s - true) / 0.01) ** 2) + rng.integers(0, runner + 1)))
                    for s in grid]

    dur = len(audio) / config.SAMPLE_RATE
    qt = np.sort(rng.uniform(0, max(dur, 0.1), score))
    start = float(rng.uniform(10, 120))
    matched_points = np.stack([qt, speed * qt + start + rng.normal(0, 0.05, score)], axis=1)
    peaks = np.stack([rng.uniform(100, 4000, 150), rng.uniform(0, max(dur, 0.1), 150)], axis=1)

    return RecognitionResult(
        song_id=song_id, speed=speed, score=score, runner_up_score=runner,
        confidence=round((score - runner) / score, 3), stage=stage,
        n_candidates=len(grid), elapsed_s=time.perf_counter() - t0,
        speed_scores=speed_scores, matched_points=matched_points,
        query_peaks=peaks, matched_query_peaks=peaks[: min(score, 150)],
    )
