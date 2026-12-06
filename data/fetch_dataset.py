"""Grow the local dataset from YouTube: indexed songs, holdout songs and real speed-changed clips.

    python -m data.fetch_dataset                    # all four steps
    python -m data.fetch_dataset --steps reels add  # only some steps
    python -m data.fetch_dataset --reel-limit 10    # stop step 3 after 10 accepted clips (for a test)
    python -m data.fetch_dataset --steps reels --reel-lists holdout index   # holdout songs' clips first

Steps (each prints one progress line per item; re-running skips what is already done):
  1 songs    every `index` row of data/fetch_list.csv not yet in data/songs.csv  -> data/songs/NNN.mp3
  2 holdout  every `holdout` row not yet in data/holdout.csv                     -> data/songs/hNN.mp3
  3 reels    for every song in both lists, search a "slowed reverb" and a "sped up" upload, cut 10 s
             from 40% into it, and keep it only if data.measure_speed confirms it is that song,
             resampled (not time-stretched), and really faster / slower      -> data/reels/{indexed,holdout}/*.wav
  4 add      python -m data.add_reels (register the clips in data/queries.csv)

How a search result is chosen: the first of the top results whose title contains the song's whole
title, has a plausible length, and (for songs) none of the words that mark another version
(cover, remix, slowed, live, ...). Every choice and rejection goes to data/fetch_log.csv with its URL,
so wrong picks can be found and deleted by hand.

data/fetch_list.csv is a local file (the wishlist; header list,title,film,language,year,artist, where list
is index or holdout). Uses yt-dlp (in requirements.txt) and ffmpeg. The audio is for local research use only and is never
committed (see .gitignore); the CSVs this writes are the local testing dataset and are not committed either.
"""
import argparse
import csv
import re
import tempfile
import time
from pathlib import Path

import yt_dlp

import config
from common.audio import duration_s, excerpt, load_audio, save_wav
from common.schemas import SONGS_COLUMNS
from data.add_reels import LABEL_COLUMNS, LABELS_CSV, read_labels, reel_folder
from data.add_reels import main as add_reels_main
from data.make_queries import HOLDOUT_CSV, read_song_list
from data.measure_speed import MIN_GOOD_SCORE, STRETCH_MARGIN, score_resample, score_stretch, search_speed, song_chroma

FETCH_LIST = config.ROOT / "data" / "fetch_list.csv"
FETCH_LOG = config.ROOT / "data" / "fetch_log.csv"
LOG_COLUMNS = ["step", "title", "result", "file", "url", "video_title", "detail"]

SEARCH_RESULTS = 8                    # how many search results to consider
SONG_LEN_S = (120, 480)               # a full song: 2-8 minutes
REEL_LEN_S = (60, 720)                # a speed-changed upload: 1-12 minutes
REEL_CLIP_S = 10.0                    # cut this much ...
REEL_CUT_AT = 0.40                    # ... starting this far into the upload
MIN_SPEED_CHANGE = 0.02               # 0.98-1.02 counts as "not really changed"
PAUSE_S = 1.0                         # be polite to YouTube between downloads

# words that mark a different version of a song; never pick these as the original
OTHER_VERSION = ["cover", "remix", "slowed", "sped", "speed up", "reverb", "lofi", "lo-fi", "8d", "live",
                 "karaoke", "instrumental", "mashup", "female version", "male version", "unplugged",
                 "reprise", "jukebox", "nightcore", "bass boosted", "ringtone", "status"]
REEL_KINDS = {                         # search words -> (words the title must contain, speed direction)
    "slowed reverb": (["slowed"], -1),
    "sped up": (["sped", "speed up", "spedup"], +1),
}


# ---------------------------------------------------------------- small helpers

