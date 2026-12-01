# Lusail International Circuit (Qatar) - sources

## Geometry
- OpenStreetMap, © OpenStreetMap contributors, licensed under ODbL 1.0 (https://www.openstreetmap.org/copyright).
  Queried via api.openstreetmap.org (`/map?bbox=51.445,25.480,51.465,25.500` and `/relation/21297662/full`), 2026-12-01.
- OSM `type=circuit` relation 21297662 "Lusail Grand Prix Circuit" members: 1037707300 (F1 Pit entry), 152483595,
  1553605580, 196193732 (Pit Lane), 1004121313 (MotoGP Long Lap Penalty).
- Lap = 152483595 (4172 m) + 1553605580 (1260 m): closed loop (both ends meet at nodes 13197221802 / 13197413609),
  ~5.43 km vs official 5.419 km. Pit lane and long-lap loop are not part of the lap.
- Excluded: 1316236347 / 1316236348 (named "Lusail International Circuit", ~750 m each, shortcut/club-layout ways),
  1004121314 (MotoGP pit entry), 1299064755 (second "Pit lane" in the north), karting 1316259420, 1436426769.
- Direction: clockwise (signed area of the OSM loop; oneway ways). start_finish from OSM node 14134811030 (`raceway=start-finish`).
- Length 5.419 km, 16 turns (Formula 1 / Wikipedia). Layout unchanged since 2004; 2023 rebuild changed buildings,
  surface, kerbs and run-off, not the lap.

## Sketchfab reference
- None selected. Searches ("lusail", "losail", "lusail circuit", "losail circuit", "lusail international circuit",
  "qatar circuit", "qatar f1", "qatar grand prix", "qatar track") found no downloadable CC-licensed model of the circuit.
- Only hit: "Lusail" by Cristian.Sejas.Aranda (CC BY, uid d61333bb54a34c588030c81de60371ba, published 2022-11-30) - no
  description/tags; publication during the FIFA World Cup suggests it is Lusail Stadium, not the circuit. Not used.
- "Cartoon Race Track Qatar" (rccdesign, 665eb2e8927043ac831804d087456cee) is Standard licence, not downloadable - not used.

## Colours
- 2023 rebuild: new 402.1 m pit building (Ashghal press release / Guinness record), 50 garages, grandstands for 40,000,
  "Lusail Hill" at T1 (gulf-times.com, planetf1.com, motorsportweek.com 2023).
- Kerbs: 50 mm "pyramid" kerbs (2023) blamed for tyre damage (ESPN, RaceFans 2023); reprofiled kerbs with sharp 50 mm
  inner edges and narrow gravel strips on outer boundaries (motorsport.com "What the Qatar F1 track changes look like");
  kerbs at T12-T14 modified 2024 (speedcafe). Red/white base kerb colours and yellow outer kerb faces are from
  broadcast imagery memory - medium confidence.
- Run-off: Mapei project page "Lusail International Circuit" (2024/25, contractor Roadgrip Ltd): run-off areas and kerbs
  recoated with Mapecoat TNS Race Track in "Sadu-inspired" brightly coloured geometric patterns over >120,000 m2.
  The exact palette was not stated in search snippets; maroon (Qatar national colour #8a1538)/white/green is an estimate.
- Barrier boards: maroon/white Qatar Airways / Ooredoo branding typical of the event - approximate.
- Sand/gravel: pale desert tones; OSM maps the infield as natural=sand.
- Grandstand seat colour and pit-building facade colour: NOT confirmed by any source; estimates.

## Caveats
- www.mapei.com and motorsport.com could not be fetched from this environment (network policy); only search snippets seen.
- Most hex values are estimates; verify against 2024/2025 Qatar GP photos.
- OSM building outline 152483597 may still reflect the pre-2023 pit building footprint.
