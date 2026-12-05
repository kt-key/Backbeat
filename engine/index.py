"""Fingerprint index: every hash of every song, stored as sorted numpy arrays (ADR-3).

    build_index()      songs.csv -> load + fingerprint every song -> data/index.pkl   (also `python -m engine.index`)
    load_index()       data/index.pkl -> Index (checks the settings it was built with, ADR-4)
    index_from_audio() {song_id: audio} -> Index, the pure logic without file IO (ADR-6)
    lookup()           query hashes -> every (song, song frame, query frame) pair with an equal hash

abracadabra kept only the last query time of each hash (`h_dict[h] = t`); lookup() here keeps every
occurrence on both sides (bug fix 2).
"""
import os
import pickle
import time
from multiprocessing import Pool
from pathlib import Path
from typing import NamedTuple

import numpy as np

import config
from common.audio import load_audio
from common.songs import load_songs
from . import settings as S
from .fingerprint import expand_ranges, fingerprint


class Index:
    """Three parallel arrays sorted by hash, plus what is needed to trust them.
    Row i means: song `song_ids[i]` has hash `hashes[i]` with its anchor peak at frame `song_frames[i]`.
    Defined at module level so pickle can find it (index.pkl, and B's pool workers)."""

    def __init__(self, hashes, song_frames, song_ids, indexed_song_ids):
        self.hashes = np.asarray(hashes, dtype=np.int64)            # sorted ascending
        self.song_frames = np.asarray(song_frames, dtype=np.int32)  # anchor frame in the song
        self.song_ids = np.asarray(song_ids, dtype=np.int32)        # song of each hash
        self.indexed_song_ids = [int(i) for i in indexed_song_ids]  # songs actually fingerprinted
        self.settings = S.fingerprint_settings()                    # snapshot at build time (ADR-4)
        self.format_version = S.INDEX_FORMAT_VERSION                # layout of this class

    @classmethod
    def empty(cls):
        """An index with no songs: every lookup returns no pairs (ADR-5)."""
        return cls(np.zeros(0), np.zeros(0), np.zeros(0), [])

    def __len__(self):
        return len(self.hashes)


class Pairs(NamedTuple):
    """Result of lookup(): one entry per (query hash, index hash) pair with equal values."""
    song_ids: np.ndarray      # int32 song of the index entry
    song_frames: np.ndarray   # int32 anchor frame in the song
    query_frames: np.ndarray  # anchor frame in the query (float for warped Stage 2 peaks)
    query_idx: np.ndarray     # int64 position in query_hashes, to trace a pair back to its query peaks


# ---- Pure logic (no file IO) ------------------------------------------------------------------

def song_hashes(audio: np.ndarray):
    """Fingerprint one song -> (hashes int64, anchor frames int32)."""
    _, h = fingerprint(audio)
    return h.hashes.astype(np.int64), h.anchor_frames.astype(np.int32)


def index_from_hashes(per_song: dict) -> Index:
    """{song_id: (hashes, frames)} -> Index. Concatenates every song, then sorts by hash.
    A stable sort keeps rows with the same hash in song order, so builds are reproducible."""
    ids = sorted(per_song)
    if not ids:
        return Index.empty()
    hashes = np.concatenate([per_song[i][0] for i in ids])
    frames = np.concatenate([per_song[i][1] for i in ids])
    owners = np.concatenate([np.full(len(per_song[i][0]), i, dtype=np.int32) for i in ids])
    order = np.argsort(hashes, kind="stable")
    return Index(hashes[order], frames[order], owners[order], ids)


def index_from_audio(songs: dict) -> Index:
    """{song_id: audio} -> Index. Used by tests with synthetic audio (ADR-6)."""
    return index_from_hashes({song_id: song_hashes(audio) for song_id, audio in songs.items()})


def lookup(index: Index, query_hashes: np.ndarray, query_frames: np.ndarray) -> Pairs:
    """Find every index row whose hash equals a query hash. Binary search in the sorted table:
    rows lo[q]..hi[q]-1 all hold query hash q (an empty range if the hash is not in the index).
    Every query occurrence is paired with every index occurrence (bug fix 2). No scoring here."""
    query_hashes = np.asarray(query_hashes, dtype=np.int64)
    lo = np.searchsorted(index.hashes, query_hashes, side="left")
    hi = np.searchsorted(index.hashes, query_hashes, side="right")
    query_idx, rows = expand_ranges(lo, hi)     # one entry per pair
    return Pairs(
        song_ids=index.song_ids[rows],
        song_frames=index.song_frames[rows],
        query_frames=np.asarray(query_frames)[query_idx],
        query_idx=query_idx.astype(np.int64),
    )


