# Madring, Madrid – sources

## Geometry
- **OpenStreetMap**, © OpenStreetMap contributors, licensed under the
  [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
  - Route relation [18813472 "MadRing"](https://www.openstreetmap.org/relation/18813472)
    (route=raceway, wikidata Q126193406). Fetched 2026-12-01 via
    `api.openstreetmap.org/api/0.6/relation/18813472/full`.
  - Pit lane: way [1552567031](https://www.openstreetmap.org/way/1552567031).
  - Surroundings (IFEMA halls, Parque Juan Carlos I, lakes) from
    `api/0.6/map` bbox -3.625,40.455,-3.600,40.475.
- Length / turns / layout facts: Wikipedia "Madring" (CC BY-SA 4.0; 5.414 km, 22 turns),
  Crash.net track page (clockwise), F1.com circuit guide (5.416 km, 589 m start straight),
  Autosport (start/finish straight and paddock inside IFEMA; final two right-handers alongside
  Halls 14 and 12), MADRING press release "pit building / paddock club" (3 floors, 18.5 m, 562 m
  pit lane).
- La Monumental banking: MADRING press release "Monumental asfaltada"
  (https://www.madring.com/en/press-releases/monumental-asfaltada) and esmadrid magazine
  Sept 2026: 550 m semicircular Turn 12, 24 % banking, up to 10 m high; Wikipedia notes the
  13.5 degree cap (24 % ≈ 13.5 degrees).

## Sketchfab
- None. Searched `api.sketchfab.com/v3/search` (downloadable, CC) for "Madring",
  "Madring circuit", "Madrid circuit", "Madrid street circuit", "madrid f1", "IFEMA", "Madrid",
  "Spanish Grand Prix 2026" on 2026-12-01: no model of this circuit exists (only the
  Barcelona-Catalunya layout and unrelated models). `[sketchfab]` fields left empty.

## Colours
- Kerbs red / yellow / white: Audi F1 Team Spanish GP preview photo caption
  ("red, yellow and white kerbs at MADRING"),
  https://www.audif1.com/en/news/2026/spanish-grand-prix-building-the-madring
- Grass: dry late-summer Madrid vegetation (race in mid-September); IFEMA halls white /
  light grey concrete and glass; Parque Juan Carlos I lakes.
- Grandstand seat/roof, Tecpro and barrier colours are estimates (standard temporary F1
  grandstands, Spanish-flag red/yellow branding); no photo source could be opened from this
  environment (formula1.com, vozpopuli.com not reachable).

## Caveats
- The OSM relation still contains ways tagged as ordinary roads (`highway=residential/service`,
  tunnels, a roundabout piece) and some `construction=raceway`; `raceway_way_ids` lists all
  relation members (minus the pit lane) so the full lap closes. Relation sums to ~5.45 km vs
  official 5.414 km.
- `start_finish` is an estimate (main straight south of the IFEMA halls, abreast the pit
  building); OSM has no start-line node.
- La Monumental location (~40.4800, -3.6237) inferred from the shape of way 1366550177 and the
  "Valdebebas section" descriptions; the banking is not encoded in OSM.
- Colours not marked as cited are approximations.
