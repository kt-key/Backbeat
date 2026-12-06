"""Generate the synthetic test clips (task B2).

    python -m data.make_queries              # every song in data/songs.csv + data/holdout.csv
    python -m data.make_queries --songs 5    # quick test: first 5 songs (and first 5 holdout songs)

For each song it cuts excerpts, changes their speed and optionally adds noise or reverb,
saves each clip as data/queries/<query_id>.wav and writes one row per clip to data/queries.csv
(columns: common.schemas.QUERIES_COLUMNS).

Recipes (2 excerpts per song, one from each half of the song, reused by every recipe):
    speed   : 15 speeds (incl. off-grid 0.873, 1.133, 1.217), 10 s, clean
    noise   : 1.25x, white noise at SNR 20/10/5/0 dB, 10 s
    reverb  : 0.80x ("slowed + reverb"), pedalboard Reverb room_size 0.3/0.6/0.9, 10 s
    length  : 1.25x, 3 s and 5 s, clean (the 10 s point is the 1.25x clip of the speed recipe)
    holdout : songs from data/holdout.csv (never indexed), random speeds, 10 s, song_id = -1

Everything is reproducible: each song gets its own random generator seeded from (SEED, song),
so a clip is identical whether you generate 5 songs or all of them.

Re-running is safe: synthetic rows in queries.csv are replaced, rows from other sources
(reel / phone, added by data/add_reels.py) are kept.
"""
import argparse
import csv
from pathlib import Path

import numpy as np
from pedalboard import Reverb

import config
from common.audio import change_speed, duration_s, excerpt, load_audio, save_wav
from common.schemas import QUERIES_COLUMNS, SONGS_COLUMNS

SEED = 2026
HOLDOUT_CSV = config.ROOT / "data" / "holdout.csv"

CLIP_LEN_S = 10.0
SWEEP_SPEEDS = [0.75, 0.80, 0.85, 0.873, 0.90, 0.95, 1.00, 1.05,
                1.10, 1.133, 1.15, 1.20, 1.217, 1.25, 1.30]
NOISE_SPEED, NOISE_SNRS_DB = 1.25, [20, 10, 5, 0]
REVERB_SPEED, REVERB_ROOMS = 0.80, [0.3, 0.6, 0.9]
LENGTH_SPEED, SHORT_LENGTHS_S = 1.25, [3.0, 5.0]
HOLDOUT_CLIPS_PER_EXCERPT = 5        # 2 excerpts x 5 random speeds = 10 clips per holdout song
EDGE_S = 5.0                         # keep excerpts this far from the start / end of a song


# ---------------------------------------------------------------- reading inputs

def read_song_list(path):
    """Rows of a songs.csv-style file (songs.csv or holdout.csv) as dicts, sorted by song_id."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return sorted(rows, key=lambda r: int(r["song_id"]))


def read_existing_queries():
    """Rows already in queries.csv (empty list if the file does not exist yet)."""
    if not config.QUERIES_CSV.exists():
        return []
    with open(config.QUERIES_CSV, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- audio effects

def pick_excerpt_starts(song_len_s, rng):
    """Two excerpt start times (s): one in the first half of the song, one in the second.
    Each start leaves room for the longest cut any recipe needs (10 s at the fastest speed)."""
    longest_cut = CLIP_LEN_S * max(SWEEP_SPEEDS)
    last_start = song_len_s - longest_cut - EDGE_S
    if last_start <= EDGE_S:
        return None                                    # song too short
    mid = (EDGE_S + last_start) / 2
    return [round(float(rng.uniform(EDGE_S, mid)), 2),
            round(float(rng.uniform(mid, last_start)), 2)]


def make_clip(song, start_s, speed, length_s):
    """Cut `length_s * speed` seconds from `start_s`, then change speed, so the finished
    clip is `length_s` long (CONTRACT: excerpt length is measured AFTER the speed change)."""
    return change_speed(excerpt(song, start_s, length_s * speed), speed)


def add_noise(clip, snr_db, rng):
    """Add white Gaussian noise so that signal power / noise power = snr_db."""
    signal_power = np.mean(clip ** 2)
    noise_power = signal_power / (10 ** (snr_db / 10))
    noise = rng.normal(0.0, np.sqrt(noise_power), len(clip))
    return (clip + noise).astype(np.float32)


def add_reverb(clip, room_size):
    """Apply pedalboard's Reverb (default wet/dry levels) with the given room size."""
    board = Reverb(room_size=room_size)
    return board(clip.reshape(1, -1), config.SAMPLE_RATE).reshape(-1).astype(np.float32)


def fit_to_range(clip):
    """Scale down only if the clip would clip at +-1 (noise / reverb can push it over)."""
    peak = float(np.max(np.abs(clip))) if len(clip) else 0.0
    return clip * (0.98 / peak) if peak > 0.98 else clip


# ---------------------------------------------------------------- one row per clip

