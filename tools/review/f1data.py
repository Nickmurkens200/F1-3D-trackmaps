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
    for attempt in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "f1-trackmaps-review"}), timeout=120) as r:
                d = json.load(r)
            json.dump(d, open(key, "w")); time.sleep(1.1); return d
        except urllib.error.HTTPError as e:
            if e.code == 404: json.dump([], open(key, "w")); return []
            wait = (8 if e.code == 429 else 3) * (attempt + 1)
            print("   retry", path, e, f"(wait {wait}s)"); time.sleep(wait)
        except Exception as e:
            print("   retry", path, e); time.sleep(4 * (attempt + 1))
    raise RuntimeError("OpenF1 request failed: " + url)

def sessions_for(short):
    out = []
    for year in (2026, 2025, 2024, 2023):
        ss = [s for s in get("sessions", year=year) if s.get("circuit_short_name") == short and not s.get("is_cancelled")]
        q = [s for s in ss if s["session_name"] == "Qualifying"]; r = [s for s in ss if s["session_name"] == "Race"]
        if q and r and datetime.fromisoformat(r[0]["date_end"]) < datetime.now(datetime.fromisoformat(r[0]["date_end"]).tzinfo):
            out.append((year, q[0], r[0]))
    return out

def positions(sess, driver, t0=None, t1=None):
    q = {"session_key": sess["session_key"], "driver_number": driver}
    if t0: q["date>"] = t0
    if t1: q["date<"] = t1
    d = get("location", **q)
    return np.array([[p["x"], p["y"], p["z"]] for p in d if p.get("x") or p.get("y")], dtype=float)