def slug(text):
    """'Admirin' You' -> 'admirin_you' (for file names)."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def title_key(title):
    """What a matching video title must contain, e.g. 'Tum Se Hi' -> 'tum_se_hi'."""
    return slug(title)


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def append_row(path, columns, row):
    """Append one row, writing the header if the file is new (so every step is resumable)."""
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        if new:
            w.writeheader()
        w.writerow(row)


def log(step, title, result, file="", url="", video_title="", detail=""):
    append_row(FETCH_LOG, LOG_COLUMNS, dict(step=step, title=title, result=result, file=file, url=url,
                                            video_title=video_title, detail=detail))


# ---------------------------------------------------------------- YouTube

def search(query):
    """Top search results as dicts with id, title, duration (no download)."""
    opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "skip_download": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch{SEARCH_RESULTS}:{query}", download=False)
    return [e for e in info.get("entries", []) if e and e.get("id")]


def pick(results, must_have, must_contain_any, length_range, banned):
    """First result whose title fits; None if none does."""
    for r in results:
        t = (r.get("title") or "").lower()
        d = r.get("duration") or 0
        if (must_have in slug(t) and any(w in t for w in must_contain_any)
                and length_range[0] <= d <= length_range[1] and not any(b in t for b in banned)):
            return r
    return None


def download_audio(video_id, out_stem, to_mp3):
    """Download one video's audio to out_stem.<ext>; returns the file path."""
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "format": "bestaudio/best",
            "outtmpl": str(out_stem) + ".%(ext)s"}
    if to_mp3:
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                                   "preferredquality": "192"}]
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=True)
    if to_mp3:
        return Path(str(out_stem) + ".mp3")
    return Path(ydl.prepare_filename(info))


def url_of(r):
    return f"https://www.youtube.com/watch?v={r['id']}"


# ---------------------------------------------------------------- steps 1 and 2: songs

def fetch_songs(which, list_csv, make_filename):
    """Download every wishlist row of `which` (index/holdout) missing from list_csv."""
    step = "songs" if which == "index" else "holdout"
    have = read_rows(list_csv)
    have_titles = {slug(r["title"]) for r in have}
    todo = [w for w in read_rows(FETCH_LIST) if w["list"] == which and slug(w["title"]) not in have_titles]
    next_id = max((int(r["song_id"]) for r in have), default=0) + 1
    print(f"\n=== Step {step}: {len(todo)} to download ({len(have)} already in {list_csv.name}) ===", flush=True)
    ok = 0
    for i, w in enumerate(todo, 1):
        prefix = f"[{step} {i}/{len(todo)}] {w['title']:<30}"
        try:
            r = pick(search(f"{w['title']} {w['artist']} official audio"), title_key(w["title"]),
                     [""], SONG_LEN_S, OTHER_VERSION)
            if r is None:
                print(f"{prefix} SKIP: no suitable search result", flush=True)
                log(step, w["title"], "no result")
                continue
            filename = make_filename(next_id)
            path = download_audio(r["id"], config.SONGS_DIR / Path(filename).stem, to_mp3=True)
            length = duration_s(load_audio(path))            # check it decodes
            row = {c: w.get(c, "") for c in SONGS_COLUMNS}
            row.update(song_id=next_id, filename=filename)
            append_row(list_csv, SONGS_COLUMNS, row)
            log(step, w["title"], "ok", filename, url_of(r), r["title"], f"{length:.0f} s")
            print(f"{prefix} ok -> {filename} ({length / 60:.1f} min) \"{r['title'][:50]}\"", flush=True)
            next_id += 1
            ok += 1
        except Exception as e:                                # one bad video must not stop the run
            print(f"{prefix} FAILED: {str(e)[:120]}", flush=True)
            log(step, w["title"], "error", detail=str(e)[:300])
        time.sleep(PAUSE_S)
    print(f"=== Step {step} done: {ok} downloaded, {len(todo) - ok} skipped/failed ===", flush=True)


# ---------------------------------------------------------------- step 3: real speed-changed clips

def check_clip(clip, song_file):
    """Measure a clip against one song (data.measure_speed's method). Returns (speed, score, model)."""
    sc = song_chroma(config.SONGS_DIR / song_file)
    speed, score = search_speed(score_resample, clip, sc)
    model = "resample"
    if score < 0.95:                                         # maybe pitch kept: try tempo-only
        s2, score2 = search_speed(score_stretch, clip, sc)
        if score2 > score + STRETCH_MARGIN:
            speed, score, model = s2, score2, "stretch"
    return speed, score, model


def verdict(speed, score, model, direction):
    """None if the clip is usable, else the reason to reject it."""
    if model == "stretch":
        return f"time-stretched (tempo {speed}), outside the speed model"
    if score < MIN_GOOD_SCORE:
        return f"weak match (score {score:.2f}): probably another version or song"
    if abs(speed - 1) < MIN_SPEED_CHANGE:
        return f"speed {speed}: not really changed"
    if (speed - 1) * direction < 0:
        return f"speed {speed}: wrong direction"
    return None


