# Sources – Circuit de Barcelona-Catalunya (Barcelona Grand Prix, round 8)

## Geometry
- **OpenStreetMap** © OpenStreetMap contributors, licensed under the Open Database Licence (ODbL) – https://www.openstreetmap.org/copyright
  - Circuit relation 284540 "Circuit de Catalunya GP" (`name:en` = "Grand Prix Circuit Without Chicane"), read via `https://api.openstreetmap.org/api/0.6/relation/284540/full` on 2026-12-01.
  - Raceway ways of the current GP lap: 831804327, 1560896065, 1560896066, 1560896061, 893732520, 831804325, 990483278 (they chain to one closed loop; summed length ≈ 4.666 km vs official 4.657 km).
  - Excluded: the old T14/T15 chicane ways 1560896062, 1560896063, 1560896067, 1560896068 (relation 2049529 "With Chicane"), pit lane 33742214 / 178416729 / 178416733, MotoGP long-lap 921317988, "Nissan" loop 975311489 and other un-named raceway ways (cutting/school loops).
  - Start line node 385973430, finish line node 14202158171; direction computed from the loop's signed area (clockwise).
  - Landmark positions (grandstands, Boxes, paddock, gates, medical centre) from named OSM objects in the same area.
- Official length (4.657 km) and turn count (14) from the F1 / circuit info for the 2023+ layout: https://www.formula1.com/en/latest/article/circuit-de-barcelona-catalunya-to-feature-new-configuration-for-2023-spanish.6ZQgemg7eOlAJbBtu56PHE

## 3D reference (not downloaded)
- "Barcelona-Catalunya Grand Prix 2023 layout" by **Tyler_Dave**, licence **CC Attribution 4.0** (CC BY), https://sketchfab.com/3d-models/60075d2b2d124fb18da7bfaa3b02fab1 (published 2026-07-24).
  - Newer Sketchfab uploads checked and rejected: "Circuit de Catalunya" by SidewalkNZ (9a5ac309b3104a329704ccda2117bd28, F1 2010 game – old chicane layout) and "circuit de catalunya" by amogusstrikesback2 (3437118430674bee8f22b1416e2a57bf, Real Racing 3 rip, layout unclear).
  - Caveat: the Tyler_Dave model is tagged "Ripped"/Assetto Corsa; the CC BY label is the uploader's claim. Use it as a visual reference only.

## Colours
- F1.com article on the 2023 changes (kerbs repainted/replaced, new tyre barriers, gravel at T1 widened): link above.
- Circuit grandstand info: https://www.circuitcat.com and https://barcelona.de/en/circuit-de-catalunya-grandstands.html (Main Grandstand is covered).
- Hex values are estimates from general knowledge of race-weekend TV images and photos. Web photo sites could not be reached from this session, so the values were not checked against images. Treat as approximate:
  red/white kerbs, yellow sausage kerbs, green painted strips outside kerbs, some blue painted run-off, ochre gravel, partly dry Mediterranean grass, white canopy on the main grandstand. **Seat colour is the least certain value**: stands differ, and the colours used here were not confirmed.

## Caveats
- Event name: from 2026 the race is the "Barcelona-Catalunya Grand Prix" (the "Spanish GP" moved to Madring). The config uses "Barcelona Grand Prix" as given by the project brief.
- Start/finish coordinate is the timing/finish line; the grid start line is ~130 m further back (SW) along the straight.
- The bbox has about 250 m of margin around the track. Car parks further out are not included.
