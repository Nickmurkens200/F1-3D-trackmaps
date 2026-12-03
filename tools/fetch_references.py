"""Fetch real-life overhead aerial imagery (Esri World Imagery) centered on each
circuit's pit straight + real-life pit building photos (Wikimedia Commons API).

100% universal and data-driven: derives all GPS coordinates dynamically from
window.TRACKS[id].lat/lon and pit geometry in web/index.html, and circuit names
from META. Saves cached references under cache/references/<slug>/ (gitignored).

Usage:
  python3 tools/fetch_references.py          # all 24 circuits
  python3 tools/fetch_references.py belgium abu-dhabi
"""
import io, json, math, os, re, sys, time, urllib.parse, urllib.request
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_ROOT = os.path.join(ROOT, "cache", "references")
UA = "F1-3D-trackmaps-QA/1.0 (https://github.com/Nickmurkens200/F1-3D-trackmaps)"


def load_circuits_from_app():
    """Parse META and window.TRACKS dynamically from web/index.html."""
    html = open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
    m_tr = re.search(r"window\.TRACKS\s*=\s*", html)
    tracks, _ = json.JSONDecoder().raw_decode(html, m_tr.end())
    m_meta = re.search(r"const META = (\[[\s\S]*?\]);", html)
    meta_rows = []
    for line in m_meta.group(1).splitlines():
        mid = re.search(r"id:'([^']+)'", line)
        mslug = re.search(r"slug:'([^']+)'", line)
        mname = re.search(r"name:'([^']+)'", line)
        mplace = re.search(r"place:'([^']+)'", line)
        if mid and mslug and mname:
            meta_rows.append({
                "id": mid.group(1),
                "slug": mslug.group(1),
                "name": mname.group(1),
                "place": mplace.group(1) if mplace else "",
            })
    return meta_rows, tracks


def local_xz_to_latlon(lat0, lon0, x, z):
    """Convert local meters (+x east, +z south) to WGS84 (lat, lon)."""
    lat = lat0 - z / 111320.0
    lon = lon0 + x / (111320.0 * math.cos(math.radians(lat0)))
    return lat, lon


def deg2num(lat, lon, zoom):
    lat_rad = math.radians(lat)
    n = 2.0 ** zoom
    xtile = (lon + 180.0) / 360.0 * n
    ytile = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return xtile, ytile


