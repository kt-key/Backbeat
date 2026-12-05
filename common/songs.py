"""Read the reference song list (data/songs.csv). FROZEN interface."""
import csv
from functools import lru_cache

import config


@lru_cache(maxsize=1)
def load_songs(path=None) -> dict:
    """Return {song_id (int): row dict with keys from common.schemas.SONGS_COLUMNS}."""
    path = path or config.SONGS_CSV
    with open(path, newline="", encoding="utf-8") as f:
        return {int(r["song_id"]): r for r in csv.DictReader(f)}


def get_song(song_id):
    """Row for one song, or None (also for song_id None / -1)."""
    if song_id is None or song_id == -1:
        return None
    return load_songs().get(int(song_id))


def song_path(song_id):
    """Absolute path of a song's audio file in data/songs/."""
    return config.SONGS_DIR / get_song(song_id)["filename"]
