# Circuit progress

Goal: every circuit matches the real circuit as set up for an F1 race weekend (heights, layout, barriers, kerbs, run-off, pit lane).
Work one circuit at a time; a circuit is only **approved** after the owner replies "approved".

Project = the web app in `web/` (`web/index.html` + `web/osm`, `web/osm2`, `web/dem`, `web/lid`). Review tooling: `tools/review/` (see its README).
Review output per circuit: `review/<slug>/topdown.png`, `review/<slug>/elevation.png`, `review/<slug>/validation.json`.

## How the project stores a circuit (Step 0 findings)
- **Track line**: `window.TRACKS[id].p` in `web/index.html` – GPS-traced centre line (metres, x east / z south), Catmull-Rom smoothed and resampled to 2 m.
  Half width `W` per circuit in `META`.
- **Heights**: per lap sample. Source order: `web/lid/<id>.json` point heights if present, else the AWS terrain-tile DEM (`web/dem/<id>.json`,
  a surface model incl. trees/buildings) profile, low-pass filtered and **scaled to the published total elevation change** (`OFFICIAL_RANGE`).
  Terrain around the track blends into the track height within ~45 m. Banking from `BANKING` (Zandvoort, Madring).
- **Barriers**: (1) OSM barriers from `web/osm2/<id>.json` (`bar:wall/fence/guard_rail/jersey_barrier/tyres/retaining_wall`), drawn as-is;
  (2) generated barriers along the lap at offsets `bL/bR` wherever OSM has nothing on that side (concrete wall for street/semi-street, Tecpro for permanent);
  (3) a catch fence on top of generated walls where OSM has no fence; (4) **a steel post every 3 samples (6 m) on both sides along the whole lap**,
  regardless of whether a fence is there – the "random poles"; (5) floodlight poles on night races.
- **Pit lane**: not modelled in 3D – only the OSM raceway line painted into the ground texture. Generated walls ignore pit entry/exit.
- **Kerbs**: both sides wherever |curvature| > 1/230 m (dilated 14 m); one style (red/white).
- **Run-off**: per side, asphalt/grass/gravel bands from curvature + simulated speed (not from real data) when OSM is missing.

## Sources (shared)
- F1 car positions: OpenF1 API `/location`, `/laps`, `/pit` (2023–2026), https://openf1.org – owner confirmed OpenF1 alone is enough.
- Track layout reference: OpenStreetMap raceway lines (ODbL) in `web/osm`.
- Heights: Sketchfab reference models (aligned, measured along the road; `web/lid`), AWS Terrain Tiles (surface model, overall shape only),
  published total elevation change per circuit. LiDAR DTM per circuit: to be researched in step A of each circuit.

## Status
| # | Circuit | id | Status | Notes |
|---|---|---|---|---|
| 1 | Albert Park Circuit (Australian Grand Prix) | au-1953 | in review | |
| 2 | Shanghai International Circuit (Chinese Grand Prix) | cn-2004 | todo | |
| 3 | Suzuka International Racing Course (Japanese Grand Prix) | jp-1962 | todo | |
| 4 | Bahrain International Circuit (Bahrain Grand Prix) | bh-2002 | todo | |
| 5 | Jeddah Corniche Circuit (Saudi Arabian Grand Prix) | sa-2021 | todo | |
| 6 | Miami International Autodrome (Miami Grand Prix) | us-2022 | todo | |
| 7 | Circuit Gilles-Villeneuve (Canadian Grand Prix) | ca-1978 | todo | |
| 8 | Circuit de Monaco (Monaco Grand Prix) | mc-1929 | todo | |
| 9 | Circuit de Barcelona-Catalunya (Barcelona-Catalunya Grand Prix) | es-1991 | todo | |
| 10 | Red Bull Ring (Austrian Grand Prix) | at-1969 | todo | |
| 11 | Silverstone Circuit (British Grand Prix) | gb-1948 | todo | |
| 12 | Circuit de Spa-Francorchamps (Belgian Grand Prix) | be-1925 | todo | |
| 13 | Hungaroring (Hungarian Grand Prix) | hu-1986 | todo | |
| 14 | Circuit Zandvoort (Dutch Grand Prix) | nl-1948 | todo | |
| 15 | Autodromo Nazionale Monza (Italian Grand Prix) | it-1922 | todo | |
| 16 | Madring (Spanish Grand Prix) | es-2026 | todo | |
| 17 | Baku City Circuit (Azerbaijan Grand Prix) | az-2016 | todo | |
| 18 | Marina Bay Street Circuit (Singapore Grand Prix) | sg-2008 | todo | |
| 19 | Circuit of the Americas (United States Grand Prix) | us-2012 | todo | |
| 20 | Autódromo Hermanos Rodríguez (Mexico City Grand Prix) | mx-1962 | todo | |
| 21 | Autódromo José Carlos Pace (São Paulo Grand Prix) | br-1940 | todo | |
| 22 | Las Vegas Strip Circuit (Las Vegas Grand Prix) | us-2023 | todo | |
| 23 | Lusail International Circuit (Qatar Grand Prix) | qa-2004 | todo | |
| 24 | Yas Marina Circuit (Abu Dhabi Grand Prix) | ae-2009 | todo | |

## Open questions
- Sepang (2026 Bahrain GP in Malaysia) is not in the app; Jeddah is (cancelled in 2026). Add Sepang?
