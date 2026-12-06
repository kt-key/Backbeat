"""Graphs and key numbers for the slides (task B5).

    python -m eval.plots                  # real-engine rows only -> results/figures/*.png + results/summary.md
    python -m eval.plots --stub-preview   # layout check with FAKE stub rows -> results/stub_preview/ (never commit)

Reads results/results.csv joined with data/queries.csv. Only rows with engine == "real" are used
(CONTRACT.md); --stub-preview exists only so the layout can be checked before the real engine is ready,
and stamps every figure "STUB - FAKE RESULTS".

Which recipe a clip belongs to is read from its queries.csv columns (see clip_recipe), so the
graphs also work for clips added later.

Figures (200 dpi, large fonts, one message each):
    1_buildup.png        accuracy and median query time per stage (two panels, same stages)
    2_accuracy_vs_speed  accuracy vs true speed, one line per stage, off-grid speeds marked
    3_robustness.png     stage 3 accuracy vs noise (SNR), reverb room size, clip length
    4_speed_error.png    median speed error (%) vs true speed, stages 1 and 3
    5_real_reels.png     accuracy per stage on real Reels / phone recordings, with counts
    6_false_matches.png  how often a never-indexed song is wrongly matched, per stage
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                      # write files only, no window
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402
import pandas as pd  # noqa: E402

import config  # noqa: E402

STAGE_NAMES = {0: "Stage 0: plain", 1: "Stage 1: resample search",
               2: "Stage 2: peak warping", 3: "Stage 3: + refinement"}
# One fixed colour per stage in every graph (colour-blind-checked palette, most important stage first)
STAGE_COLORS = {3: "#257de0", 2: "#f47230", 1: "#00b894", 0: "#f2a600"}
NEUTRAL = "#666666"           # reference lines and notes
TEXT = "#191919"
GRID = "#e5e5e5"
OFF_GRID_SPEEDS = [0.873, 1.133, 1.217]   # speeds that are NOT on config.SPEED_GRID
DPI = 200


# ---------------------------------------------------------------- data

def clip_recipe(q):
    """Which test a clip belongs to, from its queries.csv columns."""
    if q["song_id"] == -1:
        return "holdout"                         # never-indexed song, synthetic or real: a false-match test
    if q["source"] != "synthetic":
        return q["source"]                       # "reel" or "phone" of an indexed song
    if pd.notna(q["snr_db"]):
        return "noise"
    if pd.notna(q["reverb_room"]):
        return "reverb"
    if q["length_s"] < 9.5:
        return "length"
    return "speed"                               # clean 10 s clip: the speed sweep


def load_results(engine):
    """results.csv rows of one engine, with the clip's labels from queries.csv attached."""
    if not config.RESULTS_CSV.exists():
        raise SystemExit("results/results.csv not found: run python -m eval.run_eval first")
    res = pd.read_csv(config.RESULTS_CSV)
    res = res[res["engine"] == engine]
    if res.empty:
        raise SystemExit(f'no rows with engine == "{engine}" in results.csv'
                         + (" (the real engine has not been run yet; try --stub-preview)"
                            if engine == "real" else ""))
    queries = pd.read_csv(config.QUERIES_CSV)
    df = res.merge(queries, on="query_id", how="inner")
    df["recipe"] = df.apply(clip_recipe, axis=1)
    df["correct"] = df["correct"].astype(int)
    return df


def accuracy_pct(rows):
    return 100.0 * rows["correct"].mean()


# ---------------------------------------------------------------- shared drawing helpers

def setup_style():
    plt.rcParams.update({
        "font.size": 16, "axes.titlesize": 20, "axes.labelsize": 17,
        "xtick.labelsize": 15, "ytick.labelsize": 15, "legend.fontsize": 14,
        "axes.edgecolor": GRID, "axes.labelcolor": TEXT, "text.color": TEXT,
        "xtick.color": NEUTRAL, "ytick.color": NEUTRAL,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 1,
        "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
        "lines.linewidth": 2.5, "lines.markersize": 9,
        "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round",
    })


