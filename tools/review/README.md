# Circuit review tooling

Run from the repository root. Needs Node + Playwright (Chromium) and Python 3 with numpy, scipy and matplotlib.

| Step | Command | Output |
|---|---|---|
| 1. What the app builds | `node tools/review/dump.js [slug ...]` | `review/<slug>/world.json` (track samples, heights, barrier runs and types, poles, kerb zones, island, OSM raceway lines) |
| 2. Real F1 car positions | `python3 tools/review/f1data.py <slug> ...` | `review/<slug>/f1.json` (OpenF1 2023–2026: fastest qualifying laps, race positions, pit-lane cluster, fit to the app frame) |
| 3. Review + validation | `python3 tools/review/review.py <slug> ...` | `review/<slug>/topdown.png`, `elevation.png`, `validation.json` |

No slug for `dump.js` = all circuits. Downloads are cached in `cache/openf1/` (not committed).

## What `validation.json` reports
- **elevation**: min/max/range, max grade (%), largest grade change between neighbouring samples (bumps/dips) and where,
  steps > 25 cm, spikes > 30 cm against a ±20 m median, the step where the lap closes, and the difference against every height source
  (terrain DEM, Sketchfab reference model, F1 car Z).
- **layout**: F1 fit (rotation, scale, mirror, residuals), distance from the project centre line to the real F1 racing line, and the
  sections where the project track is more than (half width + 2 m) away from where the cars drive.
- **barriers**: runs that cross the track surface, runs closer than 0.8 m to the track edge, runs that cross the pit lane / pit openings
  (F1 pit-lane positions away from the race track), the number of poles and how many stand alone (not on a fence run), floodlight poles.

The app's coordinate frame: metres, x = east, z = south, y = up; the lap starts at the start/finish line; `W` is the half track width.
