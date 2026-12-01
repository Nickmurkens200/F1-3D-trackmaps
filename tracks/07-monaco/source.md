# Circuit de Monaco – data sources

## Track geometry
- **OpenStreetMap**, © OpenStreetMap contributors, licensed under the
  [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/).
  - Relation [148194 "Circuit de Monaco"](https://www.openstreetmap.org/relation/148194)
    (`type=circuit`, `length=3337`), fetched via `api.openstreetmap.org/api/0.6/relation/148194/full` on 2026-12-01.
  - Lap ways = all untagged-role way members except the pit exit `1388331347`. Pit lane `850261588` ("Voie des stands").
  - Start/finish node [4937755860](https://www.openstreetmap.org/node/4937755860) (`raceway=start-finish`).
- Lap length 3.337 km, 19 turns, clockwise – [Wikipedia: Circuit de Monaco](https://en.wikipedia.org/wiki/Circuit_de_Monaco), F1 circuit guide.

## Sketchfab reference (not downloaded, reference only)
- "Circuit de Monaco F1" by **neosearch** – CC Attribution 4.0 –
  https://sketchfab.com/3d-models/77a7a29b4f5b4380970828e3f724e62f (published 2025-08-25, ~4k faces, "REAL TRACK").
- No Tyler_Dave "Monaco <year> layout" model exists (searched 2026-12-01).
  Newer alternative: "Circuit de Monaco" by SidewalkNZ (2026-10-30, CC BY,
  https://sketchfab.com/3d-models/41a832044dc041ef8638fa51f844f92c) – its description says "F1 2010", i.e. probably
  extracted from a video game, so its licence is doubtful and it was not chosen.

## Colours
Approximate hex values from broadcast/press photos and the references below:
- Kerbs: red/white painted kerbs (the classic Monaco scheme); run-off is minimal, a few blue painted areas.
- Barriers: grey armco guardrails topped by debris fences; sponsor boards since 2026 dominated by
  Louis Vuitton (title partner "Formula 1 Louis Vuitton Grand Prix de Monaco" – brown/tan monogram, red/white)
  plus F1 white/red/black boards; TecPro at Sainte-Devote, Rascasse, chicane.
  Sources: [Motorsport.com](https://www.motorsport.com/f1/news/monaco-grand-prix-renamed-as-louis-vuitton-takes-over-title-deal-for-2026/10784554/),
  [Boat International](https://www.boatinternational.com/luxury-yacht-life/lifestyle/louis-vuitton-title-partner-monaco-grand-prix-2026),
  [Monaco Life](https://monacolife.net/louis-vuitton-secures-multi-year-title-partnership-of-monaco-grand-prix).
- Grandstands are temporary scaffolding with blue seats and white roofs; pit garages are a temporary white structure.
- Water: deep turquoise-blue harbour water of Port Hercule; yachts white.
- Buildings: cream, ochre, salmon-pink and terracotta facades; Casino in cream stone with green copper roofs.

## Caveats
- The relation has a ~20 m gap on Avenue de Monte-Carlo (Massenet/Casino); several street ways are shared with
  normal traffic and are not `highway=raceway`. The tunnel way 4230891 is tagged `tunnel=yes`.
- Colours are approximations; Rolex boards (historic) are gone since LVMH became F1 partner (2025+),
  so trackside branding is modelled as Louis Vuitton/F1.
- Overpass mirror was overloaded; data came from the OSM editing API instead.
