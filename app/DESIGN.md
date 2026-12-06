# App design (Reel Song Finder)

The look of `app/streamlit_app.py`, why it is this way, and what must not change. Written 2026-12-06 for the
redesign before the demo. Guidance came from the Hallmark (v2.0.0, MIT) and unslop (CC BY 4.0, Damir Sokolovsky)
design skills; they are installed locally, outside the repo.

## Rule zero: behaviour does not change

The redesign changes how things look, never what the app does. Every one of these stays exactly as it was:

- the public engine API only (`load_index`, `recognise`, `USING_STUB`), cached the same way
- inputs: file upload (mp3, wav, m4a, mp4) and microphone recording; an uploaded file wins when both are given
- plain matching = `recognise(stage=0)`, Reel mode = `stage=3`, side by side = both on the same clip
- clips under 1 s rejected, unreadable files reported, missing index reported, stub banner when `USING_STUB`
- result content: song title, film, year, language, detected speed, confidence, stage, speeds tried, query
  time, score, runner-up score; "No match" when nothing scored high enough
- "Play at normal speed" (`change_speed(audio, 1 / speed)`), hidden for no match or ~1.00x
- the three explanation plots (speed curve, match scatter, spectrogram) with the same data and captions

## Audit of the old screen (unslop signs, Hallmark floor)

| Sign | Where |
| --- | --- |
| Emoji as icons | page icon and title 🎵, tabs 📁 🎤, banner ⚠️, button ▶ |
| No system: Streamlit's red toggles and tabs, a blue progress bar, matplotlib's blue and red, Source Sans | everywhere |
| A tool squeezed into a narrow 704 px column; the answer sits below the fold | page layout |
| Heavy 700 headings; the song title is smaller than the section heads | title, "Result", "How it was found" |
| Middle-dot meta strings and em-dash labels ("0.94x — slowed", "Stage 3 · 56 speed(s) tried · …") | result card |
| Uneven spacing inside the card (caption, heading, caption, heading) | result card |
| Two toggles where one silently does nothing ("Reel mode" is ignored when "Side by side" is on) | mode controls |
| Side by side reads as two identical cards; no visual "fails vs works" | compare view |
| Default matplotlib: boxed axes, legend boxes, dashed red line, DejaVu Sans, white plots | `app/plots.py` |
| Uppercase banner label "STUB ENGINE" | stub warning |

## Direction

- **Product:** finds the song inside a sped-up, slowed or reverbed Reel and measures how far its speed was
  changed; shown live to examiners in the BTP demo.
- **Character:** exact, calm, nocturnal.
- **World:** a studio bench at night: a turntable's pitch fader and a spectrum analyser reading a clip.
- **Moments:** (1) the detected speed, set large in a measuring face on a pitch scale; (2) the three
  explanation charts, drawn with care in the same palette.
- **Signature:** the pitch scale: a ruler from 0.75x to 1.30x (the engine's speed range) with the original
  1.00x marked and the detected speed placed on it. It appears only in the result.

## System: Hallmark theme Console (`deal: manual`, app scope), light and dark

- **Themes:** both, switched from Streamlit's top-right menu (System / Light / Dark), which stays exactly as
  Streamlit ships it (Rerun, Clear cache, Print, Record screen, Deploy). Light is Console's "paper" colourway
  (warm paper `#faf8f4`, ink `#17130f`, amber `#a15c00`, cool `#116bb5`, every text colour 4.9:1 or more);
  dark is its "graphite" colourway below. Streamlit colours are in `[theme.light]` / `[theme.dark]`; the page's
  own CSS gives each token both values with `light-dark()`, so the result card follows a switch at once.
- **Charts are a dark instrument panel in both themes.** Streamlit does not rerun the script when the theme is
  switched (tested), so a matplotlib figure cannot follow it; drawing charts as inline SVG would follow it but
  loses Streamlit's fullscreen button on images. A dark panel reads well on the light page, like a scope.
- **Colour (dark):** graphite ground in three steps (`#06080b`, `#0d1013`, `#15191c`), ink `#eceff2`, secondary
  `#c3c8cc`, muted `#9da2a8`, hairlines `#2d3135` / `#484e54`. Two signals with fixed meanings:
  **amber `#f7b83d` = what the person controls** (selected mode, active tab, focus); **cool `#6ebcfc` = what
  the instrument measured** (speed marker, confidence, matched peaks, fitted line). Ok `#61cb7c` and bad
  `#f66d67` only for match / no match. Contrast: body text 7.4:1 or more, amber 10.8:1, cool 9.3:1.
- **Type:** Host Grotesk 400/500 for everything a person reads, and for the large detected speed (mono at 56 px
  spaced the decimal point too far out); Atkinson Hyperlegible Mono for the small numbers the engine measured
  (stats, scale labels, chart ticks, clip length). Fonts are bundled in `app/static/fonts/` (OFL), so
  the demo works offline. Headings 500, never bold; sentence case; no tracked capitals.
- **Surfaces:** 1 px hairline panels, 10 px radius (6 px on controls), no shadows, no gradients, no glow.
- **Motion:** none added.

## Layout

- Wide page capped at 1200 px, below Streamlit's own top bar and menu. A slim header (name and one line on what
  it does).
- Two columns on desktop: **Clip** (mode, upload / record, the clip player) on the left, **Result** on the
  right, so the answer appears beside the input without scrolling. Phones stack them.
- Empty state in the result column before a clip is given: what will appear and the one action that fills it.
- One mode control (Plain matching / Reel mode / Side by side) replaces the two toggles. Same three
  behaviours, no dead combination.
- "How it was found" spans the full width below: each tab shows its chart with its explanation beside it.

## Files

| File | What |
| --- | --- |
| `.streamlit/config.toml` | Streamlit light and dark themes (colours, fonts, radius), static serving for the fonts |
| `app/static/fonts/` | Host Grotesk and Atkinson Hyperlegible Mono (TTF + OFL licences) |
| `app/theme.py` | the charts' colour tokens (graphite) and the font paths |
| `app/style.css` | Hallmark stamp, `:root` tokens and the few classes the result card needs |
| `app/components.py` | small functions that return the result card, pitch scale and empty-state HTML |
| `app/plots.py` | same three figures, restyled; same function names and inputs |
| `app/streamlit_app.py` | same logic, new layout |

Run from the repo root (`streamlit run app/streamlit_app.py`) so Streamlit finds `.streamlit/config.toml`.

## Checked (2026-12-06)

Screenshots at 1440 and 390 px, in the light and the dark theme, of every state: empty, result, each plot tab, play at normal speed, side by
side, plain no match, side by side with plain failing (a wrapper that makes stage 0 miss), clip too short.
switching the theme from the menu with a result on screen recolours the card at once; `pytest` passes; the app loads headless on the stub and on the real engine; all three modes switch without
errors. Not checkable here: the live microphone (same code path as before, only moved) and the real songs
(the dataset zip was not on this machine).
