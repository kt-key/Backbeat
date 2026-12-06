"""Measure the speed of real clips against their original songs (helps label task B3).

    python -m data.measure_speed                 # measure every clip in data/reels.csv, print a report
    python -m data.measure_speed --write         # ... and store the measured speeds in data/reels.csv
    python -m data.measure_speed --validate 25   # first check the method on 25 synthetic clips

How it works (independent of the engine, so it can label the engine's test clips fairly):
  1. Chroma = how much of each of the 12 musical notes is sounding in each frame. It survives
     reverb, noise and MP3 compression well.
  2. For every candidate speed s, undo the speed change (change_speed(clip, 1/s)), compute the
     clip's chroma and slide it along the song's chroma. The match score is the mean cosine
     similarity at the best position (1.0 = identical notes, frame by frame).
  3. The speed with the highest score wins: first a 0.01 grid, then a 0.002 grid around the best.
Correct matches score about 0.95-1.00; below MIN_GOOD_SCORE the label should be checked by ear.

Some "slowed" uploads keep the pitch and only change the tempo (time-stretch). That is outside
the contract's speed model, so the script also tries a tempo-only undo and says which fits better.

Clips with song_id -1 (holdout songs) are compared with every song in data/holdout.csv.
"""
import argparse
import csv

import librosa
import numpy as np
from scipy.signal import fftconvolve

import config
from common.audio import change_speed, load_audio
from common.songs import song_path
from data.add_reels import LABEL_COLUMNS, LABELS_CSV, read_labels
from data.make_queries import HOLDOUT_CSV, read_song_list

HOP = 512                                   # chroma frame step: 512 samples = 23 ms
COARSE_SPEEDS = np.round(np.arange(0.70, 1.401, 0.01), 3)
FINE_STEP = 0.002
MIN_GOOD_SCORE = 0.85                       # below this the measured speed is doubtful
STRETCH_MARGIN = 0.03                       # tempo-only must win by this much to be reported


# ---------------------------------------------------------------- matching

def chroma(audio):
    """12 x frames chroma, each frame scaled to length 1 so dot products are cosine similarities."""
    c = librosa.feature.chroma_cqt(y=audio, sr=config.SAMPLE_RATE, hop_length=HOP)
    return c / (np.linalg.norm(c, axis=0, keepdims=True) + 1e-9)


def best_alignment(clip_chroma, song_chroma):
    """Mean cosine similarity of the clip at its best position in the song (-1 if clip is longer)."""
    n = clip_chroma.shape[1]
    if n > song_chroma.shape[1]:
        return -1.0
    # sliding dot product of every note row, summed over the 12 notes (fast via FFT)
    corr = sum(fftconvolve(song_chroma[k], clip_chroma[k][::-1], mode="valid") for k in range(12))
    return float(corr.max() / n)


def score_resample(clip, song_chroma, speed):
    """Score if the clip is the song resampled by `speed` (the contract's speed model)."""
    return best_alignment(chroma(change_speed(clip, 1 / speed)), song_chroma)


def score_stretch(clip, song_chroma, speed):
    """Score if the clip is the song's tempo changed by `speed` with the pitch kept (time-stretch)."""
    return best_alignment(chroma(librosa.effects.time_stretch(clip, rate=1 / speed)), song_chroma)


def search_speed(score_fn, clip, song_chroma):
    """Coarse grid, then fine grid around the best. Returns (speed, score)."""
    scores = {float(s): score_fn(clip, song_chroma, s) for s in COARSE_SPEEDS}
    s0 = max(scores, key=scores.get)
    for s in np.arange(s0 - 0.01, s0 + 0.01 + 1e-9, FINE_STEP):
        scores[round(float(s), 4)] = score_fn(clip, song_chroma, s)
    best = max(scores, key=scores.get)
    return round(best, 3), scores[best]


# ---------------------------------------------------------------- songs

