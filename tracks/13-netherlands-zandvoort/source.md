# Circuit Zandvoort – data sources

## Geometry
- **OpenStreetMap** – © OpenStreetMap contributors, licensed under the
  [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
  Raceway ways (`highway=raceway`), start/finish nodes (`raceway=start` 12148116709,
  `raceway=finish` 12148116710), pit lane (way 38144527), Hoofdtribune (way 52473180)
  and circuit area (way 1313265363) fetched via the OSM API 0.6 `map` call
  (bbox 4.535,52.380,4.553,52.395) on 2026-12-01.
- The 24 listed ways chain into a closed loop of 4258 m (official length 4.259 km);
  signed area shows a clockwise direction.

## Reference model
- Sketchfab: **"Circuit Zandvoort 2023 layout"** by **Tyler_Dave**, licence
  **CC Attribution (CC BY 4.0)** –
  https://sketchfab.com/3d-models/cba9c3284344481a97e0fe881f78eb7c (reference only, not downloaded).
  Newest usable layout model found. Other results: "zandvoort" (1c09891c…, same author,
  description says "broken models, do not download") and "Zandvoort" by Le_Fav88
  (bda575d0…, a small tile/diorama, 5k faces), so neither was chosen.

## Colours and banking
- Banking angles: RaceFans (18.7 deg T3, 17.7 deg T14), Autosport ("between 4.5 and 19 degrees"),
  OSM tags ("Helling 32% / 18 graden"), F1.com "First look: Zandvoort's completed banked corners".
- Gravel right behind the kerbs / little asphalt run-off: Autosport "Zandvoort trials 'fake'
  gravel trap solution", Red Bull / Mercedes Dutch GP previews.
- Orange grandstands: formula1.com "Racing, rainclouds and a lot of orange – The ultimate fan guide
  to Zandvoort"; mercedesamgf1.com "In pictures: Zandvoort 2025".
- Corner names/landmarks: circuitzandvoort.nl/en/corners and OSM names.

## Caveats
- Hex values are estimates from photos and descriptions. No official paint specs were found.
  This is especially true of the kerb red, the sponsor-board mix (Heineken green is used
  as an example sponsor) and the marram-grass tone.
- `runoff_paint` is empty: Zandvoort mostly uses gravel and grass behind the kerbs. Any small
  asphalt run-off (e.g. at Tarzan) is plain grey.
- OSM ways were traced over Bing imagery, which sits slightly offset from the PDOK imagery (per the OSM note).
- The chosen Sketchfab model is tagged "Ripped" and "asseto-corsa". Its CC-BY licence is as
  declared by the uploader. It is used for visual reference only.
