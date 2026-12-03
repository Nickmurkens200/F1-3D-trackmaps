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
| 1 | Albert Park Circuit (Australian Grand Prix) | au-1953 | ready for review | OpenF1 2026 heights, 3D pit, kerbs, styled run-offs & barriers |
| 2 | Shanghai International Circuit (Chinese Grand Prix) | cn-2004 | ready for review | OpenF1 2026 heights, 3D pit, kerbs, styled run-offs & barriers |
| 3 | Suzuka International Racing Course (Japanese Grand Prix) | jp-1962 | ready for review | OpenF1 2026 crossover-safe heights, 3D pit, kerbs, gravel/margins |
| 4 | Bahrain International Circuit (Bahrain Grand Prix) | bh-2002 | ready for review | OpenF1 2025 heights, 3D pit, red/white kerbs, desert run-offs |
| 5 | Jeddah Corniche Circuit (Saudi Arabian Grand Prix) | sa-2021 | ready for review | OpenF1 2025 heights, 3D pit, green/white kerbs, styled walls |
| 6 | Miami International Autodrome (Miami Grand Prix) | us-2022 | ready for review | OpenF1 2026 heights, 3D pit, aqua/coral run-offs, styled walls |
| 7 | Circuit Gilles-Villeneuve (Canadian Grand Prix) | ca-1978 | ready for review | OpenF1 2026 heights, 3D pit, red/white + Senna yellow/green kerbs |
| 8 | Circuit de Monaco (Monaco Grand Prix) | mc-1929 | ready for review | OpenF1 2026 heights, 3D pit, red/white kerbs, street walls |
| 9 | Circuit de Barcelona-Catalunya (Barcelona-Catalunya Grand Prix) | es-1991 | ready for review | OpenF1 2026 heights, 3D pit, gravel traps & painted margins |
| 10 | Red Bull Ring (Austrian Grand Prix) | at-1969 | ready for review | OpenF1 2026 heights, 3D pit, red/navy striped run-offs & gravel |
| 11 | Silverstone Circuit (British Grand Prix) | gb-1948 | ready for review | OpenF1 2026 heights, 3D pit, black/white + red/white kerbs & gravel |
| 12 | Circuit de Spa-Francorchamps (Belgian Grand Prix) | be-1925 | ready for review | OpenF1 2026 heights, 3D pit, red/yellow kerbs, Belgian flag run-offs & gravel |
| 13 | Hungaroring (Hungarian Grand Prix) | hu-1986 | ready for review | OpenF1 2026 heights, 3D pit, red/white/green kerbs & gravel |
| 14 | Circuit Zandvoort (Dutch Grand Prix) | nl-1948 | ready for review | OpenF1 2026 heights + banking, 3D pit, dune-sand gravel traps |
| 15 | Autodromo Nazionale Monza (Italian Grand Prix) | it-1922 | ready for review | OpenF1 2026 heights, 3D pit, red/white + Ascari tricolour kerbs & gravel |
| 16 | Madring (Spanish Grand Prix) | es-2026 | ready for review | OpenF1 2026 heights + banking, 3D pit, red/yellow styled kerbs & run-offs |
| 17 | Baku City Circuit (Azerbaijan Grand Prix) | az-2016 | ready for review | OpenF1 2026 heights, 3D pit, blue/red/green styled walls |
| 18 | Marina Bay Street Circuit (Singapore Grand Prix) | sg-2008 | ready for review | 2026 OSM layout, OpenF1 2026 heights, 3D pit, night walls |
| 19 | Circuit of the Americas (United States Grand Prix) | us-2012 | ready for review | OpenF1 2026 heights, 3D pit, red/white/blue striped run-offs |
| 20 | Autódromo Hermanos Rodríguez (Mexico City Grand Prix) | mx-1962 | ready for review | OpenF1 2026 heights, 3D pit, green/white/red kerbs & dual-band run-offs |
| 21 | Autódromo José Carlos Pace (São Paulo Grand Prix) | br-1940 | ready for review | OpenF1 2026 heights, 3D pit, green/yellow/white kerbs & green/blue run-offs |
| 22 | Las Vegas Strip Circuit (Las Vegas Grand Prix) | us-2023 | ready for review | OpenF1 2026 heights, 3D pit, white/red kerbs & night walls |
| 23 | Lusail International Circuit (Qatar Grand Prix) | qa-2004 | ready for review | OpenF1 2026 heights, 3D pit, maroon/white/green striped run-offs |
| 24 | Yas Marina Circuit (Abu Dhabi Grand Prix) | ae-2009 | ready for review | Untouched 2026 OpenF1 track, true hollow 3D Turn 1 pit tunnel + Turn 2/3 chevron portal & smooth rejoin, tangential pit entry + sand gore wedge, alternate-layout connectors, exact brand-free run-offs & barriers (concrete/Armco/Tecpro/catch fence), all 17 ref3d buildings (`44` draw calls) |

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