def bar_chart(ax, labels, values, colors, fmt="{:.0f}%"):
    """Columns with their value written on top (in text colour, not the bar colour)."""
    x = range(len(labels))
    bars = ax.bar(x, values, width=0.6, color=colors, edgecolor="white", linewidth=2)
    for b, v in zip(bars, values):
        ax.annotate(fmt.format(v), (b.get_x() + b.get_width() / 2, b.get_height()),
                    xytext=(0, 5), textcoords="offset points", ha="center", va="bottom",
                    fontsize=15, color=TEXT)
    ax.set_xticks(list(x), labels)


def label_line_ends(ax, ends, min_gap):
    """Write each line's name just right of its last point, nudging labels apart so they don't overlap.
    ends = [(x, y, text)]."""
    ends = sorted(ends, key=lambda e: e[1])
    placed = []
    for x, y, text in ends:
        if placed and y - placed[-1] < min_gap:
            y = placed[-1] + min_gap
        placed.append(y)
        ax.annotate(text, (x, y), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=13, color=TEXT)


def mark_off_grid(ax):
    """Faint vertical lines at the off-grid speeds, labelled once."""
    for s in OFF_GRID_SPEEDS:
        ax.axvline(s, color=NEUTRAL, linewidth=1, alpha=0.35, zorder=0)
    ax.annotate("off-grid speeds", (OFF_GRID_SPEEDS[0], 1.0), xycoords=("data", "axes fraction"),
                xytext=(4, -4), textcoords="offset points", va="top", fontsize=12, color=NEUTRAL)


def save(fig, out_dir, name, stub):
    if stub:
        fig.text(0.5, 0.5, "STUB - FAKE RESULTS", ha="center", va="center", rotation=20,
                 fontsize=60, color="#ec4647", alpha=0.25, weight="bold")
    fig.tight_layout()
    fig.savefig(out_dir / name, dpi=DPI)
    plt.close(fig)
    print(f"  wrote {(out_dir / name).relative_to(config.ROOT)}")


def stages_in(rows):
    return sorted(rows["stage"].unique())


# ---------------------------------------------------------------- the six graphs

def plot_buildup(df, out_dir, stub):
    """1. Accuracy and median time per stage, on the SAME clips for every stage
    (stage 1 may have been run on a subset with --limit)."""
    d = df[df["recipe"].isin(["speed", "noise", "reverb", "length"])]
    stages = stages_in(d)
    common = set.intersection(*(set(d.loc[d["stage"] == s, "query_id"]) for s in stages))
    d = d[d["query_id"].isin(common)]
    acc = [accuracy_pct(d[d["stage"] == s]) for s in stages]
    med_time = [d.loc[d["stage"] == s, "elapsed_s"].median() for s in stages]
    labels = [f"Stage {s}" for s in stages]
    colors = [STAGE_COLORS[s] for s in stages]

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.5))
    bar_chart(a1, labels, acc, colors)
    a1.set_ylim(0, 110)
    a1.set_ylabel("Songs recognised (%)")
    a1.set_title("Accuracy")
    bar_chart(a2, labels, med_time, colors, fmt="{:.2f} s")
    a2.set_yscale("log")
    a2.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))   # 0.1 / 1 / 10, not 10^0
    a2.set_ylim(top=max(med_time) * 4)
    a2.set_ylabel("Median time per clip (s, log scale)")
    a2.set_title("Speed of recognition")
    message = "Speed search recognises sped-up clips"
    if 1 in stages and 3 in stages:                       # the headline: stage 3 vs the brute-force baseline
        t1, t3 = med_time[stages.index(1)], med_time[stages.index(3)]
        message += f"; stage 3 is {t1 / t3:.0f}x faster than stage 1"
    fig.suptitle(f"{message}  (same {len(common)} synthetic clips)", fontsize=17, color=NEUTRAL)
    save(fig, out_dir, "1_buildup.png", stub)


