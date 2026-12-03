"""Universally enrich web/osm/<id>.json building & building:part records with
real-world OSM 3D architectural roof tags (roof:shape, roof:height,
roof:direction, roof:orientation) and any missing height/level tags from
cached live OSM XML (cache/osm_pit_live/<id>.xml).

100% universal and data-driven: zero hardcoded circuit names, IDs, or
coordinates. Aligns live XML polygons to each web/osm/<id>.json file's own
local coordinate frame via median matched-building centroid offset.
"""
import json
import math
import os
import re
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE_DIR = os.path.join(ROOT, "cache", "osm_pit_live")
OSM_DIR = os.path.join(ROOT, "web", "osm")

CARDINAL_DEG = {
    "N": 0.0, "NNE": 22.5, "NE": 45.0, "ENE": 67.5,
    "E": 90.0, "ESE": 112.5, "SE": 135.0, "SSE": 157.5,
    "S": 180.0, "SSW": 202.5, "SW": 225.0, "WSW": 247.5,
    "W": 270.0, "WNW": 292.5, "NW": 315.0, "NNW": 337.5,
}

SUPPORTED_ROOF_SHAPES = {
    "skillion", "gabled", "round", "dome", "pyramidal",
    "hipped", "half-hipped", "cone", "onion", "gambrel", "mansard",
}


def parse_num(val):
    if val is None:
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", str(val))
    return float(m.group(0)) if m else None


def parse_direction(val):
    if val is None:
        return None
    s = str(val).strip().upper()
    if s in CARDINAL_DEG:
        return CARDINAL_DEG[s]
    v = parse_num(s)
    return (v % 360.0) if v is not None else None


def poly_area_and_centroid(pts):
    n = len(pts)
    if n < 3:
        return 0.0, 0.0, 0.0
    s = 0.0
    cx = 0.0
    cz = 0.0
    for i in range(n):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % n]
        s += x0 * z1 - x1 * z0
        cx += x0
        cz += z0
    return abs(s) * 0.5, cx / n, cz / n


def load_tracks():
    html = open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
    m = re.search(r"window\.TRACKS\s*=\s*", html)
    tracks, _ = json.JSONDecoder().raw_decode(html, m.end())
    return tracks


