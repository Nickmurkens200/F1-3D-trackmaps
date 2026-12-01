# Circuit de Spa-Francorchamps – sources

## Geometry
- OpenStreetMap, © OpenStreetMap contributors, licensed ODbL 1.0 (https://www.openstreetmap.org/copyright).
  - Circuit relation 284560 "Circuit de Spa Francorchamps" (type=circuit), fetched via
    `https://api.openstreetmap.org/api/0.6/relation/284560/full` on 2026-12-01.
  - 30 highway=raceway ways (listed in `track.toml`, racing order from La Source); summed length 7.003 km
    vs. official 7.004 km. Pit lane way 323851541 excluded from `raceway_way_ids`.
  - Start/finish = relation member node 258602622 (role "start").
  - Direction derived from the chained way geometry (negative signed area -> clockwise).
- Official length 7.004 km, 19 turns (formula1.com circuit page, https://www.formula1.com/en/racing/2026/belgium/circuit).

## 3D reference (not downloaded)
- "Circuit de Spa-Francorchamps 2022 layout" by Tyler_Dave, CC Attribution (CC BY 4.0),
  https://sketchfab.com/3d-models/ac681fbf548144498c130c3aa0adeb54
  Newest layout model found on Sketchfab (other hits: Tyler_Dave 1939/1992/1998/2009 layouts;
  SidewalkNZ "Circuit de Spa-Francorchamps" is described as "F1 2010", i.e. an older game-based layout).

## Colours
- Kerbs red/yellow: circuit's own statements that the track is known for its "yellow and red rumble strips"
  in Walloon colours (spa-francorchamps.be news, e.g. 24H Spa EWC Motos logo announcement;
  https://spa-francorchamps.be/en/news/275_the-spa-francorchamps-track-is-decked-out-in-new-colours).
- Painted run-off black/yellow/red at Raidillon (left, Eau Rouge to top of Raidillon) and Bus Stop exit:
  same circuit news item ("decked out in new colours"); hexes from the Belgian flag standard (#000000-ish, #FDDA24, #EF3340).
- Gravel traps (La Source, Raidillon, Les Combes, Stavelot, Blanchimont) and Raidillon grandstand:
  Autosport / Motorsport.com "Spa reveals Eau Rouge and Raidillon run-off changes",
  https://www.autosport.com/f1/news/spa-reveals-eau-rouge-and-raidillon-run-off-changes-in-latest-update/7087562/ ;
  The Race, https://the-race.com/formula-1/spa-to-add-five-gravel-traps-ahead-of-bike-racings-return
- Eau Rouge water colour: the stream is named for its iron-rich, reddish water (Wikipedia, Circuit de Spa-Francorchamps).
- Remaining colours (asphalt, grass, armco, concrete, fence, grandstand seats/roofs, pit building, TecPro)
  are estimates from general knowledge of race-weekend photos.

## Caveats
- Grandstand seat colour is uncertain (mixed across stands; dark grey chosen as neutral). TecPro / sponsor-board
  colours vary by event; red/yellow/black/white is an approximation.
- Some kerbs may carry other schemes (e.g. red/white) at certain corners; only the dominant red/yellow is set.
- Several web sources (spa-francorchamps.be, racefans.net, f1i.com) could not be fetched from the session;
  colour facts rely on search-result snippets.
- Overpass mirror was unresponsive; data came from the main OSM API instead.
