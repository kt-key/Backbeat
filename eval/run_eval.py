"""Evaluation runner (task B4): run the engine over every test clip and record the results.

    python -m eval.run_eval --stages 0 1 2 3            # everything in data/queries.csv
    python -m eval.run_eval --stages 1 --limit 300      # stage 1 is slow: a fixed random subset
    python -m eval.run_eval --source reel               # only the real Reels
    python -m eval.run_eval --fresh                     # throw away results.csv and start again

Writes one row per (query, stage) to results/results.csv (columns: common.schemas.RESULTS_COLUMNS).

Resumable: a (query, stage) pair that already has a row from the same engine ("stub" or "real")
is skipped, and every finished query is appended to the file at once, so an interrupted
overnight run just continues when you start it again. Rows from the stub engine are tagged
engine = "stub" and never count for the graphs; when the real engine arrives, every pair is
run again automatically because no "real" rows exist yet.

Uses only the public engine API, so nothing here changes when the real engine replaces the stub.
"""
import argparse
import csv
import os
import random
import time
from multiprocessing import Pool

import config
from common.audio import load_audio
from common.schemas import RESULTS_COLUMNS
from engine import USING_STUB, load_index, recognise

ENGINE = "stub" if USING_STUB else "real"
LIMIT_SEED = 2026     # --limit always picks the same random subset, so a resumed run agrees


# ---------------------------------------------------------------- choosing the work

def read_csv(path):
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def select_queries(queries, source, limit):
    """Filter by source, then (if limit) take a fixed random sample so every recipe is represented.
    The list is shuffled the same way every time and the first N are taken, so --limit 300
    contains the clips of an earlier --limit 100 run (no work is wasted when you raise it)."""
    if source:
        queries = [q for q in queries if q["source"] == source]
    if limit and limit < len(queries):
        queries = list(queries)
        random.Random(LIMIT_SEED).shuffle(queries)
        queries = queries[:limit]
    return queries


def pending_work(queries, stages, done):
    """[(query_row, [stages still to run])] for queries that have at least one stage left."""
    work = []
    for q in queries:
        todo = [s for s in stages if (q["query_id"], s) not in done]
        if todo:
            work.append((q, todo))
    return work


# ---------------------------------------------------------------- scoring one result

def score_result(q, stage, r):
    """Turn a RecognitionResult into a results.csv row (rules from CONTRACT.md)."""
    true_id = int(q["song_id"])
    pred_id = -1 if r.song_id is None else int(r.song_id)
    correct = pred_id == true_id                  # for holdout clips (true_id -1): correct = no match
    true_speed = float(q["true_speed"])
    if correct and true_id != -1:
        speed_err = round(100 * abs(r.speed - true_speed) / true_speed, 3)
    else:
        speed_err = ""                            # wrong song, or nothing to measure (holdout)
    return {
        "query_id": q["query_id"],
        "stage": stage,
        "engine": ENGINE,
        "pred_song_id": pred_id,
        "pred_speed": round(float(r.speed), 4),
        "score": int(r.score),
        "runner_up_score": int(r.runner_up_score),
        "confidence": round(float(r.confidence), 4),
        "correct": int(correct),
        "speed_err_pct": speed_err,
        "elapsed_s": round(float(r.elapsed_s), 4),
        "n_candidates": int(r.n_candidates),
    }


# ---------------------------------------------------------------- worker processes

_index = None    # each worker process loads the index once, in init_worker


def init_worker():
    global _index
    _index = load_index()


def run_query(job):
    """Load one clip and run every pending stage on it. Returns (query_id, rows, error message)."""
    q, stages = job
    try:
        audio = load_audio(config.ROOT / q["path"])
        rows = [score_result(q, s, recognise(audio, _index, stage=s)) for s in stages]
        return q["query_id"], rows, None
    except Exception as e:      # one bad clip must not stop an overnight run; it is retried next time
        return q["query_id"], [], f"{type(e).__name__}: {e}"


# ---------------------------------------------------------------- main

def print_summary(stages):
    """Accuracy, speed error and time per stage over ALL rows of this engine in results.csv."""
    rows = [r for r in read_csv(config.RESULTS_CSV) if r["engine"] == ENGINE]
    print(f"\nSummary for engine = {ENGINE} (all rows in results.csv):")
    print("stage  queries  accuracy  median speed err %  median time s")
    for s in stages:
        rs = [r for r in rows if int(r["stage"]) == s]
        if not rs:
            continue
        acc = sum(int(r["correct"]) for r in rs) / len(rs)
        errs = sorted(float(r["speed_err_pct"]) for r in rs if r["speed_err_pct"] != "")
        times = sorted(float(r["elapsed_s"]) for r in rs)
        med_err = f"{errs[len(errs) // 2]:.2f}" if errs else "-"
        print(f"{s:>5}  {len(rs):>7}  {acc:>8.1%}  {med_err:>18}  {times[len(times) // 2]:>13.3f}")


def main():
    ap = argparse.ArgumentParser(description="Run recognise() over data/queries.csv")
    ap.add_argument("--stages", type=int, nargs="+", default=[0, 1, 2, 3], choices=[0, 1, 2, 3])
    ap.add_argument("--limit", type=int, default=None, help="use a fixed random subset of N queries")
    ap.add_argument("--source", choices=["synthetic", "reel", "phone"], default=None)
    ap.add_argument("--workers", type=int, default=os.cpu_count(), help="processes (1 = no pool)")
    ap.add_argument("--fresh", action="store_true", help="delete results.csv first")
    args = ap.parse_args()

    if USING_STUB:
        print("*** STUB ENGINE: results are FAKE and tagged engine=stub (graphs ignore them) ***")
    if args.fresh and config.RESULTS_CSV.exists():
        config.RESULTS_CSV.unlink()

    queries = read_csv(config.QUERIES_CSV)
    if not queries:
        raise SystemExit("data/queries.csv is empty or missing: run python -m data.make_queries first")
    queries = select_queries(queries, args.source, args.limit)
    done = {(r["query_id"], int(r["stage"])) for r in read_csv(config.RESULTS_CSV)
            if r["engine"] == ENGINE}
    work = pending_work(queries, args.stages, done)
    print(f"{len(queries)} queries selected, {len(work)} with stages still to run "
          f"(stages {args.stages}, {args.workers} workers)")
    if not work:
        print_summary(args.stages)
        return

    config.RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    new_file = not config.RESULTS_CSV.exists()
    t0, failed = time.time(), []
    with open(config.RESULTS_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=RESULTS_COLUMNS)
        if new_file:
            writer.writeheader()
        if args.workers > 1:
            pool = Pool(args.workers, initializer=init_worker)
            results = pool.imap_unordered(run_query, work)
        else:
            pool = None
            init_worker()
            results = map(run_query, work)
        for i, (qid, rows, error) in enumerate(results, 1):
            if error:
                failed.append(qid)
                print(f"  {qid} failed: {error}")
            writer.writerows(rows)
            f.flush()                       # written at once: a crash loses at most the clips in flight
            if i % 50 == 0 or i == len(work):
                print(f"  {i}/{len(work)} queries done, {time.time() - t0:.0f} s")
        if pool:
            pool.close()
            pool.join()

    if failed:
        print(f"{len(failed)} queries failed (no rows written; they are retried on the next run)")
    print_summary(args.stages)


if __name__ == "__main__":
    main()
