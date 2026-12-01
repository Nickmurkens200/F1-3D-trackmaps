# Sources – Autódromo Hermanos Rodríguez (Mexico City Grand Prix, round 20)

## Geometry
- **OpenStreetMap** – © OpenStreetMap contributors, licensed under the Open Database License (ODbL 1.0), https://www.openstreetmap.org/copyright
  - Circuit relation 16251935 "Mexican Grand Prix" (type=circuit), fetched 2026-12-01 via `https://api.openstreetmap.org/api/0.6/relation/16251935/full`.
  - Racing line ways (9, sum ≈ 4,313 m vs official 4.304 km): 772755821, 1313598528, 772754605, 772754608, 1128592398, 1128592396, 772755824, 823823141, 823823140.
  - Pit lane ways: 638504647, 772763791. Start node 13826403209, finish node 5070396402.
  - Landmarks: Estadio GNP Seguros / Foro Sol (way 1315412542), Paddock building (way 377679570, building:colour=seashell, roof:colour=indianred), Palacio de los Deportes (relation 20951534), Estadio Alfredo Harp Helú (way 827822088), Estadio Jesús Martínez "Palillo" (way 1197776848), Lago Artificial de la Ciudad Deportiva (relation 18016112).
- Official length 4.304 km, 17 turns, clockwise: Formula 1 circuit page https://www.formula1.com/en/information/mexico-autodromo-hermanos-rodriguez-mexico-city.1K2WPfBcI8kTXjcTHcbsBM

## Sketchfab reference
- None. Searches (downloadable=true) for "Hermanos Rodriguez", "Autodromo Hermanos Rodriguez", "Mexico circuit", "Autodromo Mexico", "Mexico Grand Prix", "Mexico F1 track", "Foro Sol", "Peraltada", "Mexico City" etc. returned no model of this circuit (2026-12-01).

## Colours
- Pit building / roof: OSM tags on way 377679570 (seashell / indianred).
- Grandstand roof, Foro Sol stadium grandstands, kerbs, barriers: estimated from F1 broadcast/onboard imagery and circuit guides:
  - https://www.formula1.com/en/latest/article/circuit-guide-everything-you-need-to-know-about-the-autodromo-hermanos-rodriguez.4D4Jzu2UDBia3HHmFa50zv
  - https://www.formula1.com/en/latest/article/colour-culture-and-corners-the-ultimate-fan-guide-to-mexico-city.6t1hYHDy2vilos7khojsyf
  - https://www.pirelli.com/global/en-ww/race/racingspot/formula-1/five-fast-facts-about-the-mexican-grand-prix-102731/
  - Grandstand zones (ticketing): https://tickets.formula1.com/en/f1-4861-mexico/10285-mx-grandstand-14
- Tecpro/sponsor palette uses Mexican flag green #006847 with red/white.

## Caveats
- Web searches found no explicit written source for kerb, run-off paint or seat colours; those values are best estimates (red/white kerbs; green/blue painted run-off; grey temporary seating) and should be checked against current photos.
- F1 ticket "zone colours" (green/grey/brown) are ticket categories, not seat colours.
- Way 772755824 is tagged "Part of Formula E circuit" but is a member of the F1 relation (stadium section) – kept. Other Formula E-only ways (772754604, 772754606, 772754607, 772754609, 772763792, 823823138, 823823139) and other non-member raceway ways (605367312, 772755822, 1128592397, motocross 999266810) are excluded.
- The infield lake is tagged removed:natural=water in OSM (may be dry/redeveloped); `water` colour applies only to small ponds/fountains.
- Overpass mirror timed out; data came from the main OSM API instead.