def fetch_reels(limit, lists=("index", "holdout")):
    """Step 3 for the songs of `lists` (index and/or holdout), in that order."""
    songs = []
    for which in lists:
        if which == "index":
            songs += [(int(r["song_id"]), r) for r in read_song_list(config.SONGS_CSV)]
        else:
            songs += [(-1, r) for r in read_song_list(HOLDOUT_CSV)]
    labels = read_labels()
    tried = {(r["title"], r["detail"].split(":")[0]) for r in read_rows(FETCH_LOG) if r["step"] == "reels"} \
        if FETCH_LOG.exists() else set()
    have_stems = {slug(Path(l["filename"]).stem) for l in labels}
    have_urls = {l["notes"].rsplit("; ", 1)[-1] for l in labels if "http" in l["notes"]}
    jobs = []
    for sid, song in songs:
        for kind in REEL_KINDS:
            stem = f"{slug(song['title'])}_{slug(kind)}"
            if stem not in have_stems and (song["title"], kind) not in tried:
                jobs.append((sid, song, kind, stem))
    print(f"\n=== Step reels: {len(jobs)} searches to try ({len(labels)} clips already labelled) ===", flush=True)
    accepted = 0
    with tempfile.TemporaryDirectory() as tmp:
        for i, (sid, song, kind, stem) in enumerate(jobs, 1):
            if limit and accepted >= limit:
                print(f"=== reel limit {limit} reached ===", flush=True)
                break
            prefix = f"[reels {i}/{len(jobs)} | kept {accepted}] {song['title'][:24]:<24} {kind:<12}"
            words, direction = REEL_KINDS[kind]
            try:
                r = pick(search(f"{song['title']} {song['film']} {kind}"), title_key(song["title"]),
                         words, REEL_LEN_S, ["8d", "mashup", "jukebox", "nightcore"])
                if r is None:
                    print(f"{prefix} SKIP: no {kind} upload found", flush=True)
                    log("reels", song["title"], "no result", detail=f"{kind}: no result")
                    continue
                if url_of(r) in have_urls:
                    print(f"{prefix} SKIP: this upload is already labelled", flush=True)
                    log("reels", song["title"], "duplicate", url=url_of(r), detail=f"{kind}: already labelled")
                    continue
                upload = download_audio(r["id"], Path(tmp) / r["id"], to_mp3=False)
                full = load_audio(upload)
                upload.unlink(missing_ok=True)                   # keep only the 10 s cut
                clip = excerpt(full, REEL_CUT_AT * duration_s(full), REEL_CLIP_S)
                speed, score, model = check_clip(clip, song["filename"])
                reason = verdict(speed, score, model, direction)
                if reason:
                    print(f"{prefix} REJECT: {reason}", flush=True)
                    log("reels", song["title"], "rejected", url=url_of(r), video_title=r["title"],
                        detail=f"{kind}: {reason}")
                    continue
                filename = f"{stem}.wav"
                save_wav(reel_folder(sid) / filename, clip)              # indexed/ or holdout/
                append_row(LABELS_CSV, LABEL_COLUMNS, {
                    "filename": filename, "song_id": sid, "approx_speed": speed, "source": "reel",
                    "notes": f"auto: speed measured by chroma match vs original (score {score:.2f}); {url_of(r)}"})
                log("reels", song["title"], "ok", filename, url_of(r), r["title"], f"{kind}: {speed} score {score:.2f}")
                accepted += 1
                print(f"{prefix} KEEP {speed:.3f}x (score {score:.2f}) -> {filename}", flush=True)
            except Exception as e:
                print(f"{prefix} FAILED: {str(e)[:120]}", flush=True)
                log("reels", song["title"], "error", detail=f"{kind}: {str(e)[:300]}")
            time.sleep(PAUSE_S)
    print(f"=== Step reels done: {accepted} new clips kept ===", flush=True)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--steps", nargs="+", default=["songs", "holdout", "reels", "add"],
                    choices=["songs", "holdout", "reels", "add"])
    ap.add_argument("--reel-limit", type=int, default=0, help="stop step 3 after this many kept clips")
    ap.add_argument("--reel-lists", nargs="+", default=["index", "holdout"], choices=["index", "holdout"],
                    help="whose clips step 3 searches for, in this order (e.g. holdout index)")
    args = ap.parse_args()
    if "songs" in args.steps:
        fetch_songs("index", config.SONGS_CSV, lambda n: f"{n:03d}.mp3")
    if "holdout" in args.steps:
        fetch_songs("holdout", HOLDOUT_CSV, lambda n: f"h{n:02d}.mp3")
    if "reels" in args.steps:
        fetch_reels(args.reel_limit, args.reel_lists)
    if "add" in args.steps:
        print("\n=== Step add: registering clips in data/queries.csv ===", flush=True)
        add_reels_main()


if __name__ == "__main__":
    main()
