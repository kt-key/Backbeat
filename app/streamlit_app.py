"""Streamlit demo: recognise sped-up / slowed songs in short-video audio.

Run from the repo root:   streamlit run app/streamlit_app.py
(from the root, Streamlit also picks up the theme in .streamlit/config.toml)

Uses ONLY the public engine API (from engine import ...), so nothing here changes
when the real engine replaces the stub. The look is described in app/DESIGN.md.
"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # noqa: E401,E702

import tempfile
from pathlib import Path

import numpy as np
import streamlit as st

import config
from app import components, plots
from common.audio import change_speed, duration_s, load_audio
from common.songs import get_song
from engine import USING_STUB, load_index, recognise

UPLOAD_TYPES = ["mp3", "wav", "m4a", "mp4"]
MIN_CLIP_S = 1.0   # shorter clips have too few fingerprint peaks to match (and break the spectrogram)
STYLE_PATH = Path(__file__).resolve().parent / "style.css"

# The three ways to run the engine on a clip (one control instead of two toggles).
MODES = {
    "plain": "Plain matching",     # stage 0: Shazam-style matching at 1.0x only
    "reel": "Reel mode",           # stage 3: full speed search + refinement
    "compare": "Side by side",     # both, on the same clip
}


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
def show_result_card(result, heading: str, compact: bool = False) -> None:
    """One answer: song, detected speed on the pitch scale, confidence and the engine's numbers."""
    song = get_song(result.song_id) if result.matched else None
    st.html(components.result_card(result, heading, song, compact=compact))


def show_plots(audio: np.ndarray, result) -> None:
    """The three explanation plots, one per tab, each with its explanation beside it."""
    tab_speed, tab_scatter, tab_spec = st.tabs(["Speed curve", "Match scatter", "Spectrogram"])
    with tab_speed:
        if len(result.speed_scores) > 1:
            show_figure(plots.speed_curve(result),
                        "Best match score at every speed tried. The spike marks the detected speed.")
        else:
            st.info("Only 1.0× was tried (plain matching), so there is no speed curve. "
                    "Switch to Reel mode to search over speeds.")
    with tab_scatter:
        if len(result.matched_points) >= 2:
            show_figure(plots.match_scatter(result),
                        "Each dot is a fingerprint hash found in both the clip and the song. "
                        "They line up on a straight line, and **the slope of that line is the speed**: "
                        "the song advances `speed` seconds for every second of clip.")
        else:
            st.info("Too few matched points to plot.")
    with tab_spec:
        show_figure(plots.spectrogram_with_peaks(audio, result),
                    "Spectrogram of the clip. Hollow circles: every peak (the clip's fingerprint "
                    "landmarks). Blue: peaks that took part in the winning match.")


def show_figure(fig, explanation: str) -> None:
    """Render a matplotlib figure with its explanation beside it, then free its memory."""
    chart, text = st.columns([3, 1], gap="large", vertical_alignment="center")
    with chart:
        st.pyplot(fig)
    with text:
        st.markdown(explanation)
    plots.plt.close(fig)


def show_normal_speed_player(audio: np.ndarray, result) -> None:
    """Button that undoes the detected speed change and plays the result."""
    if not result.matched or components.is_original_speed(result.speed):
        return
    if st.button(f"Play at normal speed (undo {result.speed:.2f}×)", icon=":material/play_arrow:"):
        restored = change_speed(audio, 1 / result.speed)
        st.audio(restored, sample_rate=config.SAMPLE_RATE)


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Reel Song Finder", page_icon=":material/graphic_eq:", layout="wide")
st.html(f"<style>{STYLE_PATH.read_text(encoding='utf-8')}</style>")
st.html(components.header())

if USING_STUB:
    st.warning("**Stub engine, fake results.** The real engine is not available yet; "
               "everything below is correctly shaped but made up.", icon=":material/science:")

# Load the index up front so a missing index file is reported clearly.
try:
    index = get_index()
except FileNotFoundError:
    st.error(f"No fingerprint index found at `{config.INDEX_PATH.relative_to(config.ROOT)}`. "
             "Build it first from the repo root:\n\n"
             "`python -c \"from engine import build_index; build_index()\"`",
             icon=":material/error:")
    st.stop()

col_clip, col_result = st.columns([5, 7], gap="large")

# ---- Clip: mode, input, preview ------------------------------------------------------------
audio, problem = None, None
with col_clip:
    st.subheader("Clip")
    mode = st.segmented_control(
        "Matching", options=list(MODES), format_func=MODES.get, default="reel", required=True,
        help="Plain matching: Shazam-style matching at 1.0× (stage 0). "
             "Reel mode: full speed search + refinement (stage 3). "
             "Side by side: run stage 0 and stage 3 on the same clip and show both answers.")
    compare = mode == "compare"
    stage = 0 if mode == "plain" else 3

    tab_file, tab_mic = st.tabs([":material/upload_file: Upload a clip",
                                 ":material/mic: Record from microphone"])
    with tab_file:
        uploaded = st.file_uploader("Audio or video clip", type=UPLOAD_TYPES)
    with tab_mic:
        recorded = st.audio_input("Record a clip (hold the phone near the speaker)")

    source = uploaded or recorded
    if source is not None:
        try:
            suffix = Path(source.name).suffix or ".wav"   # mic recordings come as wav
            audio = audio_from_bytes(source.getvalue(), suffix)
        except Exception as e:   # bad / unsupported file: show the reason, don't crash the app
            problem = f"Could not read this file: {e}"

        if audio is not None and duration_s(audio) < MIN_CLIP_S:
            problem = (f"The clip is too short ({duration_s(audio):.2f} s). "
                       f"Use at least {MIN_CLIP_S:.0f} s of audio; about 10 s works best.")

        if problem:
            st.error(problem, icon=":material/error:")
        else:
            st.audio(source)
            st.html(f'<p class="rs-clip-meta"><span class="rs-label">Clip length</span>'
                    f'<span class="rs-measure">{duration_s(audio):.1f} s</span></p>')

# ---- Result ----------------------------------------------------------------------------------
with col_result:
    st.subheader("Result")
    if source is None or problem:
        st.html(components.empty_result())
        st.stop()

    if compare:
        # The demo moment: plain Shazam-style matching vs our speed-aware search.
        with st.spinner("Recognising with stage 0 and stage 3..."):
            plain = run_recognise(audio, index, 0)
            result = run_recognise(audio, index, 3)
        left, right = st.columns(2, gap="small")
        with left:
            show_result_card(plain, "Plain matching (stage 0, 1.0× only)", compact=True)
        with right:
            show_result_card(result, "Reel mode (stage 3, speed search)", compact=True)
    else:
        with st.spinner(f"Recognising (stage {stage})..."):
            result = run_recognise(audio, index, stage)
        show_result_card(result, "Reel mode (stage 3)" if stage == 3 else "Plain matching (stage 0)")

    show_normal_speed_player(audio, result)

# ---- How it was found ------------------------------------------------------------------------
if result.matched:
    st.subheader("How it was found" + (" (Reel mode)" if compare else ""))
    show_plots(audio, result)
