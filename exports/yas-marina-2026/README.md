# Yas Marina Circuit — 2026 Standalone 3D Package

This folder is a **100% standalone export** of the 2026 Yas Marina Circuit (Abu Dhabi Grand Prix), completely separated from all other F1 circuits so you can download and use it directly in other 3D apps, game engines, and telemetry tools.

## Included Files

| File | Description |
|---|---|
| `yas-marina-2026.glb` | Standard **glTF 2.0 binary** 3D model (`1:1` real-world metres, Y-up, `-Z` = north, XZ centered at origin `(0, 0)`). Includes all 40 cleanly named layers, PBR materials, and embedded textures. |
| `centerline.json` | Real 2026 F1 main track 3D centerline (`[x, y, z]` in metres, 5.304 km, real OpenF1 elevation profile `0.0–10.9 m`), aligned 1:1 to `yas-marina-2026.glb`. |
| `pitlane.json` | Exact 2026 pit lane 3D centerline (`8 m` width) + Turn 1 underground tunnel index range (`[322, 362]`), aligned 1:1 to `yas-marina-2026.glb`. |
| `metadata.json` | Summary metadata (origin offset, bounding metrics, layer names, texture info). |
| `index.html` | Self-contained Three.js viewer (`./lib/` bundled inside this folder — zero external dependencies). |
| `start-viewer.bat` / `start-viewer.sh` | One-click local launcher for Windows / macOS / Linux (starts a local HTTP server and opens the viewer automatically). |
| `lib/` | Bundled Three.js r170 runtime (`three.module.min.js`, `OrbitControls.js`, `GLTFLoader.js`, `BufferGeometryUtils.js`). |

## Opening Locally

- **Windows:** Double-click `start-viewer.bat` (auto-opens in your browser with the `.glb` loaded).
- **macOS / Linux:** Run `./start-viewer.sh` (or `python3 -m http.server 8080` inside this folder and open `http://localhost:8080/`).
- **Direct double-click on `index.html` (`file://`):** Because browsers block auto-fetching local `.glb` files over `file://`, click **Open yas-marina-2026.glb** (or drag and drop `yas-marina-2026.glb` onto the page).

## Coordinate System & Scale

- **Units:** `1.0 = 1 metre` (true 1:1 scale — F1 car `2.0 m` wide × `5.5 m` long fits exact real track & pit widths).
- **Axes:** Standard glTF 2.0 right-handed (`+X` = east, `+Y` = up, `-Z` = north).
- **Origin:** Centered cleanly at `(0, 0)` in XZ (`origin_offset_xz = [-4.56, -172.45]` relative to the multi-track web app).
- **Zero instancing extensions required:** All instanced meshes (palm trees, floodlight poles, start grid) are baked cleanly into standard glTF meshes with vertex colors preserved, ensuring universal compatibility.

## Named Layers inside `yas-marina-2026.glb`

- **Racing Track & Pit Lane:** `MainTrack_Asphalt`, `MainTrack_WhiteLines`, `MainTrack_Kerbs`, `PitLane_Asphalt`, `PitLane_WhiteLines`, `PitLane_Walls`, `PitLane_Kerbs`, `Turn1Tunnel_PortalsAndWalls`, `Turn1Tunnel_Interior`, `StartFinish_Line`, `StartGrid_Boxes`, `StartGantry_*`
- **2026 Run-offs, Kerbs & Connectors:** `Env_YasBlueRunoff`, `Env_GreyRunoff`, `Env_Grass`, `Env_AltTrackAsphalt`, `Env_PitEntrySandGore`, `Env_Kerbs_Red`, `Env_Kerbs_White`, `Env_Kerbs_Green`
- **Barriers & Fencing:** `Barriers_Concrete`, `Barriers_Armco`, `Barriers_RedTecpro`, `Barriers_WhiteTecpro`, `Barriers_CatchFencing`
- **Buildings (17 Yas Marina Landmarks):** `Buildings_Walls`, `Buildings_Roofs`, `Buildings_Trim`, `Buildings_Glass`, `Buildings_Garages`
- **Terrain & Scenery:** `Terrain_Island`, `Terrain_CrustSkirt`, `Terrain_BottomCap`, `PalmTrees_Trunks`, `PalmTrees_Fronds`, `Floodlights_Poles`, `Floodlights_Heads`

## Importing into Other Apps

- **Blender:** `File → Import → glTF 2.0 (.glb/.gltf)` → select `yas-marina-2026.glb`. All 40 layers appear neatly under `YasMarina_2026` in the Outliner.
- **Unity:** Drop `yas-marina-2026.glb` into `Assets/` (requires `com.unity.cloud.gltfast` or `UniGLTF`). Scale is already `1 unit = 1 m`.
- **Unreal Engine:** Drag `yas-marina-2026.glb` into the Content Browser (built-in glTF importer converts metres to cm automatically).
- **Godot 4:** Drop `yas-marina-2026.glb` directly into `res://` — native glTF 2.0 support preserves all layers and PBR materials.
- **Apple VisionOS / RealityKit / Quick Look:** Convert directly with `xcrun usdz_converter` or Reality Composer Pro (`File → Import` `.glb` → export `.usdz`).
- **Three.js / Web:** Load directly with `GLTFLoader`.

## Regenerating

```bash
NODE_PATH=$(npm root -g) node tools/export_yas_marina_glb.js
```