def plot_accuracy_vs_speed(df, out_dir, stub):
    """2. Accuracy at each true speed, clean 10 s clips, one line per stage."""
    d = df[df["recipe"] == "speed"]
    fig, ax = plt.subplots(figsize=(13, 7))
    ends = []
    for s in stages_in(d):
        by_speed = d[d["stage"] == s].groupby("true_speed")["correct"].mean() * 100
        ax.plot(by_speed.index, by_speed.values, "-o", color=STAGE_COLORS[s], label=STAGE_NAMES[s],
                markeredgecolor="white", markeredgewidth=2)
        ends.append((by_speed.index[-1], by_speed.values[-1], f"Stage {s}"))
    label_line_ends(ax, ends, min_gap=5)
    mark_off_grid(ax)
    ax.axvline(1.0, color=NEUTRAL, linewidth=1, alpha=0.6, zorder=0)
    ax.set_xlim(0.73, 1.37)
    ax.set_ylim(-3, 108)
    ax.set_xlabel("True speed of the clip (1.0 = original, <1 slowed, >1 sped up)")
    ax.set_ylabel("Songs recognised (%)")
    ax.set_title("Speed search keeps accuracy high far from 1.0x", pad=45)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4, frameon=False, fontsize=13,
              handlelength=1.5, columnspacing=1.2)          # one row above the plot, off the data
    save(fig, out_dir, "2_accuracy_vs_speed.png", stub)


def plot_robustness(df, out_dir, stub, stage=3):
    """3. Stage-3 accuracy under noise, reverb and short clips, each next to its clean reference."""
    d = df[df["stage"] == stage]
    clean = d[d["recipe"] == "speed"]
    panels = []

    # noise at 1.25x: clean 10 s 1.25x clips are the "no noise" reference
    noise = d[d["recipe"] == "noise"]
    if not noise.empty:
        snrs = sorted(noise["snr_db"].unique(), reverse=True)
        panels.append(("Background noise (1.25x)", "Signal-to-noise ratio (dB)",
                       ["clean"] + [f"{s:.0f}" for s in snrs],
                       [accuracy_pct(clean[clean["true_speed"] == 1.25])]
                       + [accuracy_pct(noise[noise["snr_db"] == s]) for s in snrs]))
    # reverb at 0.80x: clean 0.80x clips are the "no reverb" reference
    reverb = d[d["recipe"] == "reverb"]
    if not reverb.empty:
        rooms = sorted(reverb["reverb_room"].unique())
        panels.append(('"Slowed + reverb" (0.80x)', "Reverb room size",
                       ["none"] + [f"{r:g}" for r in rooms],
                       [accuracy_pct(clean[clean["true_speed"] == 0.80])]
                       + [accuracy_pct(reverb[reverb["reverb_room"] == r]) for r in rooms]))
    # length at 1.25x: the 10 s point is the clean 1.25x speed-sweep clip
    length = d[d["recipe"] == "length"]
    if not length.empty:
        lengths = sorted(length["length_s"].round().unique())
        panels.append(("Clip length (1.25x)", "Clip length (s)",
                       [f"{l:.0f}" for l in lengths] + ["10"],
                       [accuracy_pct(length[length["length_s"].round() == l]) for l in lengths]
                       + [accuracy_pct(clean[clean["true_speed"] == 1.25])]))
    if not panels:
        print("  3_robustness.png skipped: no noise / reverb / length clips")
        return

    fig, axes = plt.subplots(1, len(panels), figsize=(6 * len(panels), 6.5), sharey=True)
    axes = [axes] if len(panels) == 1 else axes
    for ax, (title, xlabel, labels, values) in zip(axes, panels):
        bar_chart(ax, labels, values, [STAGE_COLORS[stage]] * len(values))
        ax.set_title(title, fontsize=18)
        ax.set_xlabel(xlabel)
        ax.set_ylim(0, 110)
    axes[0].set_ylabel("Songs recognised (%)")
    fig.suptitle(f"How robust is stage {stage}?", fontsize=20)
    save(fig, out_dir, "3_robustness.png", stub)