def candidate_songs(song_id):
    """[(name, path)] to compare a clip with: its own song, or every holdout song for song_id -1."""
    if song_id != -1:
        return [(f"song {song_id}", song_path(song_id))]
    return [(f"holdout {r['filename']}", config.SONGS_DIR / r["filename"])
            for r in read_song_list(HOLDOUT_CSV)]


_chroma_cache = {}


def song_chroma(path):
    """Chroma of a whole song, computed once per run."""
    if path not in _chroma_cache:
        _chroma_cache[path] = chroma(load_audio(path))
    return _chroma_cache[path]


def measure(clip, song_id):
    """Best match of a clip. Returns dict with speed, score, song name and model (resample/stretch)."""
    best = None
    for name, path in candidate_songs(song_id):
        speed, score = search_speed(score_resample, clip, song_chroma(path))
        if best is None or score > best["score"]:
            best = {"speed": speed, "score": score, "song": name, "model": "resample", "path": path}
    # only worth the (slower) time-stretch check when the resample match is not convincing
    if best["score"] < 0.95:
        speed, score = search_speed(score_stretch, clip, song_chroma(best["path"]))
        if score > best["score"] + STRETCH_MARGIN:
            best.update(speed=speed, score=score, model="stretch")
    return best


# ---------------------------------------------------------------- commands

def describe(m):
    """Short verdict for the report and the notes column."""
    if m["model"] == "stretch":
        return f"TIME-STRETCHED (tempo {m['speed']}, pitch kept): outside the contract's speed model"
    if m["score"] < MIN_GOOD_SCORE:
        return "UNSURE: check by ear"
    return "ok"


def measure_reels(write):
    labels = read_labels()
    for i, label in enumerate(labels, 1):
        clip = load_audio(config.REELS_DIR / label["filename"])
        m = measure(clip, int(label["song_id"]))
        verdict = describe(m)
        print(f"[{i}/{len(labels)}] {label['filename']:<46} label {label['approx_speed']:>6}  "
              f"measured {m['speed']:.3f}  score {m['score']:.2f}  ({m['song']})  {verdict}", flush=True)
        label["approx_speed"] = m["speed"]
        url = label["notes"].rsplit("; ", 1)[-1] if label["notes"].count("http") else ""
        label["notes"] = f"measured by data.measure_speed: score {m['score']:.2f}, {verdict}; {url}".rstrip("; ")
    if write:
        with open(LABELS_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=LABEL_COLUMNS)
            writer.writeheader()
            writer.writerows(labels)
        print("updated data/reels.csv; now run: python -m data.add_reels")
    else:
        print("report only; add --write to store these speeds in data/reels.csv")


def validate(n):
    """Measure n random synthetic clips whose true speed is known, and report the error."""
    with open(config.QUERIES_CSV, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["source"] == "synthetic" and r["song_id"] != "-1"]
    picks = np.random.default_rng(0).choice(len(rows), min(n, len(rows)), replace=False)
    errors = []
    for i, k in enumerate(picks, 1):
        r = rows[k]
        m = measure(load_audio(config.ROOT / r["path"]), int(r["song_id"]))
        true = float(r["true_speed"])
        errors.append(100 * abs(m["speed"] - true) / true)
        print(f"[{i}/{len(picks)}] {r['query_id']:<28} true {true:.3f}  measured {m['speed']:.3f}  "
              f"error {errors[-1]:.2f}%  score {m['score']:.2f}", flush=True)
    errors = np.array(errors)
    print(f"median error {np.median(errors):.2f}%, max {errors.max():.2f}%, "
          f"within 1%: {(errors < 1).mean():.0%}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true", help="store measured speeds in data/reels.csv")
    ap.add_argument("--validate", type=int, metavar="N", help="check the method on N synthetic clips")
    args = ap.parse_args()
    if args.validate:
        validate(args.validate)
    else:
        measure_reels(args.write)


if __name__ == "__main__":
    main()
