# Silverstone Circuit – British Grand Prix (round 10) – sources

## Geometry – OpenStreetMap
- Data © OpenStreetMap contributors, licensed under the Open Database License (ODbL) 1.0 – https://www.openstreetmap.org/copyright
- Retrieved 2026-12-01 via `api.openstreetmap.org/api/0.6/map` (bbox -1.026,52.062,-1.005,52.080) and the Overpass mirror overpass.private.coffee.
- GP loop (27 ways, checked to be connected node-to-node in racing order): 169854842 (Abbey), 169800226, 169800223 (Farm),
  169800225, 169848882 (Village), 169800224 (The Loop), 169800222 (Aintree), 169618242 (Wellington Straight),
  169618240 + 169618241 (Brooklands), 169618245 (Luffield), 169609611, 169730588 (Woodcote), 3571477 (National Pit Straight),
  169730585 (Copse), 169730587, 169733768 (Maggotts), 169730586, 430075118 (Becketts), 169733766 + 169733769 (Chapel),
  169733770 (Hangar Straight), 169848880 (Stowe), 169848884 + 169848881 (Vale), 55224168 (Club), 55224167 (Hamilton Straight).
- Pit lane: 227902927 (`raceway=pit_lane`, named "International pit lane" in OSM – this is the Wing pit lane, entry at Vale, exit after Abbey joining at Farm; 1.13 km).
- Excluded: National pit lane 227838385, Stowe Circuit ways, Bridge/old-layout link 227820536/227820535/227332428/169733771, 3945001, Kick Plate / Ice Hill / Limestone Curves (driving-experience loops), karting and motocross ways.
- Computed loop length from OSM: 5.887 km (official 5.891 km). Signed area negative → clockwise.
- Start/finish: OSM node 13036050130 tagged `raceway=start/finish` (52.0693366, -1.0221521). Node 13036050131 (`raceway=finish`, 52.06826, -1.02349) also exists – likely a secondary finish/timing line; not used.
- Building/grandstand positions for notes from OSM (`building=grandstand`, "Silverstone Wing" way 227332429 with `roof:colour=#80878D`, "BRDC Clubhouse" 360603862).

## Reference model – Sketchfab
- "Silverstone Circuit 2024 layout" by Tyler_Dave – CC Attribution 4.0 (CC BY 4.0) – https://sketchfab.com/3d-models/bbaf4b12d5244c76998fd44f771fc0b3 (published 2026-07-13, ~1.2 M faces).
- Newest downloadable layout model found (searches "silverstone", "silverstone circuit", "silverstone 2025", "british grand prix" on 2026-12-01).
  Others: "Silverstone Circuit 1999 layout" (Tyler_Dave, old layout), "Silverstone" by SidewalkNZ (2010 F1-game layout), "Mini Silverstone". Layout unchanged 2024→2026, so the 2024 model is current. Reference only – not downloaded.

## Colours
- Wing building: cladding in Metallic Silver RAL 9006, Anthracite Grey RAL 7016 (Ash & Lacy case study,
  https://www.specifiedby.com/ash-and-lacy-building-systems/ashtech-rainscreen-cladding/Ash-and-Lacy-Building-Systems_AshTech_Case-Studies_The-Silverstone-Wing.pdf); roof colour #80878D from OSM tag; roof has solar panels (oversteer48.com/silverstone-wing/). Populous project page: https://populous.com/?p=30600
- Kerbs: red/white standard; painted white track-limit line with blue line added on kerbs at Copse/Stowe (Motorsport.com, https://www.motorsport.com/f1/news/f1s-austria-track-limits-solution-deployed-at-silverstone-too/10631374/). Green concrete strip at Aintree exit (Driver61 track guide, https://driver61.com/?p=963967) → green used for kerb_alt / run-off.
- Covered grandstands list (Silverstone help centre, https://help.silverstone.co.uk/hc/en-gb/articles/33550223218333--Covered-Grandstands); blue seats seen in 2024 British GP photos (Alamy caption, https://www.alamy.com/3EENHYT); roofs light/white (OSM `roof:colour=white` on Becketts grandstand).
- BRDC Clubhouse: curved glass with white tensile fabric terrace roof (Architen, https://www.architen.com/projects/silverstone-club-house/).
- Gravel, grass, armco, concrete wall, fence, water: generic values matched to aerial/broadcast imagery.

## Caveats
- Painted run-off and TecPro/sponsor-board colours are approximations (no authoritative source; boards change yearly – blue/white/red/black chosen as typical of F1 sponsor branding at Silverstone).
- Several OSM ways in the Arena section (Abbey, Farm, Village, The Loop, 169800225/226) carry `note=Estimate` – geometry there may be slightly off; compare with aerial imagery / the Sketchfab model.
- Seat colour is a mix in reality (various stands); one dominant blue used.
