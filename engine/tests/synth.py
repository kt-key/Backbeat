"""Synthetic test audio for engine unit tests: no song files and no ffmpeg needed.

A "song" is a seeded sequence of short notes, each made of a few random sine tones. That gives
a spectrogram with plenty of distinct peaks, which is all fingerprinting needs."""
import numpy as np

import config


def synth_song(seed: int, seconds: float = 40.0, note_s: float = 0.3) -> np.ndarray:
    rng = np.random.default_rng(seed)
    sr = config.SAMPLE_RATE
    n_note = int(note_s * sr)
    t = np.arange(n_note) / sr
    fade = np.minimum(1.0, np.minimum(t, t[::-1]) / 0.01)    # 10 ms fades avoid clicks
    notes = []
    for _ in range(int(seconds / note_s)):
        freqs = np.exp(rng.uniform(np.log(150), np.log(5000), size=3))
        amps = rng.uniform(0.2, 1.0, size=3)
        note = sum(a * np.sin(2 * np.pi * f * t) for a, f in zip(amps, freqs))
        notes.append(note * fade)
    audio = np.concatenate(notes)
    audio += 0.01 * rng.standard_normal(len(audio))
    return (0.3 * audio / np.max(np.abs(audio))).astype(np.float32)
