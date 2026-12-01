# Sources – Autodromo Nazionale Monza (Italian Grand Prix, round 14)

## Geometry – OpenStreetMap
- Data © OpenStreetMap contributors, licensed under the Open Database License (ODbL 1.0). https://www.openstreetmap.org/copyright
- Pulled from the main OSM API (`api/0.6/relation/284565/full` and `api/0.6/map` for a bbox around the main straight) on 2026-12-01. The Overpass mirrors were overloaded (504).
- Circuit relation **284565** ("Autodromo Nazionale di Monza", type=circuit). Its 20 loop ways chain into a closed loop of **5.794 km** (official 5.793 km), clockwise. The pit lane is way 38168747 (role `pit_lane`). The start/finish is node 1828499259 (45.61896, 9.28117).
- Left out on purpose: the high-speed oval/banking (Sopraelevata Nord/Sud ways 19982933, 19983025, 34404729, 34404730, 231256008/9, 725687994/5, 1313097098, 1313098145/6), Raccordo Junior 34404709, Tondo 34405200, the motorcycle Variante del Rettifilo 38168756, the "Ex Circuito Pirelli" remains and area 1238685998.
- Turn count (11) and length are from the official F1/FIA circuit data.

## Reference model – Sketchfab
- "Autodromo Nazionale Monza Circuit 2020 layout" by **Tyler_Dave**, CC Attribution 4.0, https://sketchfab.com/3d-models/25ed955115094de382935aa6d1a1e9c6 (published 2026-07-15). Not downloaded; reference only.
- Other models checked: "Autodromo di Monza" by SidewalkNZ (0681c76087b242c6893198afb01335c8, CC-BY, 2026-10-30) is newer but is tagged as an F1 2010 game rip/layout, so it is older. "Monza Circuit 1998 layout" by Tyler_Dave is a historic layout.
- Caveat: the chosen model's tags say "ripped"/Assetto Corsa. Its provenance and CC licence may not be clean. Use it only as a visual reference and do not redistribute its meshes.

## Colours
These are approximate hex values judged from current (2024-2026) broadcast and press photos. The web sources below confirm the facts but not exact paint codes.
- 2024 €21 m renovation: full resurfacing (darker, smoother asphalt per Pirelli), kerbs replaced or lowered (Ascari, Parabolica), gravel back at Rettifilo and Roggia, layout unchanged. Sources: [GPblog tech preview](https://www.gpblog.com/en/tech/tech-preview-new-asphalt-could-be-a-decisive-factor-in-monza.html), [news.gp](https://news.gp/en/monzas-upgrades-what-new-2024-italian-grand-prix), [Autosport](https://www.autosport.com/f1/news/why-very-different-dark-monza-surface-could-be-bad-news-for-mercedes/10648245/), [Motorsport.com kerb changes](https://www.motorsport.com/f1/news/how-the-controversial-kerb-changes-have-really-altered-monza/10649313/).
- Parabolica asphalt run-off and the removed sausage kerb: [formula1.com](https://www.formula1.com/en/latest/article/sausage-kerbing-removed-from-parabolica-after-big-f3-crash.56tuSsCZHmOjYFi1uw81wS).
- Pit-building tensile roof being replaced by a permanent roof: [Motorsport Week](https://www.motorsportweek.com/2024/01/08/modernisation-work-starts-at-monza-in-e21-million-makeover/), [Il Giorno](https://www.ilgiorno.it/monza-brianza/cronaca/lavori-autodromo-monza-paddock-formula-uno-drv5tilf).
- Grandstands (Centrale part-roofed, concrete/plastic bleachers): [oversteer48](https://oversteer48.com/monza-grandstand-1-centrale/), [ticket-compare seating plan](https://ticket-compare.com/circuits/autodromo-nazionale-monza/seating-plan/).
- Banking (1955 reinforced-concrete Sopraelevata, disused and weathered): [Wikipedia – Monza Circuit](https://en.wikipedia.org/wiki/Monza_Circuit).

## Caveats
- **Grandstand seat colour is not verified.** No source states it, and the "sea of red" in photos is the tifosi, not the seats. The blue `#2f5d9e` is a placeholder; grey concrete is also plausible.
- Green run-off paint and yellow sausage kerbs are judged from photos only. Kerb positions changed in 2024.
- The pit roof may be a new permanent structure by 2026 (works approved in 2025-26). It is modelled here as a light grey/white roof.
- The bbox stretches south to 45.6085 to take in the whole south banking.
