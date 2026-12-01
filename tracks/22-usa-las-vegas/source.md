# Las Vegas Strip Circuit – data sources

## Geometry
- **OpenStreetMap**, © OpenStreetMap contributors, licensed under the
  [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
  - Circuit relation [16696508](https://www.openstreetmap.org/relation/16696508)
    (`type=circuit`, "Las Vegas Strip Circuit"), fetched 2026-12-01 via
    `https://api.openstreetmap.org/api/0.6/relation/16696508/full`.
  - The `raceway_way_ids` are the relation's `forward`/`backward` members in order
    (80 ways). They form a closed loop of about 6.216 km in OSM (official length 6.201 km).
    Most of them are public streets (Koval Ln, Westchester Dr, Sands Ave, Spring Mountain Rd,
    Las Vegas Blvd S, Harmon Ave), not `highway=raceway`. Only the Grand Prix Plaza section is raceway.
  - Pit lane: way 1223479152 (`raceway=pitlane`), left out of the lap.
  - Left out: way 1364789153 (role `alternative`, a service road at the Sphere).
  - Start node 13016217986 (36.10928, -115.16188). The finish line is a separate node,
    13016217985 (36.10866, -115.16256). Turn nodes 1–17 are tagged `junction=yes ref=N`.
  - Direction is from the signed area of the lap polygon: anticlockwise.
  - The pit building roof colour `#FF1E00` and white facade come from OSM tags
    (`roof:colour`, `building:colour`) on "Grand Prix Plaza" (way 1198427833, relations 19376343-5).

## Sketchfab reference
- None. Searched the Sketchfab API on 2026-12-01 for downloadable models with these queries:
  "las vegas circuit", "las vegas grand prix", "las vegas strip circuit", "las vegas f1",
  "las vegas track", "vegas f1", "vegas circuit", "las vegas gp", "f1 tracks", and others.
  No Las Vegas Strip Circuit layout model came up (Tyler_Dave's circuit series has none for Las Vegas).
  The `[sketchfab]` fields are empty.

## Colours
- Kerbs: red/white with playing-card suit symbols (hearts, clubs, diamonds, spades).
  [GPFans](https://www.gpfans.com/en/f1-news/1007535/las-vegas-grand-prix-f1-kerbs-playing-cards-casino-theme/),
  [GPblog](https://www.gpblog.com/en/news/gp-las-vegas-presents-unique-kerbs-for-f1-race.html)
- Pit building: permanent, four storeys, about 300,000 sq ft, with LED screens on the roof.
  [Formula1.com circuit guide](https://www.formula1.com/en/latest/article/circuit-guide-everything-you-need-to-know-about-the-las-vegas-strip-circuit.1W9ULMy0aEkvfsJ9tRzItg),
  [Wikipedia](https://en.wikipedia.org/wiki/Las_Vegas_Strip_Circuit). Its colours are from the OSM tags (see above).
- Barriers / grandstands: 18 temporary grandstands and about 7.6 miles of barriers
  ([SI](https://www.si.com/formula1/2023/11/10/formula-one-las-vegas-strip-racetrack)).
  The sponsor-board palette is F1 red / white / black plus silver for the title sponsor,
  Heineken Silver. These are approximate values from race photos, not official hex codes.
- Asphalt, sand, landscaping and water (Bellagio fountains) are estimated from typical daytime imagery.

## Caveats
- The circuit is temporary on public roads. Barriers, grandstands and the Sands Ave/Sphere
  transition exist only in race week. OSM has a `fixme` on way 1454797801 about the
  Sands Ave barrier at the Sphere exit.
- The race is held at night. The colours here are daytime values as requested. The Sphere
  exterior is an LED display, so its look changes; dark grey when off.
- Landmark coordinates in `notes.text` are approximate and need checking against OSM.
- The lap uses the street centrelines of multi-carriageway roads, so the generator may need a
  track-width offset on the Strip and Koval Ln.