def save_query(query_id, clip, song_id, speed, start_s, snr_db="", reverb_room=""):
    """Save the clip to data/queries/ and return its queries.csv row."""
    path = config.QUERIES_DIR / f"{query_id}.wav"
    save_wav(path, fit_to_range(clip))
    return {
        "query_id": query_id,
        "path": path.relative_to(config.ROOT).as_posix(),
        "song_id": song_id,
        "true_speed": speed,
        "speed_known": 1,
        "edit_type": "none" if speed == 1.0 else "resample",
        "snr_db": snr_db,
        "reverb_room": reverb_room,
        "length_s": round(duration_s(clip), 2),
        "start_s": start_s,
        "source": "synthetic",
    }


def queries_for_indexed_song(sid, song, rng):
    """All recipe clips for one indexed song. query_id = s<song>-<recipe>-e<excerpt>-<setting>."""
    starts = pick_excerpt_starts(duration_s(song), rng)
    if starts is None:
        print(f"  song {sid}: shorter than {CLIP_LEN_S * max(SWEEP_SPEEDS) + 2 * EDGE_S:.0f} s, skipped")
        return []
    rows = []
    for e, start in enumerate(starts, 1):
        tag = f"s{sid:03d}"
        for speed in SWEEP_SPEEDS:
            clip = make_clip(song, start, speed, CLIP_LEN_S)
            rows.append(save_query(f"{tag}-speed-e{e}-x{speed:.3f}", clip, sid, speed, start))
        base = make_clip(song, start, NOISE_SPEED, CLIP_LEN_S)
        for snr in NOISE_SNRS_DB:
            clip = add_noise(base, snr, rng)
            rows.append(save_query(f"{tag}-noise-e{e}-snr{snr}", clip, sid, NOISE_SPEED, start, snr_db=snr))
        base = make_clip(song, start, REVERB_SPEED, CLIP_LEN_S)
        for room in REVERB_ROOMS:
            clip = add_reverb(base, room)
            rows.append(save_query(f"{tag}-reverb-e{e}-room{room}", clip, sid, REVERB_SPEED, start,
                                   reverb_room=room))
        for length in SHORT_LENGTHS_S:
            clip = make_clip(song, start, LENGTH_SPEED, length)
            rows.append(save_query(f"{tag}-length-e{e}-{length:.0f}s", clip, sid, LENGTH_SPEED, start))
    return rows


def queries_for_holdout_song(hid, song, rng):
    """Clean 10 s clips of a never-indexed song at random speeds; song_id = -1."""
    starts = pick_excerpt_starts(duration_s(song), rng)
    if starts is None:
        print(f"  holdout {hid}: too short, skipped")
        return []
    rows = []
    for e, start in enumerate(starts, 1):
        speeds = set()
        while len(speeds) < HOLDOUT_CLIPS_PER_EXCERPT:   # no repeats: a repeat is the same clip and query_id
            speeds.add(round(float(rng.uniform(config.SPEED_MIN, config.SPEED_MAX)), 3))
        for speed in sorted(speeds):
            clip = make_clip(song, start, speed, CLIP_LEN_S)
            rows.append(save_query(f"h{hid:03d}-holdout-e{e}-x{speed:.3f}", clip, -1, speed, start))
    return rows


# ---------------------------------------------------------------- main

def generate(song_rows, make_rows, seed_offset):
    """Load each song once and generate its clips. Songs without audio are skipped with a warning."""
    rows = []
    for r in song_rows:
        sid = int(r["song_id"])
        path = config.SONGS_DIR / r["filename"]
        if not path.exists():
            print(f"  {path.relative_to(config.ROOT)} missing, skipped")
            continue
        rng = np.random.default_rng([SEED, seed_offset, sid])   # one generator per song
        new = make_rows(sid, load_audio(path), rng)
        print(f"  {r['filename']} ({r['title']}): {len(new)} clips")
        rows += new
    return rows


def write_queries(rows):
    with open(config.QUERIES_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=QUERIES_COLUMNS)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--songs", type=int, default=None,
                    help="use only the first N indexed songs and first N holdout songs (for testing)")
    args = ap.parse_args()

    songs = read_song_list(config.SONGS_CSV)[: args.songs]
    print(f"Indexed songs ({len(songs)}):")
    rows = generate(songs, queries_for_indexed_song, seed_offset=0)

    if HOLDOUT_CSV.exists():
        holdout = read_song_list(HOLDOUT_CSV)[: args.songs]
        if holdout and list(holdout[0].keys()) != SONGS_COLUMNS:
            raise SystemExit(f"data/holdout.csv must have the columns {SONGS_COLUMNS}")
        print(f"Holdout songs ({len(holdout)}):")
        rows += generate(holdout, queries_for_holdout_song, seed_offset=1)
    else:
        print("data/holdout.csv not found: no holdout clips generated")

    kept = [r for r in read_existing_queries() if r["source"] != "synthetic"]
    write_queries(kept + rows)
    print(f"Wrote {len(rows)} synthetic clips (+ {len(kept)} kept reel/phone rows) to "
          f"{config.QUERIES_CSV.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
