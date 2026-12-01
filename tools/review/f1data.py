"""Real F1 car positions (OpenF1, 2023-2026) for one circuit, fitted onto the app's coordinates.

usage: python3 tools/review/f1data.py <slug>
writes review/<slug>/f1.json:
  fit:  rotation/scale/translation (+ mirror) from F1 x/y (0.1 m units) to app x/z (m), and fit quality
  track: on-track samples [x, z, height_m, s_along_lap]   (qualifying + race, several drivers)
  pit:   pit-lane samples [x, z, height_m]                 (race, from OpenF1 pit-stop records)
Raw downloads are cached in cache/openf1/."""
import json, os, sys, time, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timedelta
import numpy as np
from scipy import spatial

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE = os.path.join(ROOT, "cache", "openf1")
# app id -> OpenF1 circuit_short_name
CIRCUIT = {"au-1953": "Melbourne", "cn-2004": "Shanghai", "jp-1962": "Suzuka", "bh-2002": "Sakhir", "sa-2021": "Jeddah",
           "us-2022": "Miami", "ca-1978": "Montreal", "mc-1929": "Monte Carlo", "es-1991": "Catalunya", "at-1969": "Spielberg",
           "gb-1948": "Silverstone", "be-1925": "Spa-Francorchamps", "hu-1986": "Hungaroring", "nl-1948": "Zandvoort",
           "it-1922": "Monza", "es-2026": "Madring", "az-2016": "Baku", "sg-2008": "Singapore", "us-2012": "Austin",
           "mx-1962": "Mexico City", "br-1940": "Interlagos", "us-2023": "Las Vegas", "qa-2004": "Lusail", "ae-2009": "Yas Marina Circuit"}

def get(path, **q):
    url = "https://api.openf1.org/v1/" + path + ("?" + urllib.parse.urlencode(q, safe="<>:") if q else "")
    key = os.path.join(CACHE, urllib.parse.quote(path + "_" + json.dumps(q, sort_keys=True), safe="") + ".json")
    if os.path.exists(key): return json.load(open(key))
    os.makedirs(CACHE, exist_ok=True)
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "f1-trackmaps-review"}), timeout=120) as r:
                d = json.load(r)
            json.dump(d, open(key, "w")); time.sleep(0.4); return d
        except urllib.error.HTTPError as e:
            if e.code == 404: json.dump([], open(key, "w")); return []   # no data (e.g. driver did not run)
            print("   retry", path, e); time.sleep(3 * (attempt + 1))
        except Exception as e:
            print("   retry", path, e); time.sleep(3 * (attempt + 1))
    raise RuntimeError("OpenF1 request failed: " + url)

def sessions_for(short):
    out = []
    for year in (2026, 2025, 2024, 2023):
        ss = [s for s in get("sessions", year=year) if s.get("circuit_short_name") == short]
        q = [s for s in ss if s["session_name"] == "Qualifying"]; r = [s for s in ss if s["session_name"] == "Race"]
        if q and r and datetime.fromisoformat(r[0]["date_end"]) < datetime.now(datetime.fromisoformat(r[0]["date_end"]).tzinfo):
            out.append((year, q[0], r[0]))
    return out

def positions(sess, driver, t0=None, t1=None):
    q = {"session_key": sess["session_key"], "driver_number": driver}
    if t0: q["date>"] = t0
    if t1: q["date<"] = t1
    d = get("location", **q)
    return np.array([[p["x"], p["y"], p["z"]] for p in d if p["x"] or p["y"]], dtype=float)

def fit(f1xy, cl):
    """similarity transform (optionally mirrored) F1 (dm) -> app (m): rotation search on bounding-box centres,
    translation-only ICP, then trimmed ICP with scale (Umeyama)"""
    tree = spatial.cKDTree(cl)
    P = f1xy / 10.0
    bc = lambda A: (A.min(0) + A.max(0)) / 2
    rot = lambda a: np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    best = None
    for mir in (1, -1):
        Q0 = P * [1, mir]
        for ang in np.radians(np.arange(0, 360, 1.0)):
            Q = Q0 @ rot(ang).T; t = bc(cl) - bc(Q)
            for _ in range(6):  # translation-only refinement
                d, ii = tree.query(Q + t); k = d < np.percentile(d, 70); t += np.median(cl[ii[k]] - (Q + t)[k], axis=0)
            d, _ = tree.query(Q + t); sc = np.median(d)
            if best is None or sc < best[0]: best = (sc, mir, ang, t.copy())
    _, mir, ang, t = best
    s, Rtot, ttot = 1.0, rot(ang), t
    A = (P * [1, mir]) @ Rtot.T + ttot
    for _ in range(50):
        d, ii = tree.query(A); keep = d < np.percentile(d, 70)
        X, Y = A[keep], cl[ii[keep]]
        mx, my = X.mean(0), Y.mean(0); Xc, Yc = X - mx, Y - my
        U, S, Vt = np.linalg.svd(Yc.T @ Xc / len(X)); D = np.eye(2)
        if np.linalg.det(U @ Vt) < 0: D[1, 1] = -1
        Ri = U @ D @ Vt; si = np.trace(np.diag(S) @ D) / Xc.var(0).sum()
        A = si * (A - mx) @ Ri.T + my
        s *= si; Rtot = Ri @ Rtot; ttot = si * (ttot - mx) @ Ri.T + my
    d, _ = tree.query(A)
    return dict(mirror=mir, R=Rtot.tolist(), rotation_deg=float(np.degrees(np.arctan2(Rtot[1, 0], Rtot[0, 0]))), scale=s, t=ttot.tolist(),
                median=float(np.median(d)), p95=float(np.percentile(d, 95)), max=float(d.max()))

