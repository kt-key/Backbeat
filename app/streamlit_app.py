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
from common.audio import duration_s, load_audio
from engine import USING_STUB, load_index, recognise

UPLOAD_TYPES = ["mp3", "wav", "m4a", "mp4"]


# ---------------------------------------------------------------------------
# Engine and audio helpers
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Loading fingerprint index...")
def get_index():
    """Load the index once per server process and reuse it for every query."""
    return load_index()


def audio_from_upload(uploaded) -> np.ndarray:
    """Save an uploaded file (or mic recording) to a temp file, then load it with
    common.audio.load_audio. ffmpeg handles video files (mp4) the same way."""
    suffix = Path(uploaded.name).suffix or ".wav"   # mic recordings come as wav
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(uploaded.getvalue())
        tmp_path = tmp.name
    try:
        return load_audio(tmp_path)
    finally:
        Path(tmp_path).unlink(missing_ok=True)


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
reel_mode = st.toggle("Reel mode (search over speeds)", value=True,
                      help="Off: plain Shazam-style matching at 1.0x (stage 0). "
                           "On: full speed search + refinement (stage 3).")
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

# ---- Recognise ---------------------------------------------------------------
try:
    with st.spinner("Reading audio..."):
        audio = audio_from_upload(source)
except Exception as e:   # bad / unsupported file: show the reason, don't crash the app
    st.error(f"Could not read this file: {e}")
    st.stop()

if len(audio) == 0:
    st.error("The clip is empty.")
    st.stop()

st.audio(source)
st.caption(f"Clip length: {duration_s(audio):.1f} s")

with st.spinner(f"Recognising (stage {stage})..."):
    result = recognise(audio, index, stage=stage)

# ---- Result (plain for now; full result views come in C2) -----------------------
st.subheader("Result")
st.write({
    "song_id": result.song_id,
    "speed": result.speed,
    "confidence": result.confidence,
    "stage": result.stage,
    "speeds tried": result.n_candidates,
    "time (s)": round(result.elapsed_s, 3),
})