def fetch_url(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_aerial_mosaic(lat, lon, span_m, out_path, zoom=17):
    """Fetch Esri World Imagery tiles covering a square of `span_m` around (lat, lon)."""
    # Choose zoom so 3x3 or 4x4 tiles comfortably cover span_m (~2.4 m/px at z16, ~1.2 m/px at z17)
    mpp = 156543.03392 * math.cos(math.radians(lat)) / (2 ** zoom)
    px_half = int(max(220, min(512, (span_m * 0.6) / mpp)))
    cx, cy = deg2num(lat, lon, zoom)
    tx0 = int(math.floor(cx - px_half / 256.0))
    tx1 = int(math.floor(cx + px_half / 256.0))
    ty0 = int(math.floor(cy - px_half / 256.0))
    ty1 = int(math.floor(cy + px_half / 256.0))
    # Cap grid size to 5x5 tiles
    if tx1 - tx0 > 4 or ty1 - ty0 > 4:
        return fetch_aerial_mosaic(lat, lon, span_m, out_path, zoom=zoom - 1)

    w = (tx1 - tx0 + 1) * 256
    h = (ty1 - ty0 + 1) * 256
    mosaic = Image.new("RGB", (w, h), (30, 35, 40))
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            url = f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{zoom}/{ty}/{tx}"
            try:
                tile = Image.open(io.BytesIO(fetch_url(url))).convert("RGB")
                mosaic.paste(tile, ((tx - tx0) * 256, (ty - ty0) * 256))
            except Exception:
                pass
    # Crop centered square
    px_c = (cx - tx0) * 256.0
    py_c = (cy - ty0) * 256.0
    box = (int(px_c - px_half), int(py_c - px_half), int(px_c + px_half), int(py_c + px_half))
    cropped = mosaic.crop(box).resize((640, 640), Image.Resampling.LANCZOS)
    cropped.save(out_path, "PNG")
    return True


def fetch_pit_photo(lat, lon, name, out_path, place=""):
    """Query Wikimedia Commons API (geosearch + strict circuit-name search) for a real-life pit building / pit lane photo."""
    candidates = []
    bad_words = ("map", "layout", "logo", "flag", "diagram", "svg", "track_map", "circuit_map", "plaque", "ice cream", "poster", "ticket")
    short_name = re.sub(r"\b(Circuit|International|Racing Course|Autodrome|Autódromo|Street|Strip|de|the|of)\b", "", name, flags=re.I).strip()
    city = place.split(",")[0].strip() if place else ""
    must_tokens = [w.lower() for w in re.split(r"[\s\-/]+", short_name + " " + city) if len(w) >= 4]

    def consider_pages(pages, geo_bonus=0):
        for pg in pages:
            title = pg.get("title", "")
            tl = title.lower()
            if any(bad in tl for bad in bad_words):
                continue
            ii = (pg.get("imageinfo") or [{}])[0]
            mime = ii.get("mime", "")
            if not mime.startswith("image/") or "svg" in mime:
                continue
            w, h = ii.get("width", 0), ii.get("height", 0)
            if w < 400 or h < 250:
                continue
            if geo_bonus == 0 and must_tokens and not any(tok in tl for tok in must_tokens):
                continue
            score = geo_bonus
            if "pit" in tl or "box" in tl: score += 6
            if "building" in tl or "garage" in tl or "paddock" in tl or "wing" in tl or "plaza" in tl: score += 5
            if "straight" in tl or "grid" in tl or "start" in tl: score += 3
            if w > h: score += 2
            candidates.append((score, title, ii.get("thumburl") or ii.get("url")))

    # Strategy 1: Targeted Commons search with strict parentheses so circuit name is mandatory
    queries = [
        f'"{name}" (pit OR paddock OR garage OR straight)',
        f'"{short_name}" (pit OR paddock OR garage OR grandstand OR circuit)',
        f'{short_name} Formula 1 (pit OR paddock OR start)',
    ]
    for q in queries:
        try:
            params = urllib.parse.urlencode({
                "action": "query",
                "generator": "search",
                "gsrsearch": q,
                "gsrnamespace": 6,
                "gsrlimit": 12,
                "prop": "imageinfo",
                "iiprop": "url|size|mime",
                "iiurlwidth": 640,
                "format": "json",
            })
            data = json.loads(fetch_url("https://commons.wikimedia.org/w/api.php?" + params).decode("utf-8"))
            consider_pages(list((data.get("query") or {}).get("pages", {}).values()), geo_bonus=0)
            if any(c[0] >= 9 for c in candidates):
                break
        except Exception:
            pass
        time.sleep(0.15)

    # Strategy 2: Geosearch within 1500m of pit straight on Wikimedia Commons (guaranteed real location!)
    try:
        params = urllib.parse.urlencode({
            "action": "query",
            "generator": "geosearch",
            "ggscoord": f"{lat:.5f}|{lon:.5f}",
            "ggsradius": 1500,
            "ggsnamespace": 6,
            "ggslimit": 20,
            "prop": "imageinfo",
            "iiprop": "url|size|mime",
            "iiurlwidth": 640,
            "format": "json",
        })
        data = json.loads(fetch_url("https://commons.wikimedia.org/w/api.php?" + params).decode("utf-8"))
        consider_pages(list((data.get("query") or {}).get("pages", {}).values()), geo_bonus=4)
    except Exception:
        pass

    candidates.sort(key=lambda x: -x[0])
    for score, title, url in candidates[:6]:
        try:
            raw = fetch_url(url, timeout=12)
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            im.thumbnail((640, 480), Image.Resampling.LANCZOS)
            im.save(out_path, "JPEG", quality=88)
            return title
        except Exception:
            continue
    return None


def main():
    os.makedirs(OUT_ROOT, exist_ok=True)
    meta_rows, tracks = load_circuits_from_app()
    wanted = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    for row in meta_rows:
        slug, tid, name = row["slug"], row["id"], row["name"]
        if wanted and slug not in wanted:
            continue
        T = tracks.get(tid)
        if not T or "lat" not in T or "lon" not in T:
            continue
        out_dir = os.path.join(OUT_ROOT, slug)
        os.makedirs(out_dir, exist_ok=True)
        # Center aerial on pit lane bounding box if available, else start/finish (p[0])
        pit = np.array(T.get("pit") or [], dtype=float).reshape(-1, 2)
        if len(pit) >= 4:
            cx, cz = float(pit[:, 0].mean()), float(pit[:, 1].mean())
            span = max(450.0, float(max(np.ptp(pit[:, 0]), np.ptp(pit[:, 1])) * 1.35))
        else:
            p0 = np.array(T["p"][:2], dtype=float)
            cx, cz = float(p0[0]), float(p0[1])
            span = 600.0
        lat, lon = local_xz_to_latlon(T["lat"], T["lon"], cx, cz)

        aerial_path = os.path.join(out_dir, "aerial.png")
        photo_path = os.path.join(out_dir, "photo.jpg")
        meta_path = os.path.join(out_dir, "meta.json")

        if not os.path.exists(aerial_path):
            fetch_aerial_mosaic(lat, lon, span, aerial_path)
        title = None
        if os.path.exists(meta_path):
            title = json.load(open(meta_path)).get("photo_title")
        bad_cached = title and any(b in title.lower() for b in ("lollards", "ice cream", "plaque", "marussia"))
        if not os.path.exists(photo_path) or bad_cached:
            if os.path.exists(photo_path):
                os.remove(photo_path)
            title = fetch_pit_photo(lat, lon, name, photo_path, place=row.get("place", ""))
            time.sleep(0.2)

        json.dump({
            "slug": slug, "id": tid, "name": name,
            "pit_lat": round(lat, 6), "pit_lon": round(lon, 6),
            "span_m": round(span, 1),
            "has_aerial": os.path.exists(aerial_path),
            "has_photo": os.path.exists(photo_path),
            "photo_title": title,
        }, open(meta_path, "w"), indent=2)
        print(f"{slug:15s} aerial={os.path.exists(aerial_path)} photo={os.path.exists(photo_path)} ({(title or 'none')[:55]})", flush=True)


if __name__ == "__main__":
    main()
