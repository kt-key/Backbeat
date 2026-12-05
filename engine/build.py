"""Build data/index.pkl from data/songs.csv:

    python -m engine.build

Same as `python -m engine.index`, but without Python's runpy warning ("'engine.index' found in sys.modules
..."), which appears because engine/__init__.py already imports engine.index once the real engine is live.
"""
from engine.index import build_index

if __name__ == "__main__":      # Windows starts pool workers by re-importing this file: build only once
    build_index()