def enrich_circuit(tid, tr):
    xml_path = os.path.join(LIVE_DIR, f"{tid}.xml")
    osm_path = os.path.join(OSM_DIR, f"{tid}.json")
    if not (os.path.exists(xml_path) and os.path.exists(osm_path)):
        return None

    osm = json.load(open(osm_path, encoding="utf-8"))
    root = ET.parse(xml_path).getroot()
    lat0, lon0 = tr["lat"], tr["lon"]
    cos0 = math.cos(math.radians(lat0))

    nodes = {}
    for nd in root.findall("node"):
        lat = float(nd.attrib["lat"])
        lon = float(nd.attrib["lon"])
        nodes[nd.attrib["id"]] = (
            (lon - lon0) * 111320.0 * cos0,
            (lat0 - lat) * 111320.0,
        )

    xml_blds = []
    for w in root.findall("way"):
        tags = {t.attrib["k"]: t.attrib["v"] for t in w.findall("tag")}
        if "building" not in tags and "building:part" not in tags:
            continue
        nds = [nodes[nd.attrib["ref"]] for nd in w.findall("nd") if nd.attrib["ref"] in nodes]
        if len(nds) >= 2 and nds[0] == nds[-1]:
            nds = nds[:-1]
        if len(nds) < 3:
            continue
        area, cx, cz = poly_area_and_centroid(nds)
        if area < 8.0:
            continue
        is_part = "building:part" in tags and "building" not in tags
        xml_blds.append({
            "cx": cx, "cz": cz, "area": area, "nv": len(nds),
            "is_part": is_part, "tags": tags, "name": tags.get("name", ""),
        })

    if not xml_blds:
        return (0, 0)

    # Extract existing buildings from web/osm/<tid>.json (coords stored in 0.5m units)
    osm_blds = []
    for idx, e in enumerate(osm):
        if e.get("c") != "b" or not e.get("r"):
            continue
        outer = [r[1] for r in e["r"] if r[0] == "o"]
        if not outer or len(outer[0]) < 6:
            continue
        f = outer[0]
        pts = [(f[i] * 0.5, f[i + 1] * 0.5) for i in range(0, len(f), 2)]
        area, cx, cz = poly_area_and_centroid(pts)
        if area < 8.0:
            continue
        is_part = str(e.get("k", "")).startswith("part:")
        osm_blds.append({
            "idx": idx, "e": e, "cx": cx, "cz": cz, "area": area,
            "nv": len(pts), "is_part": is_part, "name": e.get("n", ""),
        })

    # Compute exact translation offset (xml -> osm) from matching named or area-similar buildings
    dxs, dzs = [], []
    for xb in xml_blds:
        best = None
        best_d = 35.0
        for ob in osm_blds:
            if xb["is_part"] != ob["is_part"]:
                continue
            ratio = xb["area"] / max(ob["area"], 1e-6)
            if not (0.85 <= ratio <= 1.18):
                continue
            if abs(xb["nv"] - ob["nv"]) > 2:
                continue
            d = math.hypot(ob["cx"] - xb["cx"], ob["cz"] - xb["cz"])
            if d < best_d:
                best_d = d
                best = ob
        if best is not None:
            dxs.append(best["cx"] - xb["cx"])
            dzs.append(best["cz"] - xb["cz"])

    dx = sorted(dxs)[len(dxs) // 2] if len(dxs) >= 3 else 0.0
    dz = sorted(dzs)[len(dzs) // 2] if len(dzs) >= 3 else 0.0

    # Match each OSM building/part to its aligned live XML counterpart and enrich roof/height tags
    n_roofs = 0
    n_heights = 0
    for ob in osm_blds:
        best_xb = None
        best_score = 1e9
        for xb in xml_blds:
            if xb["is_part"] != ob["is_part"]:
                continue
            d = math.hypot((xb["cx"] + dx) - ob["cx"], (xb["cz"] + dz) - ob["cz"])
            if d > 4.5:
                continue
            ratio = xb["area"] / max(ob["area"], 1e-6)
            if not (0.70 <= ratio <= 1.42):
                continue
            sc = d + abs(1.0 - ratio) * 4.0
            if sc < best_score:
                best_score = sc
                best_xb = xb
        if best_xb is None:
            continue

        tags = best_xb["tags"]
        e = ob["e"]
        rs = str(tags.get("roof:shape", "")).strip().lower()
        if rs in SUPPORTED_ROOF_SHAPES:
            e["rs"] = rs
            n_roofs += 1
            rh = parse_num(tags.get("roof:height"))
            if rh is None and tags.get("roof:levels"):
                rl = parse_num(tags.get("roof:levels"))
                if rl is not None and rl > 0:
                    rh = rl * 3.0
            if rh is not None and rh > 0.2:
                e["rh"] = round(rh, 2)
            rd = parse_direction(tags.get("roof:direction"))
            if rd is not None:
                e["rd"] = round(rd, 1)
            ro = str(tags.get("roof:orientation", "")).strip().lower()
            if ro in ("along", "across"):
                e["ro"] = ro

        # Fill missing height / min_height / levels if live OSM has them
        if "h" not in e and "height" in tags:
            hv = parse_num(tags["height"])
            if hv is not None and 2.0 <= hv <= 150.0:
                e["h"] = round(hv, 2)
                n_heights += 1
        if "mh" not in e and "min_height" in tags:
            mhv = parse_num(tags["min_height"])
            if mhv is not None and 0.0 < mhv <= 120.0:
                e["mh"] = round(mhv, 2)
        if "l" not in e and "building:levels" in tags:
            lv = parse_num(tags["building:levels"])
            if lv is not None and 1 <= lv <= 40:
                e["l"] = int(round(lv))
        if "ml" not in e and "building:min_level" in tags:
            mlv = parse_num(tags["building:min_level"])
            if mlv is not None and 1 <= mlv <= 30:
                e["ml"] = int(round(mlv))

    if n_roofs > 0 or n_heights > 0:
        with open(osm_path, "w", encoding="utf-8") as f:
            json.dump(osm, f, separators=(",", ":"))
    return (n_roofs, n_heights, dx, dz, len(dxs))


def main():
    tracks = load_tracks()
    tot_r = 0
    tot_h = 0
    for tid, tr in tracks.items():
        res = enrich_circuit(tid, tr)
        if res is None:
            continue
        if len(res) == 5:
            nr, nh, dx, dz, nm = res
            tot_r += nr
            tot_h += nh
            if nr or nh:
                print(f"{tid:8s} enriched roofs={nr:2d} heights={nh:2d} (align dx={dx:+.1f}, dz={dz:+.1f} from {nm} blds)")
    print(f"Done: total enriched roofs={tot_r}, heights={tot_h}")


if __name__ == "__main__":
    main()