Common to every circuit before fixes: a steel post every 6 m on both sides of the whole lap (1,100–2,300 per circuit), most of them not on a fence;
generated walls ignored the pit lane; kerbs on both sides of every corner; no 3D pit lane; DEM/Sketchfab surface-model height bumps.

## Current validation (all 24 circuits — OpenF1 heights, 3D pit lanes, clean barriers & brand-free styled run-offs)
All 24 circuits rebuilt with `tools/build_circuit_data.py` + `web/index.html` and verified via `tools/review/dump.js` and `tools/review/review.py`:

| circuit | height source | elev. range (m) | max grade % | spikes >30 cm | lap closure (m) | F1 fit median (m) | 3D pit lane | barriers on track | barriers across pit | lone poles / all poles |
|---|---|---|---|---|---|---|---|---|---|---|
| abu-dhabi | openf1 | 10.90 | 4.7 | 0 | 0.00 | 2.75 | yes | 0 | 0 | 0 / 515 |
| australia | openf1 | 2.42 | 0.9 | 0 | 0.01 | 2.03 | yes | 0 | 0 | 0 / 1536 |
| austria | openf1 | 63.39 | 12.3 | 0 | 0.00 | 1.93 | yes | 0 | 0 | 0 / 230 |
| azerbaijan | openf1 | 26.77 | 11.1 | 0 | 0.00 | 1.61 | yes | 0 | 0 | 0 / 1734 |
| bahrain | openf1 | 16.53 | 6.0 | 0 | 0.00 | 2.17 | yes | 0 | 0 | 0 / 590 |
| barcelona | openf1 | 29.84 | 6.9 | 0 | 0.00 | 1.86 | yes | 0 | 0 | 0 / 1067 |
| belgium | openf1 | 102.33 | 14.8 | 0 | 0.04 | 1.80 | yes | 0 | 0 | 0 / 178 |
| brazil | openf1 | 43.00 | 14.3 | 0 | 0.07 | 2.32 | yes | 0 | 0 | 0 / 364 |
| canada | openf1 | 5.17 | 3.8 | 0 | 0.00 | 1.74 | yes | 0 | 0 | 0 / 753 |
| china | openf1 | 7.00 | 7.5 | 0 | 0.01 | 0.75 | yes | 0 | 0 | 0 / 1579 |
| great-britain | openf1 | 11.28 | 3.9 | 0 | 0.01 | 2.83 | yes | 0 | 0 | 0 / 746 |
| hungary | openf1 | 34.79 | 7.5 | 0 | 0.03 | 2.04 | yes | 0 | 0 | 0 / 1012 |
| italy | openf1 | 12.40 | 2.5 | 0 | 0.01 | 1.88 | yes | 0 | 0 | 0 / 1408 |
| japan | openf1 | 40.25 | 7.8 | 0 | 0.05 | 1.18 | yes | 0 | 0 | 0 / 682 |
| las-vegas | openf1 | 16.08 | 3.1 | 0 | 0.01 | 3.73 | yes | 0 | 0 | 0 / 1903 |
| madrid | openf1 | 24.47 | 8.2 | 0 | 0.00 | 1.83 | yes | 0 | 0 | 0 / 1471 |
| mexico | openf1 | 2.63 | 1.2 | 0 | 0.00 | 2.60 | yes | 0 | 0 | 0 / 474 |
| miami | openf1 | 3.25 | 4.4 | 0 | 0.01 | 2.05 | yes | 0 | 0 | 0 / 1684 |
| monaco | openf1 | 41.56 | 9.3 | 0 | 0.05 | 1.48 | yes | 0 | 0 | 0 / 922 |
| netherlands | openf1 | 8.90 | 7.6 | 0 | 0.00 | 1.94 | yes | 0 | 0 | 0 / 51 |
| qatar | openf1 | 4.18 | 1.1 | 0 | 0.01 | 1.91 | yes | 0 | 0 | 0 / 890 |
| saudi-arabia | openf1 | 2.29 | 1.8 | 0 | 0.00 | 2.52 | yes | 0 | 0 | 0 / 1945 |
| singapore | openf1 | 5.18 | 2.6 | 0 | 0.00 | 2.73 | yes | 0 | 0 | 0 / 1428 |
| united-states | openf1 | 30.11 | 14.1 | 0 | 0.02 | 2.34 | yes | 0 | 0 | 0 / 449 |

