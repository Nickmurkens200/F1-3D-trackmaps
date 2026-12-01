# Suzuka International Racing Course – sources

## Geometry
- **OpenStreetMap** – © OpenStreetMap contributors, licensed under the Open Database License (ODbL 1.0),
  https://www.openstreetmap.org/copyright
  - Circuit relation `284570` (type=circuit, "鈴鹿サーキット / Suzuka International Racing Course"),
    fetched via `https://api.openstreetmap.org/api/0.6/relation/284570/full.json` (Dec 2026).
    Its 40 track members sum to 5.813 km (official 5.807 km) and form a closed loop; plus pit lane way `120917578`.
  - Ways inside the bbox that were deliberately **excluded**: `183391653`, `411291883`, `411295346`, `411296898`
    (parallel/alternative ways around the Hitachi Astemo chicane, not in the circuit relation – escape roads / old
    chicane), `153525062` (South Course), `183309794` (East-course short-cut link), and all Motopia amusement-park
    ride/kart ways (`465…`, `466…`, `659…`, `1339…`, `153525698`).
  - Landmark positions (grandstands V1/V2/A1/S/R/Q/E/D, pit building, Circuit Wheel, Motopia, hotel) from
    `map.json` of the OSM API for the paddock area.
- Lap length 5.807 km, 18 turns: Formula 1 / FIA (formula1.com circuit page). The 2025 (East) and 2026 (West)
  resurfacing changed no layout (RacingNews365, Motorsport Week, Pirelli 2026 preview).
- Start/finish point interpolated on the main straight opposite V1 grandstand / pit-building centre –
  approximate (±30 m); there is no finish-line node in OSM.

## Sketchfab reference
- **"Suzuka"** by **SidewalkNZ**, CC Attribution (CC BY 4.0),
  https://sketchfab.com/3d-models/3fb86f8c589748a9af81341db4ae8822 – described as "F1 2010" (game track),
  i.e. the post-2003 / 2009+ GP layout that is geometrically the current one. ~1.7 M faces. Not downloaded.
- Alternative: Tyler_Dave's **"Suzuka Circuit 2001 layout"** (CC Attribution,
  https://sketchfab.com/3d-models/0b1085d93dfa4e81aab2c83c26bf185b) – the only Suzuka entry in his series, but it
  shows the **pre-2003** layout (old 130R and Casio Triangle chicane), so not chosen. Also existing:
  "suzuka circuit" by amogusstrikesback2 (Real Racing 3 rip, CC BY, 1fd9788a3690435dbee84bc0fcbf132f).
- Caveat: all of these are game rips uploaded under CC BY; their actual redistribution rights are doubtful.
  Use only as a visual reference, not as shipped geometry.

## Colours (approximate, from memory of broadcast/press photos; no direct colour-spec source found)
- Kerbs red/white everywhere: confirmed indirectly by Autosport/Motorsport.com/TopGear NL 2023 articles on the
  one-off black-and-yellow T2 "bee" kerbs ("kerbs are red-white throughout the circuit except Turn 2").
- Run-off: FIA 2025 track-change notes (via GPFans) mention realigned white and blue lines at T1, 2, 8, 9, 14, 15;
  no coloured run-off paint reported → `runoff_paint = []`. Gravel extended at Degner/130R (one source).
- Asphalt: dark, newly laid (East course Feb 2025, West course winter 2025/26 – Speedcafe, RacingNews365).
- Pit building / grandstand canopy: white/light grey structures rebuilt 2009 (Takenaka Corporation project page,
  Mobilityland press release); V2 grandstand is partly covered (motorsporttickets.com grandstand guide).
- Grandstand seat colour (blue), tyre-wall/TecPro and sponsor colours: best guess from TV images – **unverified**.
- Water: only Motopia pools; no lakes.

## Caveats
- Overpass mirror was heavily overloaded; geometry taken from the main OSM API circuit relation.
- Direction: Suzuka is a figure-of-eight; "clockwise" is the conventional listing (most corners right-handers on the
  east half, anticlockwise on the west half).
- Hex colours are estimates; please check against current photos before final art pass.
