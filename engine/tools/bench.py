"""Engine benchmark on the real songs: accuracy, speed error and time per stage (Person A's tuning tool).

    python -m engine.tools.bench                                   # defaults: all stages, B's sweep speeds
    python -m engine.tools.bench --stages 2 3 --clips 3 --by-speed
    python -m engine.tools.bench --set HASH_F1_STEP=0.01 --set MIN_SCORE=15
    python -m engine.tools.bench --unknown                         # leave-one-out: false-match scores

It never touches data/index.pkl: the index is built in memory from songs.csv with the current settings
(after --set overrides). Clips are cut like Person B's generator: `length * speed` seconds from a random
start (random sub-frame phase, as for real clips), then common.audio.change_speed. A clip counts as correct
when the song is right AND the speed error is below 1% (CONTRACT §4). Stage 0 is only expected to be right
at speed 1.0. Results go in engine/docs/EXPERIMENTS.md by hand.
"""
import argparse
import time

import numpy as np

import config
from common.audio import change_speed, duration_s, excerpt, load_audio
from common.songs import load_songs
from engine import settings as S
from engine.index import index_from_hashes, song_hashes

try:                                    # the search module is renamed when it goes live (ADR-14)
    from engine.search import recognise
except ImportError:
    from engine.search_wip import recognise

SWEEP_SPEEDS = [0.8, 0.873, 0.9, 1.0, 1.1, 1.133, 1.217, 1.25]


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--stages", type=int, nargs="+", default=[0, 1, 2, 3])
    p.add_argument("--speeds", type=float, nargs="+", default=SWEEP_SPEEDS)
    p.add_argument("--clips", type=int, default=3, help="random clips per song and speed")
    p.add_argument("--length", type=float, default=10.0, help="clip length in seconds (after the speed change)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--set", action="append", default=[], metavar="KNOB=VALUE",
                   help="override an engine.settings knob (not the derived grid constants)")
    p.add_argument("--by-speed", action="store_true", help="also print one line per (stage, speed)")
    p.add_argument("--unknown", action="store_true",
                   help="leave-one-out: index all songs but one, query that one (every answer should be None)")
    return p.parse_args()


def apply_overrides(pairs):
    """--set KNOB=VALUE, converted to the knob's current type."""
    for item in pairs:
        name, value = item.split("=", 1)
        if not hasattr(S, name):
            raise SystemExit(f"unknown setting {name}")
        setattr(S, name, type(getattr(S, name))(value))
        print(f"override {name} = {getattr(S, name)}")


def load_all_songs():
    rows = load_songs(config.SONGS_CSV)
    audio = {sid: load_audio(config.SONGS_DIR / row["filename"]) for sid, row in sorted(rows.items())
             if (config.SONGS_DIR / row["filename"]).exists()}
    print(f"{len(audio)} songs, {sum(duration_s(a) for a in audio.values()) / 60:.0f} min of audio")
    return audio


def make_clips(audio, speeds, n, length, rng):
    """[(song_id, true_speed, clip)]: `length * speed` s of song from a random start, then the speed change."""
    clips = []
    for sid, a in audio.items():
        for speed in speeds:
            for _ in range(n):
                span = length * speed
                start = rng.uniform(5.0, duration_s(a) - span - 5.0)
                clips.append((sid, speed, change_speed(excerpt(a, start, span), speed)))
    return clips


def run(index, clips, stages):
    """One row per (clip, stage): (stage, true_song, true_speed, result)."""
    rows = []
    for sid, speed, clip in clips:
        for stage in stages:
            rows.append((stage, sid, speed, recognise(clip, index, stage=stage)))
    return rows


def summarise(rows, by_speed):
    print(f"{'stage':>5} {'speed':>6} {'n':>4} {'correct':>8} {'song ok':>8} {'err med%':>8} {'err p90%':>8} "
          f"{'score p10':>9} {'score med':>9} {'runner max':>10} {'time med':>8}")
    groups = {}
    for stage, sid, speed, r in rows:
        groups.setdefault((stage, None), []).append((sid, speed, r))
        if by_speed:
            groups.setdefault((stage, speed), []).append((sid, speed, r))
    for (stage, speed), g in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1] or 0)):
        song_ok = np.array([r.song_id == sid for sid, _, r in g])
        err = np.array([100 * abs(r.speed - sp) / sp for _, sp, r in g])
        correct = song_ok & (err < 1.0)
        print(f"{stage:>5} {'all' if speed is None else speed:>6} {len(g):>4} {correct.mean():>8.2f} "
              f"{song_ok.mean():>8.2f} {np.median(err[song_ok]) if song_ok.any() else np.nan:>8.2f} "
              f"{np.percentile(err[song_ok], 90) if song_ok.any() else np.nan:>8.2f} "
              f"{np.percentile([r.score for *_, r in g], 10):>9.0f} "
              f"{np.median([r.score for *_, r in g]):>9.0f} {max(r.runner_up_score for *_, r in g):>10d} "
              f"{np.median([r.elapsed_s for *_, r in g]):>8.3f}")


def unknown_songs(audio, per_song, args, rng):
    """Leave-one-out: each song is queried against an index of the other songs."""
    print("leave-one-out: every answer should be 'No match'")
    print(f"{'stage':>5} {'n':>4} {'false matches':>13} {'score med':>9} {'score p95':>9} {'score max':>9}")
    rows = []
    for left_out in audio:
        index = index_from_hashes({s: h for s, h in per_song.items() if s != left_out})
        clips = make_clips({left_out: audio[left_out]}, args.speeds, args.clips, args.length, rng)
        rows += run(index, clips, args.stages)
    for stage in args.stages:
        g = [r for st, *_, r in rows if st == stage]
        scores = np.array([r.score for r in g])
        print(f"{stage:>5} {len(g):>4} {np.mean([r.song_id is not None for r in g]):>13.2f} "
              f"{np.median(scores):>9.0f} {np.percentile(scores, 95):>9.0f} {scores.max():>9d}")


def main():
    args = parse_args()
    apply_overrides(args.set)
    rng = np.random.default_rng(args.seed)
    audio = load_all_songs()
    t0 = time.perf_counter()
    per_song = {sid: song_hashes(a) for sid, a in audio.items()}
    print(f"index built in {time.perf_counter() - t0:.1f} s, "
          f"{sum(len(h) for h, _ in per_song.values()):,} hashes")
    if args.unknown:
        unknown_songs(audio, per_song, args, rng)
        return
    index = index_from_hashes(per_song)
    clips = make_clips(audio, args.speeds, args.clips, args.length, rng)
    summarise(run(index, clips, args.stages), args.by_speed)


if __name__ == "__main__":
    main()
