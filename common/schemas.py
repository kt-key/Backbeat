"""CSV layouts shared by all modules. FROZEN: change only with agreement of all three.
Column meanings are documented in CONTRACT.md."""

SONGS_COLUMNS = ["song_id", "title", "film", "language", "year", "filename"]

QUERIES_COLUMNS = [
    "query_id",      # str, unique, e.g. "q00042"
    "path",          # str, relative to repo root, e.g. "data/queries/q00042.wav"
    "song_id",       # int, -1 = song is deliberately NOT in the index (false-positive test)
    "true_speed",    # float, config speed convention; 1.0 if unchanged
    "speed_known",   # 1 = exact (synthetic), 0 = approximate (real Reel, labelled by ear)
    "edit_type",     # "resample" | "none"   (time_stretch / pitch_shift reserved for future work)
    "snr_db",        # float, empty = no added noise
    "reverb_room",   # float 0-1 (pedalboard room_size), empty = no reverb
    "length_s",      # float, clip length in seconds AFTER the speed change
    "start_s",       # float, where the excerpt starts in the original song (empty for Reels)
    "source",        # "synthetic" | "reel" | "phone"
]

RESULTS_COLUMNS = [
    "query_id",
    "stage",           # 0-3
    "engine",          # "stub" | "real"  (graphs must only use "real")
    "pred_song_id",    # int, -1 = no match returned
    "pred_speed",      # float
    "score",           # int
    "runner_up_score", # int
    "confidence",      # float 0-1
    "correct",         # 1/0; for song_id -1 queries, correct = (pred_song_id == -1)
    "speed_err_pct",   # float, 100*|pred_speed-true_speed|/true_speed; empty if wrong song
    "elapsed_s",       # float
    "n_candidates",    # int, number of speeds tried
]
