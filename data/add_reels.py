"""Register hand-labelled real clips into data/queries.csv (task B3).

    python -m data.add_reels

1. Put each real clip (~10 s; mp4 / m4a / mp3 / wav, anything ffmpeg reads) in data/reels/indexed/ if its song
   is in data/songs.csv, or in data/reels/holdout/ if it is not (song_id -1: it should give "No match").
2. Add one line per clip to data/reels.csv (this label file IS committed, the audio is not):

       filename,song_id,approx_speed,source,notes
       kesariya_slowed.mp4,1,0.85,reel,"slowed + reverb upload"
       apna_phone.m4a,2,1.0,phone,"phone speaker re-recording of the original"

   song_id      : id from data/songs.csv, or -1 if the song is deliberately not indexed
   approx_speed : speed judged by ear / by comparing with the original (1.0 = unchanged)
   source       : "reel" (downloaded Reel / Short / upload) or "phone" (re-recorded by phone)
   notes        : anything useful, not used by the code

3. Run this script. It checks every label, measures each clip's length and rewrites the
   reel / phone rows of queries.csv (synthetic rows from make_queries are kept).
   query_id = <source>-<file name without extension>, so ids stay stable when you add clips.
"""
import csv
import re
from pathlib import Path

import config
from common.audio import duration_s, load_audio
from common.schemas import QUERIES_COLUMNS
from common.songs import load_songs

LABELS_CSV = config.ROOT / "data" / "reels.csv"
LABEL_COLUMNS = ["filename", "song_id", "approx_speed", "source", "notes"]
SOURCES = ("reel", "phone")
LONG_CLIP_S = 15.0       # warn if a clip is much longer than the ~10 s we agreed on


def read_labels():
    """Rows of data/reels.csv as dicts."""
    with open(LABELS_CSV, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != LABEL_COLUMNS:
            raise SystemExit(f"data/reels.csv must have the columns {LABEL_COLUMNS}")
        return list(reader)


def reel_folder(song_id):
    """data/reels/holdout/ for a never-indexed song (song_id -1), data/reels/indexed/ for every other clip."""
    return config.REELS_DIR / ("holdout" if int(song_id) == -1 else "indexed")


def reel_path(label):
    """Where one labelled clip's audio lives."""
    return reel_folder(label["song_id"]) / label["filename"]


def check_label(label, known_song_ids):
    """Return a list of problems with one label row (empty list = fine)."""
    problems = []
    try:
        sid = int(label["song_id"])
        if sid != -1 and sid not in known_song_ids:
            problems.append(f"song_id {sid} is not in songs.csv (use -1 for a non-indexed song)")
        path = reel_path(label)
        if not path.exists():
            problems.append(f"file not found in {path.parent.relative_to(config.ROOT).as_posix()}/")
    except ValueError:
        problems.append(f"song_id '{label['song_id']}' is not an integer")
    try:
        speed = float(label["approx_speed"])
        if not 0.5 <= speed <= 2.0:
            problems.append(f"approx_speed {speed} looks wrong (expected about 0.75-1.30)")
    except ValueError:
        problems.append(f"approx_speed '{label['approx_speed']}' is not a number")
    if label["source"] not in SOURCES:
        problems.append(f"source must be one of {SOURCES}")
    return problems


def make_query_id(source, filename):
    """e.g. ("reel", "Kesariya slowed.mp4") -> "reel-kesariya_slowed"."""
    stem = re.sub(r"[^a-z0-9]+", "_", Path(filename).stem.lower()).strip("_")
    return f"{source}-{stem}"


def label_to_query_row(label):
    """Load the clip once (to check it decodes and to measure it) and build its queries.csv row."""
    path = reel_path(label)
    length = duration_s(load_audio(path))
    if length > LONG_CLIP_S:
        print(f"  warning: {label['filename']} is {length:.1f} s long; we agreed on ~10 s clips")
    speed = float(label["approx_speed"])
    return {
        "query_id": make_query_id(label["source"], label["filename"]),
        "path": path.relative_to(config.ROOT).as_posix(),
        "song_id": int(label["song_id"]),
        "true_speed": speed,
        "speed_known": 0,                  # labelled by ear: approximate
        "edit_type": "none" if speed == 1.0 else "resample",
        "snr_db": "",                      # unknown for real clips
        "reverb_room": "",
        "length_s": round(length, 2),
        "start_s": "",                     # unknown for real clips
        "source": label["source"],
    }


def main():
    if not LABELS_CSV.exists():
        raise SystemExit("data/reels.csv not found (see the instructions at the top of data/add_reels.py)")
    labels = read_labels()
    known = set(load_songs().keys())

    # 1. check every label first, so one typo does not leave queries.csv half-updated
    bad = {l["filename"]: p for l in labels if (p := check_label(l, known))}
    for filename, problems in bad.items():
        print(f"  {filename}: " + "; ".join(problems))
    if bad:
        raise SystemExit(f"{len(bad)} label(s) need fixing in data/reels.csv; queries.csv not changed")

    new_rows = [label_to_query_row(l) for l in labels]
    ids = [r["query_id"] for r in new_rows]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise SystemExit(f"two files give the same query_id {sorted(dupes)}: rename one of them")

    # 2. files in data/reels/ that are not where a label expects them (unlabelled, or in the wrong folder)
    expected = {reel_path(l) for l in labels}
    if config.REELS_DIR.exists():
        for f in sorted(config.REELS_DIR.rglob("*")):
            if f.is_file() and not f.name.startswith(".") and f not in expected:
                print(f"  note: {f.relative_to(config.ROOT).as_posix()} is not where data/reels.csv expects it "
                      "(unlabelled, or in the wrong folder; ignored)")

    # 3. keep synthetic rows, replace reel / phone rows
    kept = []
    if config.QUERIES_CSV.exists():
        with open(config.QUERIES_CSV, newline="", encoding="utf-8") as f:
            kept = [r for r in csv.DictReader(f) if r["source"] not in SOURCES]
    with open(config.QUERIES_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=QUERIES_COLUMNS)
        w.writeheader()
        w.writerows(kept + new_rows)

    counts = {s: sum(r["source"] == s for r in new_rows) for s in SOURCES}
    print(f"Registered {counts['reel']} reel + {counts['phone']} phone clips "
          f"(+ {len(kept)} synthetic rows kept) in {config.QUERIES_CSV.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
