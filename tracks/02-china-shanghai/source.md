# Shanghai International Circuit – sources

## Geometry
- OpenStreetMap, © OpenStreetMap contributors, licensed under ODbL 1.0 (https://www.openstreetmap.org/copyright).
  Data fetched 2026-12-01 via `api.openstreetmap.org/api/0.6/map` (bbox 121.205,31.325,121.232,31.352); the Overpass mirror timed out.
- Circuit relation 2094941 "Shanghai International Circuit": GP loop way 156328670 (closed, 5.465 km measured vs 5.451 km official),
  pit lane ways 107371147 + 107371138, start node 1686043686.
- Excluded raceway ways: 107371139, 107371144, 156328684, 156346104, 107371142 (short-cut links for the shorter national/club layouts);
  329189199-329189204, 164317396/403/405, 158533892 (karting track and its links north of the circuit).
- Direction: node order of the loop goes west from the start line into the T1-2 snail and has a clockwise (negative signed area) orientation, matching the real clockwise racing direction.
- Length 5.451 km, 16 turns: formula1.com circuit page (https://www.formula1.com/en/racing/2026/china/circuit).

## Sketchfab reference
- "Shanghai International Circuit 2018 layout" by Tyler_Dave, CC Attribution,
  https://sketchfab.com/3d-models/4d3365f4de6442a5ae56e8807c518c4f (not downloaded).
  The GP layout has not changed since 2004, so the 2018 layout equals the 2026 layout.
- Rejected: "Shanghai International Circuit" by SidewalkNZ (ff6dc61a97e3467c9fb0940e144f36b7, CC-BY) – described as an "F1 2010" game rip, old and of unclear provenance.

## Colours
- Kerbs red/white: standard at Shanghai in TV footage; yellow sausage kerbs at T3/T11/T16 apexes per McLaren 2025 preview
  (https://www.mclaren.com/racing/formula-1/2025/chinese-grand-prix/) and Xinmin Evening News 2026-03-16 (T3 sausage kerb lowered to 50 mm).
- Asphalt: track fully resurfaced before the 2024/25 races (Autosport, https://www.autosport.com/f1/news/shanghai-works-to-remove-bumps-ahead-of-f1%20-return/10597829/; formula1.com circuit guide).
- Grasscrete strips around T2 (Motorsport Week 2017, https://motorsportweek.com/2017/04/06/14225).
- Pit/paddock roof #B1B7CB: OSM `roof:colour` tag on the team pavilion buildings; glass pavilions in a lake per Tilke (https://tilke.de/portfolio/shanghai-international-circuit/).
- Main grandstand white wing canopies, red stair towers: Wikipedia (https://en.wikipedia.org/wiki/Shanghai_International_Circuit), Building.co.uk "Shanghai zoom" (https://www.building.co.uk/buildings/shanghai-zoom/3037153.article).
- Grandstand seat blue, TecPro/board colours, gravel, grass and water tones: estimated from memory of broadcast/photo imagery – not verified against a specific source.

## Caveats
- Seat colour, run-off paint (set to none) and TecPro/sponsor colours are best estimates; check against 2026 race photos.
- Kerb_alt yellow/black for sausage kerbs is an assumption (often yellow at Tilke tracks).
- Wing-bridge and landmark coordinates are approximate (±50 m), derived from OSM geometry.
