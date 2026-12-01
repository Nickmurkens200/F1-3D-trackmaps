# F1 2026 – 3D track maps

A low-poly, stylised 3D map of every circuit on the 2026 F1 calendar, plus Bahrain (Sakhir), which was replaced in 2026 by the
"Bahrain GP in Malaysia" at Sepang (Sepang is included too). Each map is a standard **glTF 2.0 binary (`track.glb`)** that loads in
Blender, Unity, Unreal, Godot, three.js and so on, and comes with a small WebXR viewer (`index.html`) for watching it in VR.

**Watch online / in VR:** https://nickmurkens200.github.io/F1-3D-trackmaps/

## Folder layout

```
tracks/<NN-country-circuit>/
  track.glb       the 3D map (metres, Y up, -Z = north), one node per layer:
                  Terrain, TerrainSides, Water, Roads, Parking, Track, TrackMarkings,
                  Barriers, Buildings, Grandstands, Trees, Cars, Landmarks
  index.html      VR / desktop viewer for this track
  track.toml      research + settings (track ways, colours, area, Sketchfab reference)
  source.md       data sources, licences, colour references
  build-log.txt   what the builder found (lap length, buildings, trees ...)
viewer/           shared viewer (three.js r170, MIT) and page template
trackgen/         Rust tool that builds the maps from the data sources
```

## Tracks