def plot_speed_error(df, out_dir, stub, stages=(1, 3)):
    """4. Median speed error at each true speed (only clips where the song was right)."""
    d = df[(df["recipe"] == "speed") & (df["correct"] == 1) & df["stage"].isin(stages)]
    if d.empty:
        print("  4_speed_error.png skipped: no stage 1 / 3 rows")
        return
    fig, ax = plt.subplots(figsize=(13, 7))
    ends = []
    for s in stages_in(d):
        err = d[d["stage"] == s].groupby("true_speed")["speed_err_pct"].median()
        ax.plot(err.index, err.values, "-o", color=STAGE_COLORS[s], label=STAGE_NAMES[s],
                markeredgecolor="white", markeredgewidth=2)
        ends.append((err.index[-1], err.values[-1], f"Stage {s}"))
    top = max(1.2, d["speed_err_pct"].quantile(0.95) * 1.2)
    label_line_ends(ax, ends, min_gap=top * 0.05)
    ax.axhline(1.0, color=NEUTRAL, linewidth=1.5, linestyle=(0, (4, 3)))
    ax.annotate("1% target", (0.75, 1.0), xytext=(0, 5), textcoords="offset points",
                fontsize=13, color=NEUTRAL)
    mark_off_grid(ax)
    ax.set_xlim(0.73, 1.37)
    ax.set_ylim(-top * 0.03, top)                           # lift 0 off the axis so a 0% line shows
    ax.set_xlabel("True speed of the clip")
    ax.set_ylabel("Median speed error (%)")
    ax.set_title("Refinement (stage 3) measures speed between grid steps")
    ax.legend(loc="upper right", frameon=False)
    save(fig, out_dir, "4_speed_error.png", stub)


def plot_real_reels(df, out_dir, stub):
    """5. Accuracy on real clips, one panel per source, with the number of clips under each bar."""
    sources = [s for s in ("reel", "phone") if (df["recipe"] == s).any()]
    if not sources:
        print("  5_real_reels.png skipped: no reel / phone clips yet (python -m data.add_reels)")
        return
    titles = {"reel": "Real Reels / Shorts", "phone": "Phone-speaker recordings"}
    fig, axes = plt.subplots(1, len(sources), figsize=(7.5 * len(sources), 6.5), sharey=True)
    axes = [axes] if len(sources) == 1 else axes
    for ax, src in zip(axes, sources):
        d = df[df["recipe"] == src]
        stages = stages_in(d)
        labels = [f"Stage {s}\n(n={len(d[d['stage'] == s])})" for s in stages]
        bar_chart(ax, labels, [accuracy_pct(d[d["stage"] == s]) for s in stages],
                  [STAGE_COLORS[s] for s in stages])
        ax.set_title(titles[src])
        ax.set_ylim(0, 110)
    axes[0].set_ylabel("Songs recognised (%)")
    fig.suptitle("Real clips of indexed songs\n(speed labels measured by chroma matching)", fontsize=15,
                 color=NEUTRAL)
    save(fig, out_dir, "5_real_reels.png", stub)


def plot_false_matches(df, out_dir, stub):
    """6. Share of never-indexed (holdout) clips that were matched to some song anyway. Lower = better."""
    d = df[df["recipe"] == "holdout"]
    if d.empty:
        print("  6_false_matches.png skipped: no holdout clips")
        return
    stages = stages_in(d)
    rates = [100 - accuracy_pct(d[d["stage"] == s]) for s in stages]
    fig, ax = plt.subplots(figsize=(10, 6.5))
    bar_chart(ax, [f"Stage {s}" for s in stages], rates, [STAGE_COLORS[s] for s in stages])
    ax.set_ylim(0, max(rates + [10]) * 1.2)
    ax.set_ylabel("Wrongly matched (%)")
    ax.set_title("Songs NOT in the index: false matches (lower is better)")
    ax.text(0.99, 0.97, f"{d['query_id'].nunique()} holdout clips", transform=ax.transAxes,
            ha="right", va="top", fontsize=13, color=NEUTRAL)
    save(fig, out_dir, "6_false_matches.png", stub)


# ---------------------------------------------------------------- summary.md

def md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def pct(rows):
    return f"{accuracy_pct(rows):.1f}% ({rows['correct'].sum()}/{len(rows)})" if len(rows) else "-"


