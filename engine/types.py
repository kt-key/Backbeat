"""The engine's output type. FROZEN: change only with agreement of all three."""
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import numpy as np


@dataclass
class RecognitionResult:
    song_id: Optional[int]          # matched song (data/songs.csv id); None = no confident match
    speed: float                    # detected playback speed, config.py convention (1.0 for stage 0)
    score: int                      # best offset-histogram bin count for the winning (song, speed)
    runner_up_score: int            # best score of any OTHER song, across all speeds tried
    confidence: float               # 0-1, higher = surer. Defined in CONTRACT.md
    stage: int                      # which pipeline stage produced this (0-3)
    n_candidates: int               # number of speeds tried
    elapsed_s: float                # wall-clock time of recognise()
    # For the app's plots ------------------------------------------------------
    speed_scores: List[Tuple[float, int]] = field(default_factory=list)
    #   best score of ANY song at each candidate speed, sorted by speed
    matched_points: np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))
    #   shape (n, 2): columns (query_time_s, song_time_s) for the winning song.
    #   query_time_s is in the clip's OWN time axis (as uploaded, not speed-corrected),
    #   so these points lie on the line song_time = speed * query_time + start.
    query_peaks: np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))
    #   shape (m, 2): columns (freq_hz, time_s) of ALL peaks found in the clip (clip's own axes)
    matched_query_peaks: np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))
    #   shape (k, 2): subset of query_peaks (freq_hz, time_s) that took part in winning matches

    @property
    def matched(self) -> bool:
        return self.song_id is not None
