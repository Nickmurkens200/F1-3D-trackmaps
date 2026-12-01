# Bahrain International Circuit (Sakhir) - sources

## Geometry
- OpenStreetMap, © OpenStreetMap contributors, licensed under ODbL 1.0 (https://www.openstreetmap.org/copyright).
  Queried via overpass.private.coffee and api.openstreetmap.org (2026-12-01).
- GP loop ways (highway=raceway, name "Grand Prix Circuit", oneway): 4818385 (2869 m), 881756729 (199 m),
  881756728 (2357 m) - they form a closed loop of ~5.43 km (official 5.412 km). Pit lane: 187123422 ("Pit Lane").
- Excluded: Outer Circuit (881756725, 881756731), Inner Circuit (4818386, 4818389), Endurance Circuit (4818387),
  Paddock Layout (562936453), Flat Oval Layout (562936458, 1487133866), Drag Strip (271528378, 271528411, 12519650xx),
  karting ways (175224120, 13599649xx), unnamed 1359183362.
- Direction: clockwise (confirmed by oneway direction and signed area of the OSM loop). Main straight runs north on the west side.
- start_finish estimated opposite the Main Grandstand (OSM way 187123419); exact line position not tagged in OSM.
- Layout: GP layout unchanged since 2005; 15 turns, 5.412 km (Formula 1 / Wikipedia).

## Sketchfab reference
- "Bahrain International Circuit" by Tyler_Dave, CC Attribution (CC BY 4.0),
  https://sketchfab.com/3d-models/e93b0a1892c44efebbe0a92bf1ff479d (published 2026-06-21).
  Only Bahrain circuit model found in searches ("bahrain circuit", "bahrain international circuit", "sakhir", "bahrain f1").
- Caveat: the model is tagged "ripped" / "asseto-corsa", i.e. it appears to be ripped from an Assetto Corsa mod, so the
  CC BY label may not reflect the true rights holder. Use as visual reference only; do not redistribute its geometry/textures.

## Colours
- Kerbs red/white: race reports on Turn 4 track limits ("the red and white kerbs") - PlanetF1, RacingNews365, RaceFans 2021.
  Yellow/black sausage kerbs: general F1 track-limits practice, seen in Bahrain broadcast footage (approximate).
- Run-off: mostly plain tarmac (Bleacher Report "140,000 square metres of run-off, most of which is benign, featureless tarmac");
  BIC repainted kerbs and run-offs with high-grip paint, full repaint in 2024 (BIC operations director, tradearabia 2024 via search).
  Green painted bands behind kerbs are from memory of TV/photo imagery - medium confidence.
- Barriers: tyre walls faced with conveyor belt (FIA Sakhir GP 2020 notes, The Race / RaceFans), hence near-black; sponsor colours approximate.
- Roofs: white Dyneon PTFE glass-fabric membrane tent roofs on all buildings and grandstands (tensinet.com project 4363);
  "Bedouin tent" architecture (bahraingp.com, Wikipedia).
- Sakhir Tower / pit building: sand/beige stone cladding (Wikimedia Commons "Sakhir tower at Bahrain International Circuit.jpg", photos) - approximate.
- Sand/gravel: pale desert sand of the Sakhir area (photos) - approximate.
- Grandstand seat colour: NOT confirmed by any source found; red chosen as a guess, verify against photos.

## Caveats
- Many hex values are estimates from general photo knowledge; no official colour specification was found.
- www.tradearabia.com could not be fetched from this environment (network policy); its content was only seen via search snippets.
