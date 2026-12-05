"""Shared audio helpers. FROZEN: change only with agreement of all three.

All audio is a 1-D numpy float32 array in [-1, 1] at config.SAMPLE_RATE (mono).
"""
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

import config


def load_audio(path) -> np.ndarray:
    """Load any audio/video file ffmpeg can read (mp3, m4a, wav, mp4, ...) as mono
    float32 at config.SAMPLE_RATE. Requires ffmpeg on PATH for non-wav files."""
    from pydub import AudioSegment  # imported here so tests without pydub still run
    seg = AudioSegment.from_file(str(path)).set_channels(1).set_frame_rate(config.SAMPLE_RATE)
    seg = seg.set_sample_width(2)
    samples = np.frombuffer(seg.raw_data, dtype=np.int16).astype(np.float32) / 32768.0
    return samples


def save_wav(path, audio: np.ndarray) -> None:
    """Save audio as 16-bit wav at config.SAMPLE_RATE."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(audio, -1.0, 1.0)
    wavfile.write(str(path), config.SAMPLE_RATE, (clipped * 32767).astype(np.int16))


def change_speed(audio: np.ndarray, speed: float) -> np.ndarray:
    """Return `audio` played `speed` times faster (pitch and tempo both change),
    exactly like a sped-up / slowed Reel. Output length = len(audio) / speed.
    To undo a detected speed s, call change_speed(clip, 1 / s)."""
    if speed <= 0:
        raise ValueError("speed must be positive")
    if abs(speed - 1.0) < 1e-9:
        return audio.astype(np.float32, copy=True)
    fr = Fraction(speed).limit_denominator(1000)
    # resample_poly(x, up, down) gives len * up / down samples
    out = resample_poly(audio, fr.denominator, fr.numerator)
    return out.astype(np.float32)


def excerpt(audio: np.ndarray, start_s: float, length_s: float) -> np.ndarray:
    """Cut [start_s, start_s + length_s) seconds out of audio."""
    a = int(round(start_s * config.SAMPLE_RATE))
    b = a + int(round(length_s * config.SAMPLE_RATE))
    return audio[a:b].copy()


def duration_s(audio: np.ndarray) -> float:
    return len(audio) / config.SAMPLE_RATE
