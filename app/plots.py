"""Matplotlib figure helpers for the Streamlit app.

Each function takes a RecognitionResult (and the clip audio for the spectrogram)
and returns a matplotlib Figure. The app shows it with st.pyplot and closes it.
All times are in seconds and all frequencies in Hz, as CONTRACT.md requires.

Look (app/DESIGN.md): a dark graphite instrument panel, hairline grid, neutral data, and one cool
colour for what the engine found (detected speed, fitted line, matched peaks). Labels name the
lines directly instead of a legend box wherever there is room. The panel is dark in the light theme
too: Streamlit does not rerun the script when the theme is switched, so figures cannot follow it.
"""
import matplotlib
matplotlib.use("Agg")   # no GUI window: we only render to images for the web page
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap
from scipy.signal import spectrogram

import config
from app import theme

HIGHLIGHT = theme.COOL   # what the engine found: detected speed, matched peaks, fitted line
MUTED = theme.MUTED      # everything else
MAX_FREQ_HZ = 5000       # Shazam-style peaks live in the low/mid range; above this is mostly empty
FIG_WIDTH = 7.0          # inches; the page scales the image to its column (smaller = larger text)


def _use_theme() -> None:
    """Register the bundled fonts and set matplotlib's defaults to the app's look. Runs once on import."""
    for name in theme.FONT_FILES:
        path = theme.FONT_DIR / name
        if path.exists():   # without the font files matplotlib falls back to its own sans
            font_manager.fontManager.addfont(str(path))
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": [theme.FONT_TEXT, "DejaVu Sans"],
        "font.size": 10,
        "figure.dpi": 100, "savefig.dpi": 200,
        "figure.facecolor": theme.PAPER_2, "axes.facecolor": theme.PAPER_2,   # the dark panel
        "text.color": theme.INK_2, "axes.labelcolor": theme.MUTED,
        "axes.edgecolor": theme.RULE_2, "axes.linewidth": 1.0,
        "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
        "axes.grid": True, "axes.grid.axis": "y", "axes.axisbelow": True,
        "grid.color": theme.RULE, "grid.linewidth": 1.0, "grid.linestyle": "-",
        "xtick.color": theme.RULE_2, "ytick.color": theme.RULE_2,
        "xtick.labelcolor": theme.MUTED, "ytick.labelcolor": theme.MUTED,
        "xtick.labelsize": 9, "ytick.labelsize": 9,
        "ytick.left": False, "xtick.major.size": 4,
        "axes.labelpad": 8,
        "legend.frameon": False,
    })


_use_theme()


def _finish(fig, ax) -> None:
    """Tick numbers in the measuring face (they are measurements), then tighten the layout."""
    for label in ax.get_xticklabels() + ax.get_yticklabels():
        label.set_fontfamily([theme.FONT_MEASURED, "DejaVu Sans Mono"])
    fig.tight_layout()


