"""Public engine API. Everyone else imports ONLY these names:

    from engine import build_index, load_index, recognise, RecognitionResult, USING_STUB

Real implementation: engine/index.py (build_index, load_index) and engine/search.py (recognise),
written by Person A. Until engine/search.py exists, or when the environment variable
RS_USE_STUB=1 is set, the stand-in from engine/stub.py is used instead.
Import errors in the real engine are NOT hidden: if search.py exists, it must import cleanly.
"""
import os
from pathlib import Path

from .types import RecognitionResult

_REAL_AVAILABLE = (Path(__file__).parent / "search.py").exists()
USING_STUB = os.environ.get("RS_USE_STUB") == "1" or not _REAL_AVAILABLE

if USING_STUB:
    from .stub import build_index, load_index, recognise
else:
    from .index import build_index, load_index
    from .search import recognise

__all__ = ["build_index", "load_index", "recognise", "RecognitionResult", "USING_STUB"]
