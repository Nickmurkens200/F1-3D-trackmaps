# Circuit of the Americas (Austin) – sources

## Geometry
- OpenStreetMap, © OpenStreetMap contributors, licensed under ODbL 1.0 (https://www.openstreetmap.org/copyright).
  - Circuit relation 6537729 "Circuit of the Americas" (https://www.openstreetmap.org/relation/6537729): 30 raceway ways (Turn 1–20 plus connectors), summed length ≈ 5.50 km vs. official 5.513 km.
  - Pit lane way 514836373 (excluded from `raceway_way_ids`). COTA Short Track relation 20260686 and COTA Karting way 741114682 excluded.
  - Start node 7909207460 (role `start`) used for `start_finish`; relation also has a `finish` node 13826373967 at 30.13353,-97.64225 (further up the straight, near the timing line).
  - Observation Tower node at 30.134249,-97.637901; Germania Insurance Amphitheater way 847781223; Turn 15 Grandstands way 460658892; The Paddock way 847737828.
  - Run-off multipolygons with `surface:colour` red/white/blue (e.g. relations 21253811, 21793685, 21793687).
- Direction (anticlockwise) verified from the signed area of the ordered relation ways; length 5.513 km and 20 turns per formula1.com.

## Sketchfab reference (not downloaded)
- "circuit of the americas" by amogusstrikesback2, CC Attribution 4.0, published 2026-10-23 – https://sketchfab.com/3d-models/e1e94a86bba442309816bb7eb7fa1cb6 (newest downloadable CC model found).
- Alternative: "Austin Circuit of the Americas 2012 layout" by Tyler_Dave (Dave Love SketchFab), CC Attribution 4.0, published 2026-06-21 – https://sketchfab.com/3d-models/5fb6c4716f3c4ff2bd056bf72cd1a102. The GP layout has not changed since 2012, so this is geometrically equivalent and more F1-oriented.

## Colour references
- Miró Rivera Architects – Observation Tower and Main Grandstand (red steel "veil", white tensile canopy): https://www.mirorivera.com/observation-tower , https://www.mirorivera.com/cota-grandstand
- AISC Modern Steel Construction, Aug 2013 "Fast Track" (white fabric tensile canopy, red-painted HSS): https://www.aisc.org/globalassets/modern-steel/archives/2013/08/2013v08_fast_track.pdf
- COTA press item: signature red used on barriers, Main Grandstand accents and pit building: https://circuitoftheamericas.com/?p=8742
- Texas Highways, 2021 USGP photo essay ("red, white and blue painted asphalt"): https://texashighways.com/culture/2021-formula-1-aramco-united-states-grand-prix-at-circuit-of-the-americas/
- Autosport / Motorsport.com 2024: resurfacing, resin-bound gravel at T11, verges narrowed and replaced with turf at T6/T13/T14/T15, kerbs replaced: https://www.autosport.com/f1/news/fake-gravel-among-new-track-limits-measures-for-us-grand-prix/10661202/
- OSM `surface:colour` tags on run-off areas (red, white, blue).

## Caveats
- Hex values are estimates from photos/descriptions; exact paint specs are not published. Grandstand seat colour (grey with red accents) is the least certain value.
- Both Sketchfab models are tagged as ripped from games (Real Racing 3 / Assetto Corsa) despite their CC-BY labels; use for visual reference only.
- Start/finish: OSM has separate start and finish nodes; the F1 start/finish line position should be checked against the grid if precision matters.
- Grass colour chosen for the late-October race (dry Texas grass), not irrigated green.
