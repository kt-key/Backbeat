"""Choose MIN_SCORE and MIN_CONFIDENCE (Phase 7): accuracy on known songs vs false matches on unknown songs.

    python -m engine.tools.tune                      # stages 1-3, 3 known + 2 unknown clips per song and speed
    python -m engine.tools.tune --stages 2 3 --clips 4
    python -m engine.tools.tune --holdout            # unknown clips from data/holdout.csv songs instead

Known clips are matched against the index of all songs; "unknown" clips are leave-one-out (each song against an
index without it), or with --holdout clips of the never-indexed songs in data/holdout.csv against the full index
(the real situation, so prefer it once holdout songs exist). Results are collected once with
both thresholds off, then every (MIN_SCORE, MIN_CONFIDENCE) pair is applied offline: a known clip is correct if
it is accepted with the right song and speed error < 1%; an unknown clip is a false match if it is accepted at all.
"""
import argparse

import numpy as np

import config
from common.audio import load_audio
from common.songs import load_songs
from engine import settings as S
from engine.index import index_from_hashes, song_hashes
from engine.search import recognise
from engine.tools.bench import SWEEP_SPEEDS, load_all_songs, make_clips

SCORES = [8, 10, 12, 15, 20, 25]
CONFIDENCES = [0.0, 0.2, 0.3, 0.4, 0.5, 0.6]


def collect(index, clips, stages, known):
    """[(stage, known, right_answer, score, confidence)] with the thresholds switched off."""
    rows = []
    for sid, speed, clip in clips:
        for stage in stages:
            r = recognise(clip, index, stage=stage)
            right = r.song_id == sid and abs(r.speed - speed) / speed < 0.01
            rows.append((stage, known, right, r.score, r.confidence))
    return rows


def table(rows, stage):
    known = [(ok, sc, cf) for st, kn, ok, sc, cf in rows if st == stage and kn]
    unknown = [(sc, cf) for st, kn, _, sc, cf in rows if st == stage and not kn]
    print(f"\nstage {stage}: {len(known)} known clips (cell: known correct), "
          f"{len(unknown)} unknown clips (cell: false-match rate)")
    print("MIN_SCORE \\ MIN_CONFIDENCE " + " ".join(f"{c:>12}" for c in CONFIDENCES))
    for ms in SCORES:
        cells = []
        for mc in CONFIDENCES:
            acc = np.mean([ok and sc >= ms and cf >= mc for ok, sc, cf in known])
            fm = np.mean([sc >= ms and cf >= mc for sc, cf in unknown])
            cells.append(f"{acc:.2f} / {fm:.2f}")
        print(f"{ms:>26} " + " ".join(f"{c:>12}" for c in cells))


def load_holdout():
    """{holdout id: audio} for the never-indexed songs (ids only need to be distinct here)."""
    rows = load_songs(config.ROOT / "data" / "holdout.csv")
    audio = {sid: load_audio(config.SONGS_DIR / row["filename"]) for sid, row in sorted(rows.items())}
    print(f"{len(audio)} holdout songs")
    return audio


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--stages", type=int, nargs="+", default=[1, 2, 3])
    p.add_argument("--clips", type=int, default=3)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--holdout", action="store_true", help="unknown clips from data/holdout.csv, not leave-one-out")
    args = p.parse_args()

    S.MIN_SCORE, S.MIN_CONFIDENCE = 0, 0.0           # collect raw answers; thresholds are applied below
    rng = np.random.default_rng(args.seed)
    audio = load_all_songs()
    per_song = {sid: song_hashes(a) for sid, a in audio.items()}
    full_index = index_from_hashes(per_song)
    rows = collect(full_index, make_clips(audio, SWEEP_SPEEDS, args.clips, 10.0, rng), args.stages, known=True)
    if args.holdout:
        rows += collect(full_index, make_clips(load_holdout(), SWEEP_SPEEDS, max(1, args.clips - 1), 10.0, rng),
                        args.stages, known=False)
    for left_out in ([] if args.holdout else audio):
        index = index_from_hashes({s: h for s, h in per_song.items() if s != left_out})
        clips = make_clips({left_out: audio[left_out]}, SWEEP_SPEEDS, max(1, args.clips - 1), 10.0, rng)
        rows += collect(index, clips, args.stages, known=False)
    for stage in args.stages:
        table(rows, stage)


if __name__ == "__main__":
    main()