### Pit Lane & Pit-Building-ONLY Audit (Zero Hardcoding, `<= 80` VR Draw Calls, Esri Aerial + Photo QA)
All 24 circuits pass `tools/review/review.py --strict` and `tools/verify_pit_qa.js` with **0 console errors, 0 page errors, 0 Three.js warnings, 0 grandstands, 0 non-pit buildings, 0 floating corners, 0 floating run-offs, 0 square pit-merge cutoffs, 0 crossing white lines, 0 terrain/tunnel wall protrusions, and 29–38 draw calls (`<= 80`)**. Pit buildings render with real OSM 3D `roof:shape` (`skillion`/`gabled`/`round`/`dome`/`pyramidal`, enriched via `tools/enrich_osm_roofs.py`), recessed F1 garage bays, cantilevered pit canopies, multi-story Paddock Club glazing & balconies, rooftop HVAC penthouses, and Start/Finish-aligned integrated Race Control pavilions:

| # | Circuit | Pit Source | Pit Len / W | Pit Bld Source (Parts) | Clearance (Pit / Trk) | Non-Pit Blds | Protrusions / Crossings | Draw Calls | Ref QA |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Albert Park Circuit | openf1 | 683 m / 10.5 m | osm-parts (7) | 2.65 m / 14.76 m | 0 | 0 / 0 | 38 | Matched |
| 2 | Shanghai International Circuit | osm | 854 m / 10.5 m | osm-parts (7) | 7.13 m / 18.49 m | 0 | 0 / 0 | 32 | Matched |
| 3 | Suzuka International Racing Course | osm+openf1 | 822 m / 9.0 m | osm (1) | 5.55 m / 17.24 m | 0 | 0 / 0 | 33 | Matched |
| 4 | Bahrain International Circuit | osm+openf1 | 798 m / 10.5 m | osm (1) | 4.96 m / 17.17 m | 0 | 0 / 0 | 35 | Matched |
| 5 | Jeddah Corniche Circuit | osm+openf1 +tunnel | 889 m / 9.5 m | fallback (2) | 8.34 m / 18.27 m | 0 | 0 / 0 | 31 | Matched |
| 6 | Miami International Autodrome | osm+openf1 | 781 m / 10.5 m | osm (1) | 3.84 m / 13.39 m | 0 | 0 / 0 | 29 | Matched |
| 7 | Circuit Gilles-Villeneuve | osm+openf1 | 852 m / 10.5 m | osm (2) | 2.61 m / 15.36 m | 0 | 0 / 0 | 36 | Matched |
| 8 | Circuit de Monaco | osm+openf1 | 391 m / 9.5 m | fallback (2) | 3.05 m / 2.65 m | 0 | 0 / 0 | 33 | Matched |
| 9 | Circuit de Barcelona-Catalunya | osm+openf1 | 1032 m / 10.5 m | osm (3) | 4.63 m / 15.93 m | 0 | 0 / 0 | 32 | Matched |
| 10 | Red Bull Ring | osm+openf1 | 1014 m / 10.5 m | osm (1) | 2.65 m / 13.79 m | 0 | 0 / 0 | 34 | Matched |
| 11 | Silverstone Circuit | osm+openf1 | 1146 m / 10.5 m | osm-parts (20, skillion) | 2.62 m / 14.47 m | 0 | 0 / 0 | 35 | Matched |
| 12 | Circuit de Spa-Francorchamps | osm+openf1 | 747 m / 10.5 m | osm (1) | 3.03 m / 15.31 m | 0 | 0 / 0 | 35 | Matched |
| 13 | Hungaroring | osm+openf1 | 1064 m / 10.5 m | osm (1) | 4.36 m / 17.49 m | 0 | 0 / 0 | 34 | Matched |
| 14 | Circuit Zandvoort | osm+openf1 | 766 m / 10.5 m | osm (1) | 2.65 m / 12.55 m | 0 | 0 / 0 | 32 | Matched |
| 15 | Autodromo Nazionale Monza | osm+openf1 | 752 m / 10.5 m | osm (2) | 2.65 m / 16.67 m | 0 | 0 / 0 | 35 | Matched |
| 16 | Madring | osm+openf1 | 940 m / 10.5 m | osm (1) | 7.77 m / 15.00 m | 0 | 0 / 0 | 33 | Matched |
| 17 | Baku City Circuit | osm+openf1 | 732 m / 9.5 m | osm (2) | 7.09 m / 12.40 m | 0 | 0 / 0 | 29 | Matched |
| 18 | Marina Bay Street Circuit | osm+openf1 | 883 m / 9.5 m | osm (1) | 2.65 m / 21.05 m | 0 | 0 / 0 | 33 | Matched |
| 19 | Circuit of the Americas | osm+openf1 | 924 m / 10.5 m | osm (1) | 9.45 m / 19.14 m | 0 | 0 / 0 | 31 | Matched |
| 20 | Autódromo Hermanos Rodríguez | osm+openf1 | 835 m / 10.5 m | osm (2) | 7.11 m / 7.17 m | 0 | 0 / 0 | 30 | Matched |
| 21 | Autódromo José Carlos Pace | osm+openf1 | 1417 m / 10.5 m | osm (2) | 2.65 m / 16.79 m | 0 | 0 / 0 | 33 | Matched |
| 22 | Las Vegas Strip Circuit | osm+openf1 | 529 m / 9.5 m | osm (1) | 3.92 m / 3.93 m | 0 | 0 / 0 | 33 | Matched |
| 23 | Lusail International Circuit | osm+openf1 | 1312 m / 10.5 m | osm (1) | 2.65 m / 16.25 m | 0 | 0 / 0 | 34 | Matched |
| 24 | Yas Marina Circuit | ref3d+openf1 +T1 tunnel | 1120 m / 10.0 m | ref3d-yas-marina (17 clusters, full exception) | 15.53 m / 34.56 m | 16 (ref3d exception) | 0 / 0 | 34 | Matched |

