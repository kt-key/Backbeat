"""Matplotlib figure helpers for the Streamlit app.

Each function takes a RecognitionResult (and the clip audio for the spectrogram)
and returns a matplotlib Figure. The app shows it with st.pyplot and closes it.
All times are in seconds and all frequencies in Hz, as CONTRACT.md requires.
"""
import matplotlib
matplotlib.use("Agg")   # no GUI window: we only render to images for the web page
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import spectrogram

import config

HIGHLIGHT = "#d62728"   # red: detected speed, matched peaks, fitted line
MUTED = "#9e9e9e"       # grey: everything else
MAX_FREQ_HZ = 5000      # Shazam-style peaks live in the low/mid range; above this is mostly empty


def speed_curve(result):
    """Line chart of speed_scores: the best score of any song at each candidate speed.
    A sharp spike at one speed is what a confident detection looks like."""
    speeds = [s for s, _ in result.speed_scores]
    scores = [c for _, c in result.speed_scores]

    fig, ax = plt.subplots(figsize=(7, 3))
    ax.plot(speeds, scores, marker=".", color="#1f77b4")
    ax.axvline(result.speed, color=HIGHLIGHT, linestyle="--",
               label=f"detected {result.speed:.3f}x")
    ax.axvline(1.0, color=MUTED, linestyle=":", label="original 1.00x")
    ax.set_xlabel("candidate speed (x)")
    ax.set_ylabel("best match score")
    ax.legend(loc="upper right")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    return fig


def fit_line(points):
    """Least-squares line song_time = slope * clip_time + start through matched_points.
    Returns (slope, start), or None when there are too few points to fit."""
    if len(points) < 2:
        return None
    slope, start = np.polyfit(points[:, 0], points[:, 1], deg=1)
    return float(slope), float(start)


def match_scatter(result):
    """Scatter of matched_points (clip time vs song time) with the fitted line.
    The points of a true match lie on a straight line whose slope is the speed."""
    pts = result.matched_points
    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.scatter(pts[:, 0], pts[:, 1], s=12, color="#1f77b4", alpha=0.7, label="matched hashes")

    fit = fit_line(pts)
    if fit is not None:
        slope, start = fit
        x = np.array([pts[:, 0].min(), pts[:, 0].max()])
        ax.plot(x, slope * x + start, color=HIGHLIGHT,
                label=f"fit: slope {slope:.3f} = speed")
    ax.set_xlabel("time in clip (s)")
    ax.set_ylabel("time in original song (s)")
    ax.legend(loc="upper left")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    return fig


def spectrogram_with_peaks(audio, result):
    """Spectrogram of the clip with all detected peaks (grey) and the peaks
    that took part in the winning match (red) drawn on top."""
    freqs, times, power = spectrogram(audio, fs=config.SAMPLE_RATE, nperseg=2048, noverlap=1024)
    keep = freqs <= MAX_FREQ_HZ
    power_db = 10 * np.log10(power[keep] + 1e-10)   # decibels; +1e-10 avoids log(0)

    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.pcolormesh(times, freqs[keep], power_db, shading="auto", cmap="Greys")

    peaks, matched = result.query_peaks, result.matched_query_peaks   # columns: (freq_hz, time_s)
    ax.scatter(peaks[:, 1], peaks[:, 0], s=10, facecolors="none", edgecolors="#4a90d9",
               label=f"all peaks ({len(peaks)})")
    ax.scatter(matched[:, 1], matched[:, 0], s=14, color=HIGHLIGHT,
               label=f"matched peaks ({len(matched)})")
    ax.set_ylim(0, MAX_FREQ_HZ)
    ax.set_xlabel("time in clip (s)")
    ax.set_ylabel("frequency (Hz)")
    ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    return fig
