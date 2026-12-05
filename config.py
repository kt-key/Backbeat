"""Shared conventions for every module. FROZEN: change only with agreement of all three.

Engine tuning knobs (peak box size, target zone, score thresholds) do NOT live here;
they live in engine/settings.py, owned by Person A.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# ---- Audio convention -------------------------------------------------------
# Every function that passes audio around uses: mono, float32, values in [-1, 1],
# sampled at SAMPLE_RATE. Use common.audio.load_audio() to get this format.
SAMPLE_RATE = 22050

# ---- Speed convention -------------------------------------------------------
# speed = how many times faster the clip plays than the original song.
#   1.25 -> sped up (clip is shorter, pitch is higher)
#   0.80 -> slowed down (clip is longer, pitch is lower)
# A 10 s piece of the original becomes 10 / speed seconds long.
# common.audio.change_speed(audio, speed) produces exactly this.
SPEED_MIN = 0.75
SPEED_MAX = 1.30
SPEED_STEP = 0.01
SPEED_GRID = [round(SPEED_MIN + i * SPEED_STEP, 4)
              for i in range(int(round((SPEED_MAX - SPEED_MIN) / SPEED_STEP)) + 1)]

# ---- Paths --------------------------------------------------------------------
SONGS_CSV = ROOT / "data" / "songs.csv"          # reference songs (committed)
SONGS_DIR = ROOT / "data" / "songs"              # song audio (NOT committed, shared via Drive)
QUERIES_CSV = ROOT / "data" / "queries.csv"      # test clip labels (committed)
QUERIES_DIR = ROOT / "data" / "queries"          # test clip audio (NOT committed)
REELS_DIR = ROOT / "data" / "reels"              # real Reels clips (NOT committed)
INDEX_PATH = ROOT / "data" / "index.pkl"         # fingerprint index built by engine (NOT committed)
RESULTS_CSV = ROOT / "results" / "results.csv"   # evaluation output (committed)
FIGURES_DIR = ROOT / "results" / "figures"       # graphs for slides (committed)
