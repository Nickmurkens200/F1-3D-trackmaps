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

## Step 0 baseline (all circuits, before any fixes)
Validation of what the app builds today (`review/<slug>/validation.json`). Layout numbers are only shown where the F1 fit worked
(median < 15 m); elsewhere the automatic fit picked the wrong rotation and is redone in that circuit's step A.

| circuit | height source | elev. range (m) | max grade % | spikes >30 cm | F1 fit median (m) | centre line vs F1 mean / max (m) | off-track sections | barriers on track | barriers across pit | lone poles / all poles |
|---|---|---|---|---|---|---|---|---|---|---|
| abu-dhabi | dem-calibrated | 10.7 | 33.1 | 10 | 13.837 | 3.7 / 12.01 | 1 | 4 | 3 | 921 / 1768 |
| australia | lidar | 3.2 | 6.9 | 10 | 2.361 | 3.85 / 21.84 | 6 | 1 | 2 | 157 / 1762 |
| austria | lidar | 61.83 | 31.5 | 10 | 47.504 | fit to redo | – | 3 | 6 | 1207 / 1436 |
| azerbaijan | dem-calibrated | 26.8 | 13.2 | 0 | 106.098 | fit to redo | – | 3 | 2 | 14 / 1994 |
| bahrain | lidar | 16.7 | 5.0 | 5 | no F1 data | fit to redo | – | 0 | 0 | 1078 / 1810 |
| barcelona | dem-calibrated | 29.6 | 10.1 | 0 | 34.965 | fit to redo | – | 0 | 0 | 307 / 1556 |
| belgium | lidar | 102.2 | 15.9 | 0 | 9.572 | 2.72 / 19.5 | 2 | 1 | 6 | 1960 / 2336 |
| brazil | lidar | 43.3 | 17.4 | 10 | 18.058 | fit to redo | – | 1 | 11 | 890 / 1438 |
| canada | lidar | 8.7 | 10.4 | 10 | 8.973 | 2.94 / 9.52 | 1 | 12 | 0 | 1002 / 1456 |
| china | lidar | 4.6 | 7.4 | 10 | 7.188 | 2.61 / 8.36 | 0 | 0 | 0 | 115 / 1822 |
| great-britain | lidar | 11.3 | 7.3 | 0 | 61.545 | fit to redo | – | 3 | 3 | 1218 / 1964 |
| hungary | lidar | 35.8 | 8.0 | 0 | 9.183 | 2.79 / 7.44 | 0 | 0 | 2 | 254 / 1458 |
| italy | lidar | 13.06 | 18.2 | 10 | 20.165 | fit to redo | – | 0 | 4 | 450 / 1934 |
| japan | lidar | 42.67 | 14.8 | 10 | 3.169 | 1.82 / 5.99 | 0 | 18 | 2 | 1239 / 1938 |
| las-vegas | dem | 15.65 | 2.5 | 0 | 272.706 | fit to redo | – | 4 | 0 | 78 / 2082 |
| madrid | dem | 33.38 | 10.9 | 0 | 20.868 | fit to redo | – | 0 | 2 | 192 / 1814 |
| mexico | dem-calibrated | 2.8 | 2.3 | 0 | 9.182 | 3.28 / 10.73 | 1 | 1 | 5 | 936 / 1440 |
| miami | dem | 0.76 | 2.9 | 0 | 6.572 | 2.95 / 8.49 | 0 | 0 | 2 | 0 / 1806 |
| monaco | dem-calibrated | 42.0 | 16.5 | 8 | 35.388 | fit to redo | – | 1 | 5 | 160 / 1110 |
| netherlands | lidar | 10.3 | 6.8 | 5 | 3.591 | 2.5 / 8.01 | 0 | 1 | 3 | 817 / 1420 |
| qatar | dem | 10.09 | 7.8 | 0 | 12.535 | 2.7 / 7.71 | 0 | 0 | 2 | 826 / 1812 |
| saudi-arabia | dem | 2.46 | 2.9 | 0 | no F1 data | fit to redo | – | 0 | 0 | 0 / 2066 |
| singapore | lidar | 4.8 | 12.1 | 10 | 63.692 | fit to redo | – | 0 | 0 | 43 / 1652 |
| united-states | lidar | 31.01 | 20.8 | 10 | 6.072 | 3.28 / 8.32 | 0 | 1 | 1 | 1382 / 1838 |

Common to every circuit: a steel post every 6 m on both sides of the whole lap (1,100–2,300 per circuit), most of them not on a fence;
generated walls ignore the pit lane; kerbs on both sides of every corner; no 3D pit lane.

## Proposed order
Calendar order, starting with Albert Park (already in review): Albert Park, Shanghai, Suzuka, Bahrain, Jeddah, Miami, Montreal, Monaco,
Barcelona, Red Bull Ring, Silverstone, Spa, Hungaroring, Zandvoort, Monza, Madring, Baku, Singapore, COTA, Mexico, Interlagos, Las Vegas,
Lusail, Yas Marina.

## Open questions
- Sepang (2026 Bahrain GP in Malaysia) is not in the app; Jeddah is (cancelled in 2026). Add Sepang?