def write_summary(df, path, engine):
    """Key numbers for the slides, one table per question."""
    indexed = df[df["recipe"].isin(["speed", "noise", "reverb", "length"])]
    out = [f"# Evaluation summary (engine = {engine})", "",
           "Generated by `python -m eval.plots`. Accuracy = correct song; "
           "speed error = median over correctly recognised clips.", ""]

    rows = []
    for s in stages_in(df):
        d = indexed[indexed["stage"] == s]
        ok = d[d["correct"] == 1]
        rows.append([STAGE_NAMES[s], pct(d),
                     f"{ok['speed_err_pct'].median():.2f}" if len(ok) else "-",
                     f"{d['elapsed_s'].median():.3f}" if len(d) else "-"])
    out += ["## All synthetic clips of indexed songs", "",
            md_table(["Stage", "Accuracy", "Median speed error %", "Median time s"], rows), ""]

    speed = df[df["recipe"] == "speed"]
    off = speed["true_speed"].round(3).isin(OFF_GRID_SPEEDS)
    rows = [[STAGE_NAMES[s], pct(speed[(speed["stage"] == s) & (speed["true_speed"] == 1.0)]),
             pct(speed[(speed["stage"] == s) & (speed["true_speed"] != 1.0)]),
             pct(speed[(speed["stage"] == s) & off])] for s in stages_in(speed)]
    out += ["## Speed sweep (clean 10 s clips)", "",
            md_table(["Stage", "At 1.0x", "All other speeds", "Off-grid speeds only"], rows), ""]

    s3 = df[df["stage"] == 3]
    rows = [[f"noise, SNR {v:g} dB", pct(s3[(s3["recipe"] == "noise") & (s3["snr_db"] == v)])]
            for v in sorted(s3.loc[s3["recipe"] == "noise", "snr_db"].unique(), reverse=True)]
    rows += [[f"reverb, room {v:g}", pct(s3[(s3["recipe"] == "reverb") & (s3["reverb_room"] == v)])]
             for v in sorted(s3.loc[s3["recipe"] == "reverb", "reverb_room"].unique())]
    rows += [[f"length {v:.0f} s", pct(s3[(s3["recipe"] == "length") & (s3["length_s"].round() == v)])]
             for v in sorted(s3.loc[s3["recipe"] == "length", "length_s"].round().unique())]
    if rows:
        out += ["## Robustness (stage 3)", "", md_table(["Condition", "Accuracy"], rows), ""]

    real_holdout = (df["recipe"] == "holdout") & (df["source"] != "synthetic")
    rows = [[STAGE_NAMES[s]] + [pct(df[(df["recipe"] == src) & (df["stage"] == s)])
                                for src in ("reel", "phone", "holdout")]
            + [pct(df[real_holdout & (df["stage"] == s)])] for s in stages_in(df)]
    out += ["## Real clips and false matches", "",
            "Real Reels / phone = clips of indexed songs. Holdout = share of never-indexed clips (synthetic and "
            "real) correctly left unmatched; the last column is the real uploads among them.", "",
            md_table(["Stage", "Real Reels", "Phone recordings", "Holdout (no match)", "of which real"], rows), ""]
    path.write_text("\n".join(out), encoding="utf-8")
    print(f"  wrote {path.relative_to(config.ROOT)}")


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="Graphs and summary from results/results.csv")
    ap.add_argument("--stub-preview", action="store_true",
                    help="use the FAKE stub rows, write to results/stub_preview/ (layout check only)")
    args = ap.parse_args()

    engine = "stub" if args.stub_preview else "real"
    out_dir = config.ROOT / "results" / "stub_preview" if args.stub_preview else config.FIGURES_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    df = load_results(engine)
    print(f"{len(df)} result rows (engine = {engine}), {df['query_id'].nunique()} clips")

    setup_style()
    for plot in (plot_buildup, plot_accuracy_vs_speed, plot_robustness,
                 plot_speed_error, plot_real_reels, plot_false_matches):
        plot(df, out_dir, args.stub_preview)
    summary = out_dir / "summary.md" if args.stub_preview else config.ROOT / "results" / "summary.md"
    write_summary(df, summary, engine)


if __name__ == "__main__":
    main()
