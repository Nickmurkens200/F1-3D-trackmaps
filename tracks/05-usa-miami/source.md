# Miami International Autodrome – data sources

## Geometry
- **OpenStreetMap** – © OpenStreetMap contributors, licensed under the ODbL 1.0 (https://www.openstreetmap.org/copyright).
  - GP lap: highway=raceway ways 1485453197, 1017340351, 1485453204, 1472684485, 1485453202, 1485453200, 1472686141
    (closed loop, computed length 5.41 km = official 5.412 km). Last edited Oct 2026.
  - Pit lane: way 1017340352 (name=Pit Lane). Paddock/Garage building: way 1017340353. Venue area: way 1017340360. Hard Rock Stadium: way 171419981.
  - Circuit relation 20204222 (type=circuit) → sub-relation 20204221, whose member ways carry only `description=Track` (no highway tag) and cover only part of the lap; ignored.
  - OSM also contains a shorter alternative loop (ways 1485454063, 1233165737, 1485453201) sharing nodes with the GP lap; not used.
  - Retrieved via the OSM API 0.6 (`/map` bbox call and `/relation/.../full`); the Overpass mirror timed out.
- Official length 5.412 km, 19 turns, anticlockwise: formula1.com circuit page (https://www.formula1.com/en/racing/2026/miami/circuit), Honda circuit page, Wikipedia (Miami International Autodrome).
- Start/finish placed on the track next to the middle of the pit lane (no start/finish node in OSM) – approximate.

## Sketchfab reference
- **None.** Searched the Sketchfab API (downloadable=true and without filter) for "Miami", "Miami International Autodrome", "Miami circuit", "Miami layout", "Miami F1", "Miami Grand Prix", "Hard Rock Stadium", "Autodrome", plus user=Tyler_Dave. No CC-licensed downloadable Miami layout exists; Tyler_Dave has no Miami model. Only "F1 Miami Grand Prix 3D" (luis.adrian.designs3D, Standard licence, not downloadable) – not usable. [sketchfab] fields left empty.

## Colours
Values are approximations from race-weekend photos/TV coverage; sources:
- Run-off/track-side paint light blue/aqua, matched to Hard Rock Stadium: WSVN "Miami Grand Prix track painted in light blue" (https://wsvn.com/news/local/miami-grand-prix-track-painted-in-light-blue/).
- T6/T7 flat painted kerb-style surfaces, T17 / pit-entry kerbs replaced by bollards: Motorsport.com / RacingNews365 / Autosport track-change reports (https://racingnews365.com/f1-carries-out-last-minute-changes-to-miami-circuit, https://www.autosport.com/f1/news/miami-f1-track-changes-allowed-designers-to-go-a-little-bit-mad/10289148/).
- Concrete barriers + debris fence (Geobrugg, ~2,900 blocks): https://www.geobrugg.com/en/Miami-International-Autodromo-173103.html
- 2026 marina revamp (superyacht hospitality, elevated GA over T7): https://au.motorsport.com/f1/news/miami-gp-unveils-superyacht-themed-hospitality-enclosure-for-2026-race-weekend/10793840/
- Hard Rock Stadium aqua seats / white canopy: Miami Dolphins team colours (aqua ~#008E97) and stadium photos.
- Kerbs: standard red/white FIA kerbs. Sponsor boards: navy/aqua/pink Miami GP branding (pink accent ~#e8457a) – approximate.

## Caveats
- Hex colours are estimated, not measured; pink run-off accent and sponsor-board palette are the least certain.
- Fake-marina position (~25.9580,-80.2335) is approximate; not mapped in OSM.
- Turn numbering was not matched node-by-node to OSM geometry.