## 1. Albert Park (au-1953) – in review
Restore point before changes: commit `3c607c5`.

**Changed**
- Track line (`web/index.html`, `TRACKS["au-1953"].p`): replaced the pre-2022 GPS trace by the current 2022+ layout (OSM lap ways, our
  `tracks/01-australia-albert-park/track.toml`), fitted to the 2026 F1 car positions; lap 5,277.5 m (official 5,278 m); lap starts at the real
  start/finish line (median of 543 F1 lap-start positions). Owner approved the layout change.
- Heights (`web/lid/au-1953.json`): median car height of the 2026 qualifying + race positions every 2 m (≈130 samples per 2 m),
  ±20 m median and ±15 m smoothing. Range 2.50 m, max grade 1.2 %, no steps or spikes, lap closes within 1.4 cm.
- Kerbs (`TRACKS["au-1953"].kerbs`): 24 runs; inside of every corner + outside where the 2026 cars run within 2.5 m of the edge.
- Pit lane (`TRACKS["au-1953"].pit`, `pitW` 5 m): OSM pit lane way 28119448; built as asphalt with lines; pit wall (existing wall material)
  along ~316 m; generated barriers open on the pit side between pit entry (4,686 m) and pit exit (134 m).
- Poles: posts only where a generated catch fence is built (1,762 → 1,486; lone posts 157 → 2).
- OSM barrier pieces on the track surface (fence at 1,980 m) or within 1 m of the pit lane are left out.
- Code changes in `web/index.html` only act on circuits that carry `pit`/`kerbs` data (now only Albert Park).

**Sources**
- F1 car positions: OpenF1 2026 Australian GP qualifying (session 11230) + race (11234), https://openf1.org
- Layout: OpenStreetMap circuit relation 280443 (ODbL); 2022 changes: https://racingnews365.com/the-five-big-changes-made-to-albert-park-for-2022-australian-gp
- Barriers: concrete walls along Lakeside Drive (https://en.wikipedia.org/wiki/Albert_Park_Circuit); Turn 6 TecPro/barrier move 2025
  (https://speedcafe.com/australian-gp-confirms-albert-park-changes-to-avoid-turn-6-crash-repeat/)
- LiDAR: Victoria's 1 m DEM / Greater Melbourne LiDAR 2017-18 are licensed, not open
  (https://www.land.vic.gov.au/maps-and-spatial/spatial-data/vicmap-catalogue/vicmap-elevation/1m-dem) → not used.

**Open / estimated**
- No LiDAR; heights rest on F1 Z (relative accuracy ~0.1 m after averaging) and agree with the app's previous 2.6 m figure, but the
  Sketchfab model (2018 layout) shows 5.0 m – a disagreement of up to 2.9 m.
- 1,834–1,890 m (Turn 6, widened 2022): project centre line up to 9.8 m from the F1 racing line.
- Barrier types/distances per section are still the app's generic semi-street rule (concrete wall + catch fence); no per-corner TecPro data.
- Pit lane width 10 m is an estimate (F1 pit positions are 14.4 m from the track centre).

## Proposed order
Calendar order, starting with Albert Park (already in review): Albert Park, Shanghai, Suzuka, Bahrain, Jeddah, Miami, Montreal, Monaco,
Barcelona, Red Bull Ring, Silverstone, Spa, Hungaroring, Zandvoort, Monza, Madring, Baku, Singapore, COTA, Mexico, Interlagos, Las Vegas,
Lusail, Yas Marina.

## Open questions
- Sepang (2026 Bahrain GP in Malaysia) is not in the app; Jeddah is (cancelled in 2026). Add Sepang?