| # | Grand Prix | Circuit | Folder | Lap in map / official | Size | Sketchfab reference model |
|---|---|---|---|---|---|---|
| 01 | Australian Grand Prix | Albert Park Circuit | [01-australia-albert-park](tracks/01-australia-albert-park/) | 5.294 km / 5.278 km | 31 MB | [Albert Park Circuit Melbourne 2018 layout](https://sketchfab.com/3d-models/98baf7817404430f9caaa5cee7a1c7a7) by Tyler_Dave |
| 02 | Chinese Grand Prix | Shanghai International Circuit | [02-china-shanghai](tracks/02-china-shanghai/) | 5.445 km / 5.451 km | 17 MB | [Shanghai International Circuit 2018 layout](https://sketchfab.com/3d-models/4d3365f4de6442a5ae56e8807c518c4f) by Tyler_Dave |
| 03 | Japanese Grand Prix | Suzuka International Racing Course | [03-japan-suzuka](tracks/03-japan-suzuka/) | 5.795 km / 5.807 km | 30 MB | [Suzuka](https://sketchfab.com/3d-models/3fb86f8c589748a9af81341db4ae8822) by SidewalkNZ |
| 04 | Bahrain Grand Prix | Bahrain International Circuit | [04-bahrain-sakhir](tracks/04-bahrain-sakhir/) | 5.404 km / 5.412 km | 21 MB | [Bahrain International Circuit](https://sketchfab.com/3d-models/e93b0a1892c44efebbe0a92bf1ff479d) by Tyler_Dave |
| 05 | Miami Grand Prix | Miami International Autodrome | [05-usa-miami](tracks/05-usa-miami/) | 5.408 km / 5.412 km | 16 MB | – |
| 06 | Canadian Grand Prix | Circuit Gilles Villeneuve | [06-canada-montreal](tracks/06-canada-montreal/) | 4.342 km / 4.361 km | 29 MB | [Circuit Gilles Villeneuve Montreal 2019 layout](https://sketchfab.com/3d-models/5875d33d5ddb44f4a6c1188ed6776fa8) by Tyler_Dave |
| 07 | Monaco Grand Prix | Circuit de Monaco | [07-monaco](tracks/07-monaco/) | 3.300 km / 3.337 km | 12 MB | [Circuit de Monaco F1](https://sketchfab.com/3d-models/77a7a29b4f5b4380970828e3f724e62f) by neosearch |
| 08 | Barcelona Grand Prix | Circuit de Barcelona-Catalunya | [08-spain-barcelona-catalunya](tracks/08-spain-barcelona-catalunya/) | 4.649 km / 4.657 km | 24 MB | [Barcelona-Catalunya Grand Prix 2023 layout](https://sketchfab.com/3d-models/60075d2b2d124fb18da7bfaa3b02fab1) by Tyler_Dave |
| 09 | Austrian Grand Prix | Red Bull Ring | [09-austria-red-bull-ring](tracks/09-austria-red-bull-ring/) | 4.296 km / 4.318 km | 31 MB | [Redbull Ring 2025 Layout](https://sketchfab.com/3d-models/f73494f1cdad41678cb85c59057baeb9) by Tyler_Dave |
| 10 | British Grand Prix | Silverstone Circuit | [10-britain-silverstone](tracks/10-britain-silverstone/) | 5.865 km / 5.891 km | 28 MB | [Silverstone Circuit 2024 layout](https://sketchfab.com/3d-models/bbaf4b12d5244c76998fd44f771fc0b3) by Tyler_Dave |
| 11 | Belgian Grand Prix | Circuit de Spa-Francorchamps | [11-belgium-spa-francorchamps](tracks/11-belgium-spa-francorchamps/) | 6.971 km / 7.004 km | 33 MB | [Circuit de Spa-Francorchamps 2022 layout](https://sketchfab.com/3d-models/ac681fbf548144498c130c3aa0adeb54) by Tyler_Dave |
| 12 | Hungarian Grand Prix | Hungaroring | [12-hungary-hungaroring](tracks/12-hungary-hungaroring/) | 4.355 km / 4.381 km | 22 MB | [Hungaroring 2020 layout](https://sketchfab.com/3d-models/33392c9fe6884df6b696ab84053fd0c7) by Tyler_Dave |
| 13 | Dutch Grand Prix | Circuit Zandvoort | [13-netherlands-zandvoort](tracks/13-netherlands-zandvoort/) | 4.244 km / 4.259 km | 17 MB | [Circuit Zandvoort 2023 layout](https://sketchfab.com/3d-models/cba9c3284344481a97e0fe881f78eb7c) by Tyler_Dave |
| 14 | Italian Grand Prix | Autodromo Nazionale Monza | [14-italy-monza](tracks/14-italy-monza/) | 5.775 km / 5.793 km | 42 MB | [Autodromo Nazionale Monza Circuit 2020 layout](https://sketchfab.com/3d-models/25ed955115094de382935aa6d1a1e9c6) by Tyler_Dave |
| 15 | Spanish Grand Prix | Madring (Circuito de Madring) | [15-spain-madrid-madring](tracks/15-spain-madrid-madring/) | 5.425 km / 5.414 km | 24 MB | – |
| 16 | Azerbaijan Grand Prix | Baku City Circuit | [16-azerbaijan-baku](tracks/16-azerbaijan-baku/) | 5.958 km / 6.003 km | 35 MB | – |
| 17 | Bahrain Grand Prix in Malaysia | Sepang International Circuit | [17-malaysia-sepang](tracks/17-malaysia-sepang/) | 5.541 km / 5.543 km | 21 MB | [Sepang International Circuit 2025 layout](https://sketchfab.com/3d-models/590bf243480e43f18e588a3908daa4df) by Tyler_Dave |
| 18 | Singapore Grand Prix | Marina Bay Street Circuit | [18-singapore-marina-bay](tracks/18-singapore-marina-bay/) | 4.954 km / 4.94 km | 21 MB | [Marina Bay Street Circuit](https://sketchfab.com/3d-models/e665d831c57546609d4c15287a6107b7) by Tyler_Dave |
| 19 | United States Grand Prix | Circuit of the Americas | [19-usa-austin-cota](tracks/19-usa-austin-cota/) | 5.494 km / 5.513 km | 24 MB | [circuit of the americas](https://sketchfab.com/3d-models/e1e94a86bba442309816bb7eb7fa1cb6) by amogusstrikesback2 |
| 20 | Mexico City Grand Prix | Autódromo Hermanos Rodríguez | [20-mexico-city](tracks/20-mexico-city/) | 4.305 km / 4.304 km | 26 MB | – |
| 21 | São Paulo Grand Prix | Autódromo José Carlos Pace (Interlagos) | [21-brazil-interlagos](tracks/21-brazil-interlagos/) | 4.295 km / 4.309 km | 25 MB | [(failed import) Interlagos Circuit 2023 layout](https://sketchfab.com/3d-models/4e5f0ebb2f2b48d289d5f6231c22512b) by Tyler_Dave |
| 22 | Las Vegas Grand Prix | Las Vegas Strip Circuit | [22-usa-las-vegas](tracks/22-usa-las-vegas/) | 6.192 km / 6.201 km | 24 MB | – |
| 23 | Qatar Grand Prix | Lusail International Circuit | [23-qatar-lusail](tracks/23-qatar-lusail/) | 5.413 km / 5.419 km | 28 MB | – |
| 24 | Abu Dhabi Grand Prix | Yas Marina Circuit | [24-abu-dhabi-yas-marina](tracks/24-abu-dhabi-yas-marina/) | 5.282 km / 5.281 km | 30 MB | [Yas Marina Circuit Abu Dhabi 2021 layout](https://sketchfab.com/3d-models/c41b4e19912b4d79886bcd8d7d2536af) by Tyler_Dave |

## How the maps are made

Everything is our own geometry and our own style; no photos or textures are used.

* **Layout and objects:** OpenStreetMap. The track uses the exact OSM ways of the current GP lap (circuit relations), chained into one
  closed loop. Pit lane, buildings, grandstands, barriers and fences, roads, car parks, lakes, sea and forests also come from OSM.
* **Height:** AWS Terrain Tiles (SRTM based), smoothed. The ground under the track is flattened and bridges are lifted.
* **Real-life colours:** measured from Esri World Imagery satellite tiles. The ground gets a small colour palette (k-means) taken from
  the real surface, and roofs, water, car parks and trees get the average real colour of their area. The imagery is only used to
  measure colours and is never put into the model.
* **Things you can't see from above:** kerbs, TecPro/sponsor barriers, grandstand seats, pit buildings, the start line and the asphalt
  use the real colours each research agent found for that circuit (`[colors]` in `track.toml`).
* **Style details:** cone pines, broadleaf trees or palms (depending on climate), red/white kerbs in corners, a checkered start line
  with a gantry, debris fences, a pit wall and parked cars, like the reference picture.
* **Sketchfab:** the newest CC-licensed layout model for each circuit is listed as a reference. These models are about 120 MB, and
  most are tagged as ripped from games, so they are not copied into this repo.

## Viewing in VR

The pages must be served over **HTTPS**, because WebXR needs it. The easiest way is GitHub Pages: repository *Settings → Pages →
Deploy from branch*, then open `https://<user>.github.io/<repo>/` in the Quest (or other headset) browser, pick a track and press
**Enter VR**.

* Right stick: up/down = zoom, left/right = rotate
* Left stick: move the map
* A / X: switch between table-top and life-size

To view it on a PC: `python3 -m http.server` in this folder, then open http://localhost:8000. Opening the file directly does not
work, because browsers block loading `track.glb` from `file://`.

## Using the maps in another program

Import `track.glb` directly. Blender: *File → Import → glTF*. Unity: install glTFast. Unreal: Interchange glTF importer.
Godot: drag it in. Colours are stored as vertex colours (`COLOR_0`), so keep "vertex color" enabled in the material if the importer
asks. 1 unit = 1 metre.

## Rebuilding / tuning a track

```bash
cd trackgen && cargo build --release && cd ..
TRACKMAPS_ROOT=. ./trackgen/target/release/trackgen 10-britain-silverstone   # or: all
```
Downloads are cached in `cache/`. You can tune a track in `track.toml` under `[build]`: tree style and count, track width,
`extra_raceways` (hand-drawn lines), `landmarks` (simple towers, spheres, Ferris wheels), `skip_way_ids`, and more; see
`trackgen/src/config.rs`.

## Licences / attribution

Map data © OpenStreetMap contributors, ODbL 1.0. Elevation: AWS Terrain Tiles (Mapzen, SRTM and others). Colours measured from Esri
World Imagery (Esri, Maxar, Earthstar Geographics). three.js © three.js authors, MIT.
