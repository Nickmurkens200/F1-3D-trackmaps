# Albert Park Circuit (Melbourne) – data sources

## Geometry – OpenStreetMap
- Data © OpenStreetMap contributors, licensed under the Open Database Licence (ODbL) 1.0 – https://www.openstreetmap.org/copyright
- Retrieved 2026-12-01 via the OSM API (`/api/0.6/map` for bbox 144.958,-37.864,144.980,-37.836; the Overpass mirror timed out).
- Circuit relation: **280443** "Albert Park Circuit" (`type=circuit`, `highway=raceway`, `sport=motor`).
  `raceway_way_ids` are its 31 way members: 30 forward members forming the GP loop
  (computed centreline length ≈ 5.31 km vs. official 5.278 km) plus pit lane way 28119448 (role `pit_lane`, ≈ 0.71 km).
- Start/finish: node 9123374386 (`raceway=start-finish`) at -37.85006, 144.96898.
- Landmark coordinates in `notes.text` are centroids of OSM features (Albert Park Lake relation 346429,
  Lakeside Stadium relation 15400771, MSAC way 15867023, Pit Building 1–6 ways 993669986, 321789097, 321789093,
  321789092, 321789094, 321789095, etc.).

## Layout facts
- 5.278 km, 14 turns, clockwise – layout since the 2022 reprofile (old T9/T10 chicane removed); 2025 added
  negative kerbs and gravel extended to the kerb edge at T6/T7. Reported unchanged for 2026 (only DRS → "Straight Mode" zones changed).
  Refs: formula1.com 2026 circuit guide; f1technical.net "What has changed at Albert Park for 2026?"; autosport/motorsport.com
  "Australian GP track tweaked after heavy 2024 crashes".

## Sketchfab reference model
- "Albert Park Circuit Melbourne 2018 layout" by **Tyler_Dave**, licence **CC Attribution 4.0** (CC BY),
  https://sketchfab.com/3d-models/98baf7817404430f9caaa5cee7a1c7a7 (not downloaded).
- This is the newest downloadable Albert Park model found (queries: "albert park", "albert park layout", "Albert Park Circuit",
  "melbourne circuit", "melbourne grand prix", "melbourne f1", "australia grand prix", "albert park 2025/2026").
  **Caveat:** it shows the pre-2022 layout (with the T9/T10 chicane); use only as a visual/style reference, not for geometry.
  "melbourne circuit" by amogusstrikesback2 is an in-game fictional track and was rejected.

## Colours (approximate; based on press reports and general photo knowledge)
- Kerbs red/white; track-edge markings: Albert Park's traditional yellow lines / green-and-yellow markings were repainted
  for 2025 at the FIA's request to "white with a blue outline" (Speedcafe "Albert Park loses its iconic look", Pitpass
  "Albert Park to lose iconic kerb markings", Motorsport Week 2025-02-05). `runoff_paint` therefore lists blue plus the
  historic green verge paint – the extent of remaining green paint is uncertain.
- Gravel: light sandy traps (T6/T7 gravel extended 2025) – estimated from race photos.
- Grass: parkland grass in March (late summer), somewhat dry – estimate.
- Barriers/walls: temporary concrete blocks with debris fencing and F1 trackside branding (Rolex green, white, F1 red,
  black); TecPro installed e.g. at T12 (2017) and realigned later. Exact colours not documented – estimate.
- Grandstands: temporary scaffold stands named after drivers (Fangio/Piastri & Senna on the main straight, Brabham & Jones at T1/2,
  etc.); covered sections have white roofs. Seat colour not documented – dark blue-grey is an estimate.
- Pit building: 1995 building, light grey/white; `pit_roof` uses OSM `roof:colour=#D0CDC6` tagged on Pit Building 1–6.
- Water: Albert Park Lake, shallow grey-green – estimate.

## Caveats
- The circuit runs on public roads tagged `highway=unclassified/tertiary/service`; auto-detecting `highway=raceway`
  ways will NOT find it – use the listed way ids or relation 280443. Four members carry only `disused:highway=raceway`
  (979723480, 1070446542, 784087846, 987030978) but are still current loop members.
- The old pit building was demolished from April 2026 (after the 2026 GP); a new building is due for 2028, with
  temporary facilities for 2027. OSM still maps the old Pit Building 1–6 footprints, which matches the 2026 race.
- Several press sites (speedcafe.com) could not be fetched directly; colour info relies on search-result summaries.