def speed_curve(result):
    """Line chart of speed_scores: the best score of any song at each candidate speed.
    A sharp spike at one speed is what a confident detection looks like."""
    speeds = [s for s, _ in result.speed_scores]
    scores = [c for _, c in result.speed_scores]
    top = max(max(scores, default=0), 1)   # at least 1, so an all-zero curve still has a y-axis

    fig, ax = plt.subplots(figsize=(FIG_WIDTH, 2.8))
    ax.plot(speeds, scores, color=theme.INK_2, linewidth=1.5, solid_joinstyle="round")

    # Each label sits on the far side of its line from the other line, so the two never collide.
    detected_left = result.speed < 1.0

    # the original speed: a quiet reference line, labelled at the top
    ax.axvline(1.0, color=theme.RULE_2, linewidth=1.0)
    ax.annotate("original 1.00×", xy=(1.0, 1.0), xycoords=("data", "axes fraction"),
                xytext=(6 if detected_left else -6, -2), textcoords="offset points",
                ha="left" if detected_left else "right", va="top", fontsize=9, color=MUTED)

    # the detected speed: the one cool mark, with the score it reached
    ax.axvline(result.speed, color=HIGHLIGHT, linewidth=1.5)
    nearest = int(np.argmin([abs(s - result.speed) for s in speeds]))   # grid point closest to it
    peak = scores[nearest]
    ax.scatter([result.speed], [peak], s=36, color=HIGHLIGHT, zorder=3, linewidths=0)
    ax.annotate(f"detected {result.speed:.3f}×", xy=(result.speed, peak),
                xytext=(-10 if detected_left else 10, 0), textcoords="offset points",
                ha="right" if detected_left else "left", va="center", fontsize=10, color=theme.INK)

    ax.set_ylim(0, top * 1.12)
    ax.set_xlabel("candidate speed (×)")
    ax.set_ylabel("best match score")
    _finish(fig, ax)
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
    fig, ax = plt.subplots(figsize=(FIG_WIDTH, 3.0))
    ax.grid(True, axis="both")
    ax.scatter(pts[:, 0], pts[:, 1], s=14, color=theme.INK_2, alpha=0.55, linewidths=0,
               label=f"matched hashes ({len(pts)})")

    fit = fit_line(pts)
    if fit is not None:
        slope, start = fit
        x = np.array([pts[:, 0].min(), pts[:, 0].max()])
        ax.plot(x, slope * x + start, color=HIGHLIGHT, linewidth=2,
                label=f"fit: slope {slope:.3f} = speed")
    ax.set_xlabel("time in clip (s)")
    ax.set_ylabel("time in original song (s)")
    ax.legend(loc="upper left", fontsize=9, labelcolor=theme.INK_2, handlelength=1.6)
    _finish(fig, ax)
    return fig


# Spectrogram shading: from the deepest graphite to pale ink, so loud bins read as light
SPECTRO_CMAP = LinearSegmentedColormap.from_list(
    "graphite", [theme.PAPER_3, theme.RULE, theme.MUTED, theme.INK])


def spectrogram_with_peaks(audio, result):
    """Spectrogram of the clip with all detected peaks (hollow) and the peaks
    that took part in the winning match (cool) drawn on top."""
    freqs, times, power = spectrogram(audio, fs=config.SAMPLE_RATE, nperseg=2048, noverlap=1024)
    keep = freqs <= MAX_FREQ_HZ
    power_db = 10 * np.log10(power[keep] + 1e-10)   # decibels; +1e-10 avoids log(0)
    low, high = np.percentile(power_db, [5, 99.5])   # stretch the shading over the useful range

    fig, ax = plt.subplots(figsize=(FIG_WIDTH, 3.0))
    ax.grid(False)
    ax.pcolormesh(times, freqs[keep], power_db, shading="auto", cmap=SPECTRO_CMAP,
                  vmin=low, vmax=high, rasterized=True)

    peaks, matched = result.query_peaks, result.matched_query_peaks   # columns: (freq_hz, time_s)
    ax.scatter(peaks[:, 1], peaks[:, 0], s=14, facecolors="none", edgecolors=theme.INK_2,
               linewidths=0.8, alpha=0.7, label=f"all peaks ({len(peaks)})")
    ax.scatter(matched[:, 1], matched[:, 0], s=18, color=HIGHLIGHT, linewidths=0,
               label=f"matched peaks ({len(matched)})")
    ax.set_ylim(0, MAX_FREQ_HZ)
    ax.set_xlabel("time in clip (s)")
    ax.set_ylabel("frequency (Hz)")
    legend = ax.legend(loc="upper right", fontsize=9, labelcolor=theme.INK, frameon=True,
                       facecolor=theme.PAPER, edgecolor=theme.RULE, framealpha=0.9)
    legend.get_frame().set_linewidth(1.0)
    _finish(fig, ax)
    return fig
