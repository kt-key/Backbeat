"""Colour tokens for the charts (app/plots.py): the Hallmark "Console" theme, graphite colourway.

The charts are a dark instrument panel in both the light and the dark theme (Streamlit does not rerun
the script when the theme is switched, so a figure cannot follow it). The page itself takes its light
and dark colours from .streamlit/config.toml and the :root block of app/style.css (app/DESIGN.md).
Two signal colours with fixed meanings: ACCENT (amber) is what the person controls, COOL (blue) is
what the engine measured. Keep the dark values here in step with those two files.
"""
from pathlib import Path

# Surfaces: three steps of graphite, darkest first
PAPER_3 = "#06080b"     # deepest: spectrogram floor
PAPER = "#0d1013"       # page background
PAPER_2 = "#15191c"     # panels and cards

# Text
INK = "#eceff2"         # primary
INK_2 = "#c3c8cc"       # secondary
MUTED = "#9da2a8"       # captions, axis labels, meta

# Hairlines
RULE = "#2d3135"
RULE_2 = "#484e54"

# Signals
ACCENT = "#f7b83d"      # amber: a person's choice
COOL = "#6ebcfc"        # blue: a measurement
COOL_SOFT = "#142e43"
OK = "#61cb7c"
BAD = "#f66d67"

# Fonts bundled with the app (SIL Open Font License, see app/static/fonts/OFL-*.txt)
FONT_DIR = Path(__file__).resolve().parent / "static" / "fonts"
FONT_FILES = [
    "HostGrotesk-Regular.ttf", "HostGrotesk-Medium.ttf",
    "AtkinsonHyperlegibleMono-Regular.ttf", "AtkinsonHyperlegibleMono-Medium.ttf",
]
FONT_TEXT = "Host Grotesk"                 # what a person reads
FONT_MEASURED = "Atkinson Hyperlegible Mono"   # what the engine measured: speeds, times, ticks
