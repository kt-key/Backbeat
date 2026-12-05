"""Streamlit demo: recognise sped-up / slowed songs in short-video audio.

Run from the repo root:   streamlit run app/streamlit_app.py

Uses ONLY the public engine API (from engine import ...), so nothing here changes
when the real engine replaces the stub.
"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # noqa: E401,E702

import tempfile
from pathlib import Path

import numpy as np
import streamlit as st

import config
from app import plots
from common.audio import change_speed, duration_s, load_audio
from common.songs import get_song
from engine import USING_STUB, load_index, recognise

UPLOAD_TYPES = ["mp3", "wav", "m4a", "mp4"]
MIN_CLIP_S = 1.0   # shorter clips have too few fingerprint peaks to match (and break the spectrogram)


# ---------------------------------------------------------------------------
# Engine and audio helpers
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Loading fingerprint index...")
def get_index():
    """Load the index once per server process and reuse it for every query."""
    return load_index()


@st.cache_data(show_spinner="Reading audio...")
def audio_from_bytes(data: bytes, suffix: str) -> np.ndarray:
    """Write uploaded bytes (file or mic recording) to a temp file, then load it with
    common.audio.load_audio. ffmpeg handles video files (mp4) the same way.
    Cached on the bytes, so clicking a button does not decode the clip again."""
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(data)
        tmp_path = tmp.name
    try:
        return load_audio(tmp_path)
    finally:
        Path(tmp_path).unlink(missing_ok=True)


@st.cache_data(show_spinner=False)
def run_recognise(audio: np.ndarray, _index, stage: int):
    """recognise() cached on (audio, stage). The leading underscore tells Streamlit
    not to hash the index (it is the same object for the whole session)."""
    return recognise(audio, _index, stage=stage)


# ---------------------------------------------------------------------------
# Result views
# ---------------------------------------------------------------------------
def speed_label(speed: float) -> str:
    """'1.25x — sped up', '0.80x — slowed', '1.00x — original speed'."""
    if speed > 1.005:
        return f"{speed:.2f}x — sped up"
    if speed < 0.995:
        return f"{speed:.2f}x — slowed"
    return f"{speed:.2f}x — original speed"


def show_result_card(result, heading: str) -> None:
    """Bordered card: song details, detected speed, confidence, time and speeds tried."""
    with st.container(border=True):
        st.markdown(f"**{heading}**")
        if not result.matched:
            st.error("No match — no song scored high enough.")
        else:
            song = get_song(result.song_id)
            if song is None:   # id not in songs.csv (should not happen with a consistent index)
                st.markdown(f"### Song #{result.song_id}")
            else:
                st.markdown(f"### {song['title']}")
                st.caption(f"{song['film']} ({song['year']}) · {song['language']}")
            st.caption("Detected speed")
            st.markdown(f"#### {speed_label(result.speed)}")
            st.progress(min(max(result.confidence, 0.0), 1.0),
                        text=f"Confidence {100 * result.confidence:.0f}%")
        st.caption(f"Stage {result.stage} · {result.n_candidates} speed(s) tried · "
                   f"query took {result.elapsed_s:.2f} s · score {result.score} "
                   f"(runner-up {result.runner_up_score})")


def show_plots(audio: np.ndarray, result) -> None:
    """The three explanation plots, one per tab."""
    tab_speed, tab_scatter, tab_spec = st.tabs(["Speed curve", "Match scatter", "Spectrogram"])
    with tab_speed:
        if len(result.speed_scores) > 1:
            show_figure(plots.speed_curve(result))
            st.caption("Best match score at every speed tried. The spike marks the detected speed.")
        else:
            st.info("Only 1.0x was tried (plain matching), so there is no speed curve. "
                    "Turn on Reel mode to search over speeds.")
    with tab_scatter:
        if len(result.matched_points) >= 2:
            show_figure(plots.match_scatter(result))
            st.caption("Each dot is a fingerprint hash found in both the clip and the song. "
                       "They line up on a straight line, and **the slope of that line is the speed**: "
                       "the song advances `speed` seconds for every second of clip.")
        else:
            st.info("Too few matched points to plot.")
    with tab_spec:
        show_figure(plots.spectrogram_with_peaks(audio, result))
        st.caption("Spectrogram of the clip. Circles: every peak (the clip's fingerprint landmarks). "
                   "Red: peaks that took part in the winning match.")


def show_figure(fig) -> None:
    """Render a matplotlib figure and free its memory."""
    st.pyplot(fig)
    plots.plt.close(fig)


def show_normal_speed_player(audio: np.ndarray, result) -> None:
    """Button that undoes the detected speed change and plays the result."""
    if not result.matched or abs(result.speed - 1.0) < 0.005:
        return
    if st.button(f"▶ Play at normal speed (undo {result.speed:.2f}x)"):
        restored = change_speed(audio, 1 / result.speed)
        st.audio(restored, sample_rate=config.SAMPLE_RATE)


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Reel Song Finder", page_icon="🎵")
st.title("🎵 Reel Song Finder")
st.caption("Recognise songs in sped-up, slowed and reverbed Reels / Shorts, and report the speed.")

if USING_STUB:
    st.warning("**STUB ENGINE — fake results.** The real engine is not available yet; "
               "everything below is correctly shaped but made up.", icon="⚠️")

# Load the index up front so a missing index file is reported clearly.
try:
    index = get_index()
except FileNotFoundError:
    st.error(f"No fingerprint index found at `{config.INDEX_PATH.relative_to(config.ROOT)}`. "
             "Build it first from the repo root:\n\n"
             "`python -c \"from engine import build_index; build_index()\"`")
    st.stop()

# ---- Inputs ----------------------------------------------------------------
col_reel, col_compare = st.columns(2)
reel_mode = col_reel.toggle("Reel mode (search over speeds)", value=True,
                            help="Off: plain Shazam-style matching at 1.0x (stage 0). "
                                 "On: full speed search + refinement (stage 3).")
compare = col_compare.toggle("Side by side: plain vs Reel mode", value=False,
                             help="Run stage 0 and stage 3 on the same clip and show both answers.")
stage = 3 if reel_mode else 0

tab_file, tab_mic = st.tabs(["📁 Upload a clip", "🎤 Record from microphone"])
with tab_file:
    uploaded = st.file_uploader("Audio or video clip", type=UPLOAD_TYPES)
with tab_mic:
    recorded = st.audio_input("Record a clip (hold the phone near the speaker)")

source = uploaded or recorded
if source is None:
    st.info("Upload a clip or record one to start.")
    st.stop()

# ---- Load audio ------------------------------------------------------------------
try:
    suffix = Path(source.name).suffix or ".wav"   # mic recordings come as wav
    audio = audio_from_bytes(source.getvalue(), suffix)
except Exception as e:   # bad / unsupported file: show the reason, don't crash the app
    st.error(f"Could not read this file: {e}")
    st.stop()

if duration_s(audio) < MIN_CLIP_S:
    st.error(f"The clip is too short ({duration_s(audio):.2f} s). "
             f"Use at least {MIN_CLIP_S:.0f} s of audio; about 10 s works best.")
    st.stop()

st.audio(source)
st.caption(f"Clip length: {duration_s(audio):.1f} s")

# ---- Recognise and show ------------------------------------------------------------
st.subheader("Result")
if compare:
    # The demo moment: plain Shazam-style matching vs our speed-aware search.
    with st.spinner("Recognising with stage 0 and stage 3..."):
        plain = run_recognise(audio, index, 0)
        result = run_recognise(audio, index, 3)
    left, right = st.columns(2)
    with left:
        show_result_card(plain, "Plain matching (stage 0, 1.0x only)")
    with right:
        show_result_card(result, "Reel mode (stage 3, speed search)")
else:
    with st.spinner(f"Recognising (stage {stage})..."):
        result = run_recognise(audio, index, stage)
    show_result_card(result, "Reel mode (stage 3)" if stage == 3 else "Plain matching (stage 0)")

show_normal_speed_player(audio, result)

if result.matched:
    st.subheader("How it was found" + (" (Reel mode)" if compare else ""))
    show_plots(audio, result)
