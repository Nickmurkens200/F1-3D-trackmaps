# Hungaroring – sources

## Geometry
- OpenStreetMap, © OpenStreetMap contributors, licensed under ODbL 1.0 (https://www.openstreetmap.org/copyright).
  Retrieved 2026-12-01 via the OSM API 0.6 `map` call for bbox 19.236,47.572,19.264,47.592.
  - Circuit relation 284557 "Hungaroring" (type=circuit): ways 231328650 + 1333262244 (racing line, together 4367 m,
    official 4.381 km), pit lane way 231417580 ("Bokszutca").
  - Corner name nodes (Piquet, Mansell, Mogyoród, Buda, Pest, Duna, Alesi, Schumacher, Szisz, Senna, Hamilton, Forrás) taken from OSM.
  - Direction derived from the signed area of the closed loop (clockwise), consistent with the official layout.
- Length / turns: official F1 data (4.381 km, 14 turns); layout unchanged since the 2003 lengthening of the main straight.

## Sketchfab reference (not downloaded)
- "Hungaroring 2020 layout" by Tyler_Dave, CC Attribution 4.0, published 2026-07-24,
  https://sketchfab.com/3d-models/33392c9fe6884df6b696ab84053fd0c7 — chosen: only model explicitly of the current layout.
- Alternatives seen: "Hungaroring" by MattDoesBlender (CC BY, 2025-05-27, no description/date of layout,
  https://sketchfab.com/3d-models/185a115a331e4a7da27a84e42c94497f) and "Hungaroring" by SidewalkNZ
  (CC BY, tagged "F1 2010", i.e. old pit building, https://sketchfab.com/3d-models/e072c5e055d84d348f25d9c276fec5c7).

## Colour / facility references
- Kerbs red/white/green (Hungarian flag), red/white track-limit kerbs at T4, T11, T12; 2024 Senna tribute painted T6/T7 yellow/green (temporary):
  https://f1technical.net/news/25002 , https://speedcafe.com/officials-monitoring-f1-track-limits-in-hungary
- New pit building (36 race + 4 technical garages, 2,000-person VIP area, >340 m long) and new covered main grandstand (10,296 seats, 13,133 m²),
  two tunnels at either end of the straight, opened for the 2025 GP, interior completion by April 2026:
  https://hungaroring.hu/site/en/media/news/hungaroring-the-future-has-begun ,
  https://www.formula1.com/en/latest/article/hungaroring-provide-update-on-circuit-upgrades-ahead-of-2025-grand-prix.32HUGk7Bfe22SOoEx8EwyJ ,
  https://hungarytoday.hu/hungaroring-reopens-after-landmark-renovation/ , https://dvmgroup.com/en/references/projects/hungaroring ,
  https://hungaroring.hu/site/en/races/2025-formula-1-magyar-nagydij/new-grandstand-names
- Hex values are approximations picked from general race-weekend photography; no source states exact paint codes.

## Caveats
- Grandstand seat colour, run-off paint colour and the exact pit-building facade tone could not be confirmed from text sources
  (photo-site fetches were blocked); treat `grandstand_seat`, `runoff_paint`, `pit_building`, `pit_roof` as best estimates.
- OSM building footprints near the straight (way 123905481, grandstand way 230979479 "SG") may still show the pre-2025
  pit building / Super Gold grandstand rather than the new structures.
- `start_finish` is approximate (mid main straight, opposite the main grandstand); OSM has no tagged finish line.
- The Sketchfab model is labelled "2020" and tagged as ripped from Assetto Corsa: track layout matches, but its pit building
  predates the 2025 rebuild, and the CC BY claim of a ripped asset may not be legally sound — use as visual reference only.
