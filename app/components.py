"""Small HTML pieces for the Streamlit page: the result card, the pitch scale and the empty state.

Each function only builds a string; the app shows it with st.html. Classes are styled in app/style.css.
Nothing here calls the engine: the app passes in the RecognitionResult and the song row.
"""
from html import escape

import config

# The pitch scale spans the engine's own speed range, so every possible answer fits on it.
SCALE_MIN, SCALE_MAX = config.SPEED_MIN, config.SPEED_MAX
ORIGINAL_TOLERANCE = 0.005      # within +-0.5% of 1.00x counts as "original speed"


# ---------------------------------------------------------------------------
# Wording
# ---------------------------------------------------------------------------
def speed_value(speed: float) -> str:
    """'0.942×': three decimals, as the engine reports it."""
    return f"{speed:.3f}×"


def speed_change(speed: float) -> str:
    """'sped up, 20.2% faster than the original', 'slowed, 5.8% slower …' or 'original speed'."""
    percent = abs(speed - 1.0) * 100
    if speed > 1 + ORIGINAL_TOLERANCE:
        return f"sped up, {percent:.1f}% faster than the original"
    if speed < 1 - ORIGINAL_TOLERANCE:
        return f"slowed, {percent:.1f}% slower than the original"
    return "original speed"


def is_original_speed(speed: float) -> bool:
    return abs(speed - 1.0) < ORIGINAL_TOLERANCE


# ---------------------------------------------------------------------------
# Pieces
# ---------------------------------------------------------------------------
def _position(speed: float) -> float:
    """Where a speed sits on the scale, as a percentage of its width (clamped to the ends)."""
    share = (speed - SCALE_MIN) / (SCALE_MAX - SCALE_MIN)
    return round(100 * min(max(share, 0.0), 1.0), 2)


def pitch_scale(speed: float) -> str:
    """A ruler from 0.75x to 1.30x, like a turntable's pitch fader: ticks every 0.05x, the original
    1.00x marked, the detected speed placed on it and the gap between the two shaded."""
    origin, detected = _position(1.0), _position(speed)
    left, width = min(origin, detected), abs(detected - origin)

    ticks, labels = [], []
    n_steps = int(round((SCALE_MAX - SCALE_MIN) / 0.05))
    for i in range(n_steps + 1):
        s = round(SCALE_MIN + 0.05 * i, 2)
        major = abs(s * 10 - round(s * 10)) < 1e-9            # 0.8, 0.9, 1.0, ... get a label
        cls = "rs-scale__tick rs-scale__tick--major" if major else "rs-scale__tick"
        ticks.append(f'<span class="{cls}" style="left:{_position(s)}%"></span>')
        if major:
            labels.append(f'<span style="left:{_position(s)}%">{s:.1f}×</span>')

    label = (f"Detected speed {speed_value(speed)} on a scale from {SCALE_MIN:.2f}× to "
             f"{SCALE_MAX:.2f}×. The original speed is 1.00×.")
    return (
        f'<div class="rs-scale" role="img" aria-label="{escape(label)}">'
        f'<div class="rs-scale__track">'
        f'<span class="rs-scale__shift" style="left:{left}%;width:{width}%"></span>'
        f'{"".join(ticks)}'
        f'<span class="rs-scale__origin" style="left:{origin}%"></span>'
        f'<span class="rs-scale__marker" style="left:{detected}%"></span>'
        f'</div>'
        f'<div class="rs-scale__labels" aria-hidden="true">{"".join(labels)}</div>'
        f'</div>'
    )


def _definition_list(rows, cls: str) -> str:
    """[(term, value), ...] as a <dl>; rows with an empty value are left out."""
    items = "".join(f"<div><dt>{escape(t)}</dt><dd>{escape(str(v))}</dd></div>"
                    for t, v in rows if str(v).strip())
    return f'<dl class="{cls}">{items}</dl>'


def _stats(result) -> str:
    """The engine's own numbers for this answer, in the measuring face."""
    return _definition_list([
        ("Stage", result.stage),
        ("Speeds tried", result.n_candidates),
        ("Query time", f"{result.elapsed_s:.2f} s"),
        ("Score", result.score),
        ("Runner-up", result.runner_up_score),
    ], "rs-stats")


def result_card(result, heading: str, song: dict | None, compact: bool = False) -> str:
    """The whole answer for one recognise() call.
    song: the data/songs.csv row for result.song_id (None if the id is not in the list)."""
    size = " rs-card--compact" if compact else ""
    if not result.matched:
        status = '<span class="rs-chip rs-chip--bad">No match</span>'
        body = '<p class="rs-card__note">No song scored high enough.</p>'
    else:
        status = '<span class="rs-chip rs-chip--ok">Match</span>'
        if song is None:   # id not in songs.csv (should not happen with a consistent index)
            title, details = f"Song #{result.song_id}", ""
        else:
            title = song.get("title", "")
            details = _definition_list([("Film", song.get("film", "")),
                                        ("Year", song.get("year", "")),
                                        ("Language", song.get("language", ""))], "rs-details")
        confidence = min(max(result.confidence, 0.0), 1.0)
        body = (
            f'<h3 class="rs-card__title">{escape(title)}</h3>{details}'
            f'<div class="rs-reading">'
            f'<p class="rs-label">Detected speed</p>'
            f'<p class="rs-reading__value">{speed_value(result.speed)}</p>'
            f'<p class="rs-reading__change">{speed_change(result.speed)}</p>'
            f'</div>'
            f'{pitch_scale(result.speed)}'
            f'<div class="rs-confidence">'
            f'<div class="rs-confidence__row"><p class="rs-label">Confidence</p>'
            f'<p class="rs-measure">{100 * result.confidence:.0f}%</p></div>'
            f'<div class="rs-confidence__bar" role="img" '
            f'aria-label="Confidence {100 * result.confidence:.0f} percent">'
            f'<span style="width:{100 * confidence:.1f}%"></span></div>'
            f'</div>'
        )
    return (
        f'<section class="rs-card{size}">'
        f'<header class="rs-card__head"><p class="rs-card__mode">{escape(heading)}</p>{status}</header>'
        f'{body}{_stats(result)}'
        f'</section>'
    )


def empty_result() -> str:
    """What the result column shows before a clip is given."""
    return (
        '<section class="rs-empty">'
        '<p class="rs-empty__title">No clip yet</p>'
        '<p>Upload a clip or record one to start. The song, its detected speed and how it was found '
        'appear here.</p>'
        '</section>'
    )


def header() -> str:
    """Product name and the one line on what it does."""
    return (
        '<header class="rs-header">'
        '<h1 class="rs-header__name">Reel Song Finder</h1>'
        '<p class="rs-header__line">Recognise songs in sped-up, slowed and reverbed Reels and Shorts, '
        'and report the speed.</p>'
        '</header>'
    )
