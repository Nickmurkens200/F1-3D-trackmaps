# Baku City Circuit – data sources

## Track geometry
- **OpenStreetMap**, © OpenStreetMap contributors, licensed under the
  [ODbL 1.0](https://opendatacommons.org/licenses/odbl/).
  - Relation [11266687](https://www.openstreetmap.org/relation/11266687)
    (`type=circuit`, "Baku City Circuit"), fetched 2026-12-01 via
    `api.openstreetmap.org/api/0.6/relation/11266687/full.json`.
  - 50 member ways form one closed loop (length computed from the nodes: ~5.97 km,
    against 6.003 km official). Most are ordinary city roads (Neftchilar Ave,
    Zarifa Aliyeva St, Bulbul Ave, Khagani St, Pushkin St, Niyazi St, Istiglaliyyat St)
    and are not tagged `highway=raceway`. Only a few connector ways are.
  - Pit lane: way [1513267145](https://www.openstreetmap.org/way/1513267145)
    (`highway=raceway`, `name=Pit Lane`, ~0.74 km).
  - Start line node 13826310746 (40.3725853, 49.8529141), finish line node
    13826310747 (40.3721915, 49.8517072). They are separate lines in Baku.
- Lap length 6.003 km, 20 turns, anticlockwise: official F1 / FIA circuit data
  ([FIA 2025 Baku circuit map](https://www.fia.com/system/files/decision-document/2025_baku_event_-_circuit_map_-_baku_2025.pdf),
  [Baku City Circuit](https://www.bakucitycircuit.com/en/news/97)). The direction matches the loop's
  orientation computed from OSM and the start→finish node order.

## Sketchfab reference
- None. The Sketchfab API was searched on 2026-12-01 with `downloadable=true` and the queries
  "baku circuit", "baku city circuit", "azerbaijan grand prix", "baku f1", "baku track", "baku",
  "azerbaijan", "baku 2026", "baku street circuit", "azerbaijan gp", "baku racetrack" and
  "f1 circuit 2026". No CC-licensed layout model of Baku exists. Tyler_Dave's F1 circuit series
  has no Baku entry. The only Baku-F1 hits are an Editorial-licence trophy and a
  non-downloadable Pirelli tyre.

## Colours
Hex values are estimates from race photos and broadcast imagery, matched to the references below:
- Kerbs: FIA-standard red/white flat kerbs. Baku has few raised kerbs because several were removed
  (T8 apex, T12 painted kerb). See [Baku City Circuit: Track changes](https://www.bakucitycircuit.com/en/news/97)
  and [Speedcafe: ten track changes](https://speedcafe.com/ten-track-changes-made-to-baku-street-circuit/).
- Barriers: concrete walls with debris fencing all the way round, and upgraded barrier
  systems since 2025 ([Euronews 2025](https://www.euronews.com/2025/10/02/baku-grand-prix-2025-welcomed-13000-visitors-as-city-boosted-f1-safety-and-capacity)).
  The wall dressing uses Azerbaijan flag blue/red/green ("Land of Fire") plus sponsor boards.
  The flag colours are the official ones (blue #00B5E2, red #EF3340, green #509E2F).
- Grandstands: temporary structures (20,000+ seats since 2025, per Euronews). The blue seats and
  white canopies are estimated from photos.
- Old City (Icheri Sheher) walls, Maiden Tower and Government House: the local yellow-beige
  Absheron limestone/sandstone ([F1 fan guide: castle walls, cobbled streets and the Caspian Sea](https://www.formula1.com/en/latest/article/castle-walls-cobbled-streets-and-the-caspian-sea-the-ultimate-fan-guide-to.5wH9VzKCwC6EckJ7AadhKO)).
- Flame Towers (blue glass façade, LED flame display at night) and the Caspian water colour: estimated from photos.

## Caveats
- The OSM loop is ~35 m shorter than the official 6.003 km. This is normal for road centrelines.
- Some relation members are generic road ways that carry other tags (`trunk`, `primary`,
  `residential`, one `service` way 639403533). The generator should take the way ids as given
  and not filter them on `highway=raceway`.
- `start_finish` uses the start line node. The finish/timing line is ~110 m before it (west).
- I could not verify the colours from official specifications. Grandstand seat, sponsor-board
  and run-off colours are the least certain. No painted run-off colour is set
  (Baku has hardly any run-off, only short escape roads).
- Landmark coordinates in `[notes]` are approximate (±50 m).
- The bbox is extended south-west beyond the 250 m margin so that the Caspian seafront and
  the Flame Towers are included.
