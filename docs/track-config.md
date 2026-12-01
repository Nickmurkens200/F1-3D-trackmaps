# Track config format (`tracks/<NN-slug>/track.toml`)

Every track folder holds:

- `track.toml` – this config (input for the Rust generator `trackgen`)
- `source.md` – where the data came from, licences and attribution
- `track.glb` – generated low-poly 3D map (output)
- `index.html` – WebXR viewer (output, open in a VR headset browser)

```toml
slug        = "silverstone"            # folder slug without number
name        = "Silverstone Circuit"
grand_prix  = "British Grand Prix"
round       = 10                       # folder number
country     = "United Kingdom"
city        = "Silverstone"
layout_year = 2026                     # the newest layout this config describes
length_km   = 5.891                    # official lap length of the current layout
turns       = 18
center      = [52.0733, -1.0147]       # lat, lon of circuit centre
# Area to model: whole circuit + ~250 m margin (south, west, north, east)
bbox        = [52.0590, -1.0350, 52.0880, -0.9950]
# OSM way ids of the current GP layout (highway=raceway). Leave [] to auto-detect.
raceway_way_ids = []
start_finish = [52.0786, -1.0169]      # lat, lon of the start/finish line
direction   = "clockwise"              # or "anticlockwise"

[sketchfab]                            # newest downloadable layout model, reference only
uid     = "bbaf4b12d5244c76998fd44f771fc0b3"
title   = "Silverstone Circuit 2024 layout"
author  = "Tyler_Dave"
license = "CC Attribution"
url     = "https://sketchfab.com/3d-models/bbaf4b12d5244c76998fd44f771fc0b3"

# Real-life colours (hex). Researched from current photos / official sources.
[colors]
asphalt         = "#3b3d42"
kerb            = ["#d0202a", "#ffffff"]   # alternating kerb stripes
kerb_alt        = ["#1f6fd1", "#ffffff"]   # optional second kerb scheme ([] if none)
runoff_paint    = ["#1f5fb4"]              # painted asphalt run-off colours ([] if none)
gravel          = "#c9b48a"
grass           = "#4f7d32"
barrier_armco   = "#c8ccd0"
barrier_tecpro  = ["#d0202a", "#ffffff", "#1f5fb4", "#111111"]  # sponsor / tecpro stripes
wall_concrete   = "#d9d6cf"
fence           = "#9aa0a6"
grandstand_seat = "#1f4fa0"
grandstand_roof = "#e8e8e8"
pit_building    = "#ffffff"
pit_roof        = "#d9d9d9"
start_line      = "#ffffff"
water           = "#3f6f8f"

[notes]
text = "Free text: special features (e.g. Wing building, tunnels, bridges, banking)."
