"""Shared fixtures for engine tests: a small synthetic index (no song files, no ffmpeg)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # repo root
sys.path.insert(0, str(Path(__file__).resolve().parent))       # for synth

from engine.index import index_from_audio  # noqa: E402
from synth import synth_song  # noqa: E402

SYNTH_IDS = (1, 2, 3, 4, 5)


@pytest.fixture(scope="session")
def synth_songs():
    """Five 40 s synthetic songs, ids 1-5 (seed = id)."""
    return {i: synth_song(i) for i in SYNTH_IDS}


@pytest.fixture(scope="session")
def synth_index(synth_songs):
    return index_from_audio(synth_songs)
