# Sources – Marina Bay Street Circuit (Singapore Grand Prix, round 18)

## Geometry – OpenStreetMap
- Data © OpenStreetMap contributors, licensed under the Open Database License (ODbL 1.0) – https://www.openstreetmap.org/copyright
- Circuit relation **421263** (`type=circuit`, "Marina Bay Street Circuit", last edited 2026-05-14):
  https://www.openstreetmap.org/relation/421263 – fetched via `api.openstreetmap.org/api/0.6/relation/421263/full` on 2026-12-01.
- `raceway_way_ids` = the 99 non-pit-lane way members of that relation, listed in lap order starting on the pit straight. They chain into a
  closed loop of ~4.97 km (official 4.940 km), driven anticlockwise. Most members are public roads (Republic Blvd, Raffles Blvd,
  Nicoll Hwy, Stamford Rd, St Andrew's Rd, Connaught Dr, Fullerton Rd, Esplanade Dr, Raffles Ave); only the pit straight sections
  (ways 686335807, 465064165, 303311924, 686335806, 767388313) are `highway=raceway`.
- Pit lane: way **100484287** (`raceway=pitlane`, ~0.83 km).
- Start line node 4281759834, finish line node 13826310653.
- The loop goes straight along Raffles Avenue (no detour under the Float grandstand), i.e. the current 2023+ layout.
- Overpass mirror was overloaded during research; data came from the main OSM API instead.

## Reference 3D model – Sketchfab
- **"Marina Bay Street Circuit"** by **Tyler_Dave**, licence **CC Attribution (CC BY 4.0)**,
  https://sketchfab.com/3d-models/e665d831c57546609d4c15287a6107b7 (published 2026-07-06; description gives 4.927 km = post-2023 layout).
- Rejected: "Marina Bay Street Circuit" by SidewalkNZ (6965f79a73dc42faa57c108af93b6a0b, CC BY, published 2026-10-30) – it is the
  F1 2010 game layout (old 5.0+ km layout with Turn 10 "Singapore Sling" and the Float section), so not current despite being newer.
- Not downloaded. Caveat: the chosen model is tagged "Ripped"/"asseto-corsa" (a rip from an Assetto Corsa mod) and its description
  says the uploaded file is corrupted and points to an external mega.nz link – the CC BY label on a ripped asset may not be
  clean. Use only as a visual reference, do not redistribute its geometry.

## Colours
Daylight colour estimates from race photos / broadcast imagery and general knowledge of the venue; no official colour specification found.
- Event & circuit context: Formula 1 circuit guide – https://www.formula1.com/en/latest/article/circuit-guide-everything-you-need-to-know-about-the-marina-bay-street-circuit.3d9yfiqIKoQhcMnRLESWbz
- Construction (concrete blocks, debris fencing, only the pit straight is permanent): https://singaporegp.sg/en/fanzone/f1-insights/2016/behind_the_scene_building_the_marina_bay_street_circuit
- Layout history / landmarks: https://en.wikipedia.org/wiki/Marina_Bay_Street_Circuit ; https://racingcircuits.info/asia/singapore/marina-bay-singapore.html
- Title sponsor Singapore Airlines (navy/gold livery) → barrier/board colours; event title "Formula 1 Singapore Airlines Singapore Grand Prix" (LTA 2026 brochure: https://www.lta.gov.sg/content/dam/ltagov/news/press/2026/260904-lta-f1-26-brochure-AnnexB.pdf)
- Landmark colours (Flyer white steel, Marina Bay Sands pale concrete/blue-grey glass, Esplanade aluminium sun-shades, teal bay water) from widely published photos.

## Caveats
- Kerb, board and grandstand colours are approximations (red/white flat kerbs, yellow sausage kerbs; sponsor boards change yearly).
- Lap length: official 4.940 km (F1, 2023+); OSM centreline gives ~4.97 km; Sketchfab description says 4.927 km.
- The old Turns 16-19 section and Bay Grandstand are reported to return from 2027 after NS Square is completed – the 2026 race uses this config.
- Landmark coordinates in `notes.text` are approximate (±50 m); Benjamin Sheares Bridge position especially rough.