# ---- Building from files ----------------------------------------------------------------------

def _load_and_fingerprint(job):
    """Worker for build_index (module level so a spawned process can find it).
    job = (song_id, path) -> (song_id, hashes, frames)."""
    song_id, path = job
    hashes, frames = song_hashes(load_audio(path))
    return song_id, hashes, frames


def _find_song_files(songs_csv):
    """Rows of songs.csv -> (jobs [(song_id, path)], skipped song ids). Missing files are skipped."""
    jobs, skipped = [], []
    for song_id, row in sorted(load_songs(songs_csv).items()):
        path = Path(config.SONGS_DIR) / row["filename"]      # an absolute filename overrides SONGS_DIR
        if path.exists():
            jobs.append((song_id, path))
        else:
            print(f"WARNING: song {song_id} skipped, file not found: {path}")
            skipped.append(song_id)
    return jobs, skipped


def _run_jobs(jobs):
    """Load and fingerprint every song, in a process pool unless BUILD_WORKERS is 1. Prints progress."""
    workers = min(S.BUILD_WORKERS or os.cpu_count() or 1, max(len(jobs), 1))
    if workers <= 1:
        results = map(_load_and_fingerprint, jobs)               # serial, no pool
        return _collect(results, len(jobs))
    with Pool(workers) as pool:
        return _collect(pool.imap_unordered(_load_and_fingerprint, jobs), len(jobs))


def _collect(results, n_jobs):
    """Gather worker results into {song_id: (hashes, frames)}, printing one line per song."""
    per_song = {}
    for done, (song_id, hashes, frames) in enumerate(results, start=1):
        per_song[song_id] = (hashes, frames)
        print(f"  [{done}/{n_jobs}] song {song_id}: {len(hashes):,} hashes")
    return per_song


def build_index(songs_csv=config.SONGS_CSV, out_path=config.INDEX_PATH) -> None:
    """Fingerprint every song in songs_csv and pickle the Index to out_path."""
    t0 = time.perf_counter()
    jobs, skipped = _find_song_files(songs_csv)
    print(f"Indexing {len(jobs)} songs ({len(skipped)} skipped)...")
    index = index_from_hashes(_run_jobs(jobs))

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "wb") as f:
        pickle.dump(index, f, protocol=pickle.HIGHEST_PROTOCOL)

    skipped_text = f" {skipped}" if skipped else ""
    print(f"Done: {len(index.indexed_song_ids)} songs indexed, {len(skipped)} skipped{skipped_text}, "
          f"{len(index):,} hashes, {time.perf_counter() - t0:.1f} s -> {out_path}")


# ---- Loading ----------------------------------------------------------------------------------

def load_index(path=config.INDEX_PATH) -> Index:
    """Unpickle the index. Missing file -> empty Index plus a warning (ADR-5).
    Built with other settings -> ValueError asking to rebuild (ADR-4)."""
    path = Path(path)
    if not path.exists():
        print(f"WARNING: no index at {path}; every query will be 'No match'. "
              f"Build it with `python -m engine.index` or download index.pkl.")
        return Index.empty()
    with open(path, "rb") as f:
        index = pickle.load(f)
    _check_settings(index, path)
    return index


def _check_settings(index, path):
    """Raise ValueError (mentioning 'rebuild') if the index does not match the current settings."""
    if getattr(index, "format_version", None) != S.INDEX_FORMAT_VERSION:
        raise ValueError(f"{path} has index format {getattr(index, 'format_version', None)}, "
                         f"engine expects {S.INDEX_FORMAT_VERSION}: rebuild it (python -m engine.index).")
    current = S.fingerprint_settings()
    differ = sorted(k for k in set(current) | set(index.settings)
                    if current.get(k) != index.settings.get(k))
    if differ:
        details = ", ".join(f"{k}: index {index.settings.get(k)} vs now {current.get(k)}" for k in differ)
        raise ValueError(f"{path} was built with different settings ({details}): "
                         f"rebuild it (python -m engine.index).")


if __name__ == "__main__":
    # Call build_index through the package module, not this __main__ copy, so the pickle stores the class
    # as engine.index.Index and every other process can load it.
    from engine.index import build_index as _build_index
    _build_index()
