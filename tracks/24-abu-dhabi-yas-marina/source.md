# Yas Marina Circuit – data sources

## Geometry – OpenStreetMap
© OpenStreetMap contributors, licensed under the Open Database License (ODbL) 1.0 – https://www.openstreetmap.org/copyright

- Fetched 2026-12-01 via the main OSM API (`/api/0.6/map?bbox=54.596,24.462,54.610,24.477` and `/api/0.6/relation/11378665/full`).
- Circuit relation **11378665** "Yas Marina Circuit" (`type=circuit`). Lap ways in driving order:
  1255169703, 1255169704 (covered, under W hotel), 168477013, 1469184731, 1469184732, 188337196 (bridge).
  These chain into a closed loop of **5.303 km** (official 5.281 km, +0.4 %). Signed area → anticlockwise.
- The relation also contains pit-lane way 176695254; it was excluded from `raceway_way_ids`.
  Pit lane: 176695254 → 176695255 (tunnel) → 176695253.
- Relation 20123689 "Grand Prix Corkscrew Circuit" and ways 188337195/188337197/380408350/244294666/188861944/188861946
  are the pre-2021 chicane/hairpin and alternative layouts – excluded.
- Landmarks (grandstands, W Hotel, control tower, media centre, Ferrari World) located from named OSM ways.

## Sketchfab reference model (not downloaded)
- "Yas Marina Circuit Abu Dhabi 2021 layout" by **Tyler_Dave**, licence **CC Attribution (CC BY 4.0)**,
  published 2026-06-22, ~930k faces – https://sketchfab.com/3d-models/c41b4e19912b4d79886bcd8d7d2536af
- Newest downloadable current-layout model found. A newer upload "Yas Marina Circuit" by SidewalkNZ (2026-10-30,
  4e4f5c4f902b4fe2b28314400fa59521) is tagged "F1 2010" = old layout, so not used.
- Caveat: the Tyler_Dave model is tagged "Ripped"/"asseto-corsa"; provenance of the CC licence is questionable –
  use as visual reference only, do not redistribute its geometry/textures.

## Colours
Approximate hex values chosen from race photographs / F1 broadcast imagery and the references below; no official
paint specs were found. Uncertain: `runoff_paint`, `grandstand_seat`, `kerb_alt`.
- W Abu Dhabi grid-shell (217 m steel & glass veil, ~5,000 diamond glass panels, RGBW LEDs):
  https://www.arup.com/projects/yas-hotel , https://asymptote.net/yas_marina_and_hotel ,
  https://en.wikipedia.org/wiki/Yas_Hotel_Abu_Dhabi
- 2021 layout changes, kerbs (double-width exit kerbs, no Astroturf, pyramid kerbs):
  https://www.the-race.com/formula-1/full-set-of-abu-dhabi-f1-track-changes-revealed/ ,
  https://www.motorsportmagazine.com/articles/single-seaters/f1/how-yas-marina-circuit-has-been-redeveloped-to-test-f1-drivers-more/ ,
  https://www.formula1.com/en/latest/article/onboard-check-out-the-abu-dhabi-track-changes-for-2021.7ofY0q6TmM7Czj2KoHzmdp
- Grandstands: https://yasmarinacircuit.com/en/formula1/marina-grandstand , https://en.wikipedia.org/wiki/Yas_Marina_Circuit
- Ferrari World roof: Ferrari red (#c8102e-ish), well-known landmark; marina water turquoise; desert sand from imagery.

## Caveats
- Start/finish line is not tagged in OSM; `start_finish` is an estimate at mid main straight beside the pit lane.
- Turn count 16 per F1/FIA 2021+ layout; OSM does not number corners.
- bbox north edge extended beyond the 250 m margin to include Ferrari World.