def apply(T, f1xy):
    return T["scale"] * ((f1xy / 10.0) * [1, T["mirror"]]) @ np.array(T["R"]).T + np.array(T["t"])

def fastest_laps(sess, drivers, k=8):
    """positions of each driver's fastest timed lap (sorted by lap time), as arrays [x, y, z] in F1 units"""
    out = []
    for dn in drivers:
        laps = [l for l in get("laps", session_key=sess["session_key"], driver_number=dn) if l.get("lap_duration") and l.get("date_start") and not l.get("is_pit_out_lap")]
        if not laps: continue
        l = min(laps, key=lambda l: l["lap_duration"]); t0 = datetime.fromisoformat(l["date_start"])
        p = positions(sess, dn, t0.isoformat(), (t0 + timedelta(seconds=l["lap_duration"])).isoformat())
        if len(p) > 30: out.append((l["lap_duration"], dn, p))
    out.sort(key=lambda t: t[0]); return out[:k]

def clusters(P, cell=6.0):
    """connected groups of points on a grid (8-neighbour); returns label per point"""
    key = {}; ij = np.floor(P / cell).astype(int)
    for k, (a, b) in enumerate(ij): key.setdefault((a, b), []).append(k)
    lab = -np.ones(len(P), int); cur = 0
    for start in key:
        if lab[key[start][0]] >= 0: continue
        st = [start]; 
        for k in key[start]: lab[k] = cur
        seen = {start}
        while st:
            a, b = st.pop()
            for da in (-1, 0, 1):
                for db in (-1, 0, 1):
                    q = (a + da, b + db)
                    if q in key and q not in seen:
                        seen.add(q); st.append(q)
                        for k in key[q]: lab[k] = cur
        cur += 1
    return lab

def main(slug):
    world = json.load(open(os.path.join(ROOT, "review", slug, "world.json")))
    short = CIRCUIT.get(world["id"])
    ss = sessions_for(short) if short else []
    if not ss: print(slug, "no OpenF1 sessions found"); return
    year, quali, race = ss[0]
    print(slug, "using", year, short, "sessions", quali["session_key"], race["session_key"])
    drivers = sorted({d["driver_number"] for d in get("drivers", session_key=race["session_key"])})
    # reference geometry in the app frame: OSM raceway lines (current layout) if available, else the app's centre line
    ref = np.vstack([np.array(r).reshape(-1, 2) for r in world.get("raceway", []) if len(r) >= 4]) if world.get("raceway") else np.c_[world["x"], world["z"]]
    dense = []
    for i in range(len(ref) - 1):
        a, b = ref[i], ref[i + 1]; L = np.hypot(*(b - a))
        if L < 40: dense += list(np.linspace(a, b, max(2, int(L / 1.5) + 1)))
    ref = np.array(dense) if dense else ref
    fl = fastest_laps(quali, drivers)
    racing = np.vstack([p for _, _, p in fl])
    T = fit(racing[:, :2], ref)
    print("  fit on %d fastest qualifying laps: rotation %.2f deg, scale %.4f, mirror %d, median %.2f m, p95 %.2f m" % (len(fl), T["rotation_deg"], T["scale"], T["mirror"], T["median"], T["p95"]))
    rxy = apply(T, racing[:, :2]); rtree = spatial.cKDTree(rxy)
    # all race positions of every driver: on-line samples feed the height profile, off-line clusters give the pit lane
    track, off = [], []
    for dn in drivers:
        p = positions(race, dn)
        if len(p) < 50: continue
        xy = apply(T, p[:, :2]); d, _ = rtree.query(xy)
        for (x, z), h, dd in zip(xy, p[:, 2] / 10.0, d):
            if dd < 4: track.append([round(x, 2), round(z, 2), round(h, 2)])
            elif 8 < dd < 80: off.append([round(x, 2), round(z, 2), round(h, 2)])
    track += [[round(x, 2), round(z, 2), round(h, 2)] for (x, z), h in zip(rxy, racing[:, 2] / 10.0)]
    pit = []
    if off:
        O = np.array(off); lab = clusters(O[:, :2], 5.0)
        big = np.bincount(lab).argmax(); pit = O[lab == big].tolist()
    cl = np.c_[world["x"], world["z"]]; ctree = spatial.cKDTree(cl); s_of = np.arange(len(cl)) * world["ds"]
    Tk = np.array(track); _, ii = ctree.query(Tk[:, :2]); Tk = np.c_[Tk, s_of[ii]]
    out = dict(year=year, circuit=short, sessions=[quali["session_key"], race["session_key"]], drivers=drivers, fit=T,
               fastest_laps=[[round(t, 3), dn] for t, dn, _ in fl], racing_line=[[round(a, 2), round(b, 2)] for a, b in rxy],
               source="OpenF1 /location (x, y, z in 0.1 m), /laps; fit to the app's OSM raceway lines", track=Tk.round(2).tolist(), pit=pit)
    json.dump(out, open(os.path.join(ROOT, "review", slug, "f1.json"), "w"))
    print("  saved %d on-line samples, %d pit-lane samples (largest off-line cluster)" % (len(track), len(pit)))

if __name__ == "__main__":
    for s in sys.argv[1:]: main(s)