def fit(f1xy, cl):
    """similarity transform (optionally mirrored) F1 (dm) -> app (m):
    bidirectional chamfer search over 360 deg + mirrors, then scale-constrained trimmed Umeyama ICP"""
    tree = spatial.cKDTree(cl)
    P_all = f1xy / 10.0
    vox = {}
    for pt in P_all:
        k = (int(pt[0] // 8), int(pt[1] // 8))
        if k not in vox: vox[k] = pt
    P = np.array(list(vox.values())) if len(vox) > 50 else P_all[::max(1, len(P_all) // 800)]
    cl_sub = cl[::max(1, len(cl) // 400)]
    bc = lambda A: (A.min(0) + A.max(0)) / 2
    rot = lambda a: np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    best = None
    for mir in (1, -1):
        Q0 = P * [1, mir]
        for ang in np.radians(np.arange(0, 360, 2.0)):
            Q = Q0 @ rot(ang).T; t = bc(cl) - bc(Q)
            for _ in range(6):
                d, ii = tree.query(Q + t); k = d < np.percentile(d, 80)
                t += np.median(cl[ii[k]] - (Q + t)[k], axis=0)
            d1, _ = tree.query(Q + t)
            d2, _ = spatial.cKDTree(Q + t).query(cl_sub)
            sc = float(np.median(d1) + np.median(d2) + 0.25 * (np.percentile(d1, 85) + np.percentile(d2, 85)))
            if best is None or sc < best[0]: best = (sc, mir, ang, t.copy())
    _, mir, ang0, _ = best
    Q0 = P * [1, mir]
    for ang in ang0 + np.radians(np.arange(-3.0, 3.01, 0.25)):
        Q = Q0 @ rot(ang).T; t = bc(cl) - bc(Q)
        for _ in range(8):
            d, ii = tree.query(Q + t); k = d < np.percentile(d, 80)
            t += np.median(cl[ii[k]] - (Q + t)[k], axis=0)
        d1, _ = tree.query(Q + t)
        d2, _ = spatial.cKDTree(Q + t).query(cl_sub)
        sc = float(np.median(d1) + np.median(d2) + 0.25 * (np.percentile(d1, 85) + np.percentile(d2, 85)))
        if sc < best[0]: best = (sc, mir, ang, t.copy())
    _, mir, ang, t = best
    s, Rtot, ttot = 1.0, rot(ang), t
    A = (P * [1, mir]) @ Rtot.T + ttot
    for _ in range(50):
        d, ii = tree.query(A); keep = d < np.percentile(d, 80)
        X, Y = A[keep], cl[ii[keep]]
        mx, my = X.mean(0), Y.mean(0); Xc, Yc = X - mx, Y - my
        U, S, Vt = np.linalg.svd(Yc.T @ Xc / len(X)); D = np.eye(2)
        if np.linalg.det(U @ Vt) < 0: D[1, 1] = -1
        Ri = U @ D @ Vt; si = float(np.trace(np.diag(S) @ D) / max(Xc.var(0).sum(), 1e-6))
        si = float(np.clip(s * si, 0.97, 1.03) / s)
        A = si * (A - mx) @ Ri.T + my
        s *= si; Rtot = Ri @ Rtot; ttot = si * (ttot - mx) @ Ri.T + my
    Aall = s * ((P_all * [1, mir]) @ Rtot.T) + ttot
    d, _ = tree.query(Aall)
    return dict(mirror=mir, R=Rtot.tolist(), rotation_deg=float(np.degrees(np.arctan2(Rtot[1, 0], Rtot[0, 0]))), scale=float(s), t=ttot.tolist(),
                median=float(np.median(d)), p95=float(np.percentile(d, 95)), max=float(d.max()))

def apply(T, f1xy):
    return T["scale"] * ((f1xy / 10.0) * [1, T["mirror"]]) @ np.array(T["R"]).T + np.array(T["t"])

def invert(T, app_xy):
    R = np.array(T["R"])
    P = ((app_xy - np.array(T["t"])) / T["scale"]) @ R
    return (P * [1, T["mirror"]]) * 10.0

def fastest_laps(sess, k=6):
    """fetch all session laps in 1 request, then download location only for the k fastest drivers' best laps"""
    all_laps = get("laps", session_key=sess["session_key"])
    best_by_drv = {}
    for l in all_laps:
        if not (l.get("lap_duration") and l.get("date_start")) or l.get("is_pit_out_lap"):
            continue
        dn = l["driver_number"]
        if dn not in best_by_drv or l["lap_duration"] < best_by_drv[dn]["lap_duration"]:
            best_by_drv[dn] = l
    cands = sorted(best_by_drv.values(), key=lambda l: l["lap_duration"])
    out = []
    for l in cands:
        if len(out) >= k: break
        dn = l["driver_number"]; t0 = datetime.fromisoformat(l["date_start"])
        p = positions(sess, dn, t0.isoformat(), (t0 + timedelta(seconds=l["lap_duration"])).isoformat())
        if len(p) > 30: out.append((l["lap_duration"], dn, p))
    return out

def clusters(P, cell=6.0):
    """connected groups of points on a grid (8-neighbour); returns label per point"""
    key = {}; ij = np.floor(P / cell).astype(int)
    for k, (a, b) in enumerate(ij): key.setdefault((a, b), []).append(k)
    lab = -np.ones(len(P), int); cur = 0
    for start in key:
        if lab[key[start][0]] >= 0: continue
        st = [start]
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

def refit_existing(slug):
    """Re-fit an existing f1.json to world.json's centreline without re-downloading."""
    f1_path = os.path.join(ROOT, "review", slug, "f1.json")
    world = json.load(open(os.path.join(ROOT, "review", slug, "world.json")))
    old = json.load(open(f1_path))
    cl = np.c_[world["x"], world["z"]]; ctree = spatial.cKDTree(cl); s_of = np.arange(len(cl)) * world["ds"]
    rl_raw = invert(old["fit"], np.array(old["racing_line"]))
    T = fit(rl_raw, cl)
    print(f"{slug:15s} refit: rot={T['rotation_deg']:.2f} scale={T['scale']:.4f} mir={T['mirror']} med={T['median']:.2f}m p95={T['p95']:.2f}m")
    rxy = apply(T, rl_raw)
    tk_old = np.array(old["track"])
    tk_raw = invert(old["fit"], tk_old[:, :2])
    tk_xy = apply(T, tk_raw)
    _, ii = ctree.query(tk_xy)
    tk_new = np.c_[tk_xy, tk_old[:, 2], s_of[ii]]
    pit_new = []
    if old.get("pit"):
        po = np.array(old["pit"])
        pxy = apply(T, invert(old["fit"], po[:, :2]))
        pit_new = np.c_[pxy, po[:, 2]].round(2).tolist()
    ql_new = []
    for ql in old.get("quali_laps", []):
        qa = np.array(ql)
        qxy = apply(T, invert(old["fit"], qa[:, :2]))
        ql_new.append(np.c_[qxy, qa[:, 2]].round(2).tolist())
    old["fit"] = T
    old["racing_line"] = np.round(rxy, 2).tolist()
    old["track"] = np.round(tk_new, 2).tolist()
    old["pit"] = pit_new
    if ql_new: old["quali_laps"] = ql_new
    json.dump(old, open(f1_path, "w"))

def main(slug, max_race_drivers=3, refit=False):
    f1_path = os.path.join(ROOT, "review", slug, "f1.json")
    if refit and os.path.exists(f1_path):
        refit_existing(slug); return
    world = json.load(open(os.path.join(ROOT, "review", slug, "world.json")))
    short = CIRCUIT.get(world["id"])
    ss = sessions_for(short) if short else []
    if not ss: print(slug, "no OpenF1 sessions found"); return
    year, quali, race = ss[0]
    print(slug, "using", year, short, "sessions", quali["session_key"], race["session_key"])
    cl = np.c_[world["x"], world["z"]]; ctree = spatial.cKDTree(cl); s_of = np.arange(len(cl)) * world["ds"]
    fl = fastest_laps(quali, k=6)
    if not fl: print(slug, "no fastest laps found"); return
    racing = np.vstack([p for _, _, p in fl])
    T = fit(racing[:, :2], cl)
    print("  fit on %d fastest qualifying laps: rotation %.2f deg, scale %.4f, mirror %d, median %.2f m, p95 %.2f m" % (len(fl), T["rotation_deg"], T["scale"], T["mirror"], T["median"], T["p95"]))
    rxy = apply(T, racing[:, :2]); rtree = spatial.cKDTree(rxy)
    quali_laps = [np.c_[apply(T, p[:, :2]), p[:, 2] / 10.0].round(2).tolist() for _, _, p in fl]
    race_drivers = [dn for _, dn, _ in fl[:max_race_drivers]]
    track, off = [], []
    for dn in race_drivers:
        p = positions(race, dn)
        if len(p) < 50: continue
        xy = apply(T, p[:, :2]); d, _ = rtree.query(xy)
        for (x, z), h, dd in zip(xy, p[:, 2] / 10.0, d):
            if dd < 6: track.append([round(x, 2), round(z, 2), round(h, 2)])
            elif 8 < dd < 90: off.append([round(x, 2), round(z, 2), round(h, 2)])
    track += [[round(x, 2), round(z, 2), round(h, 2)] for (x, z), h in zip(rxy, racing[:, 2] / 10.0)]
    pit = []
    if off:
        O = np.array(off); lab = clusters(O[:, :2], 5.0)
        big = np.bincount(lab).argmax(); pit = O[lab == big].tolist()
    Tk = np.array(track); _, ii = ctree.query(Tk[:, :2]); Tk = np.c_[Tk, s_of[ii]]
    out = dict(year=year, circuit=short, sessions=[quali["session_key"], race["session_key"]], drivers=race_drivers, fit=T,
               fastest_laps=[[round(t, 3), dn] for t, dn, _ in fl], racing_line=[[round(a, 2), round(b, 2)] for a, b in rxy],
               quali_laps=quali_laps,
               source="OpenF1 /location (x, y, z in 0.1 m), /laps; fit to the app's GP centre line", track=Tk.round(2).tolist(), pit=pit)
    json.dump(out, open(f1_path, "w"))
    print("  saved %d on-line samples, %d pit-lane samples (largest off-line cluster)" % (len(track), len(pit)))

if __name__ == "__main__":
    refit = "--refit" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for s in args: main(s, refit=refit)
