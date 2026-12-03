"""Review + validation for one circuit, from what the app actually built (review/<slug>/world.json),
the real F1 car positions (review/<slug>/f1.json) and the height sources.

usage: python3 tools/review/review.py <slug> [...]
writes review/<slug>/topdown.png, elevation.png, validation.json and prints the report."""
import base64, json, os, sys
import numpy as np
from scipy import spatial, ndimage
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SKETCHFAB_DIRS = {"au-1953": ("01-australia-albert-park",), "cn-2004": ("02-china-shanghai",), "jp-1962": ("03-japan-suzuka",), "bh-2002": ("04-bahrain-sakhir",),
    "ca-1978": ("06-canada-montreal",), "es-1991": ("08-spain-barcelona-catalunya",), "at-1969": ("09-austria-red-bull-ring",), "gb-1948": ("10-britain-silverstone",),
    "be-1925": ("11-belgium-spa-francorchamps",), "hu-1986": ("12-hungary-hungaroring",), "nl-1948": ("13-netherlands-zandvoort",), "it-1922": ("14-italy-monza",),
    "sg-2008": ("18-singapore-marina-bay",), "us-2012": ("19-usa-austin-cota",), "br-1940": ("21-brazil-interlagos",), "ae-2009": ("24-abu-dhabi-yas-marina",)}
COL = {"wall": "#c0392b", "tecpro": "#2e6fd8", "fence": "#7f8c8d", "guard_rail": "#16a085", "jersey_barrier": "#d35400",
       "concrete": "#d35400", "retaining_wall": "#8e44ad", "tyres": "#111111", "safety_fence": "#16a085"}

def dem_grid(g):
    a = np.frombuffer(base64.b64decode(g["d"]), dtype="<i2").astype(float) / 10
    N = g["N"]; return dict(a=a.reshape(N, N), N=N, step=g["step"], x0=g["cx"] - g["half"], z0=g["cz"] - g["half"])

def dem_sample(G, x, z):
    fx = (x - G["x0"]) / G["step"]; fz = (z - G["z0"]) / G["step"]; N = G["N"]
    if fx < 0 or fz < 0 or fx > N - 1 or fz > N - 1: return np.nan
    i, j = min(N - 2, int(fx)), min(N - 2, int(fz)); tx, tz = fx - i, fz - j; a = G["a"]
    return (a[j, i] * (1 - tx) + a[j, i + 1] * tx) * (1 - tz) + (a[j + 1, i] * (1 - tx) + a[j + 1, i + 1] * tx) * tz

def loop_median(v, w):
    n = len(v); idx = (np.arange(n)[:, None] + np.arange(-w, w + 1)[None, :]) % n
    return np.nanmedian(v[idx], axis=1)

def _runs(mask):
    n = len(mask); out = []; i = 0
    if mask.all(): return [(0, n - 1)]
    st = int(np.argmin(mask))   # start at a False so runs don't wrap
    k = 0; cur = None
    for c in range(n + 1):
        j = (st + c) % n
        if mask[j] and cur is None: cur = st + c
        if (not mask[j] or c == n) and cur is not None: out.append((cur % n, (st + c - 1))); cur = None
    return out

def polyline_hits(px, pz, tree, maxd):
    d, i = tree.query(np.c_[px, pz]); return d, i

def main(slug):
    D = os.path.join(ROOT, "review", slug); W = json.load(open(os.path.join(D, "world.json")))
    F1 = json.load(open(os.path.join(D, "f1.json"))) if os.path.exists(os.path.join(D, "f1.json")) else None
    n, ds, Wd = W["n"], W["ds"], W["W"]
    x, z, y = map(np.array, (W["x"], W["z"], W["y"])); nx, nz = np.array(W["nx"]), np.array(W["nz"])
    s = np.arange(n) * ds
    bL, bR = np.array(W["bL"]), np.array(W["bR"])
    cl = np.c_[x, z]; ctree = spatial.cKDTree(cl)
    rep = {"circuit": W["name"], "id": W["id"], "slug": slug, "lap_m": round(W["L"], 1), "elevation_source": W["elevSrc"]}

    # ---------------- references along the lap
    refs = {}
    dem = json.load(open(os.path.join(ROOT, "web", "dem", W["id"] + ".json"))) if os.path.exists(os.path.join(ROOT, "web", "dem", W["id"] + ".json")) else None
    if dem:
        G = dem_grid(dem["near"]); prof = np.array([dem_sample(G, a, b) for a, b in zip(x, z)])
        refs["Terrain DEM (AWS Terrain Tiles, surface model)"] = prof
    lid = os.path.join(ROOT, "web", "lid", W["id"] + ".json")
    if os.path.exists(lid):
        raw_lid = json.load(open(lid))
        if isinstance(raw_lid, dict) and "s" in raw_lid:
            arr = np.array(raw_lid["s"], dtype=float) / 100.0
            v = np.interp(np.linspace(0, len(arr), n, endpoint=False), np.arange(len(arr)), arr, period=len(arr))
            refs["project height file (web/lid)"] = v
        else:
            L = np.array(raw_lid, dtype=float).reshape(-1, 3); lt = spatial.cKDTree(L[:, :2] / 4)
            d, ii = lt.query(cl); v = L[ii, 2] / 10; v[d > 7] = np.nan; refs["project height file (web/lid)"] = v
    # Sketchfab reference model profile (our tracks/ folder), fitted onto this centre line by translation
    import glob as _g
    for tp in _g.glob(os.path.join(ROOT, "tracks", "*", "sketchfab-reference", "track-profile.json")):
        folder = os.path.basename(os.path.dirname(os.path.dirname(tp)))
        if folder not in SKETCHFAB_DIRS.get(W["id"], ()): continue
        pr = np.array(json.load(open(tp))); q = np.c_[pr[:, 0], -pr[:, 1]]; off = cl.mean(0) - q.mean(0)
        for _ in range(40):
            dd, ii = ctree.query(q + off); kk = dd < np.percentile(dd, 70); off += np.median(cl[ii[kk]] - (q + off)[kk], axis=0)
        qt = spatial.cKDTree(q + off); dd, ii = qt.query(cl); v = pr[ii, 2].astype(float); v[dd > 7] = np.nan
        refs["Sketchfab reference model (%s)" % folder] = v
    f1prof = None
    if F1:
        T = np.array(F1["track"]); bins = np.round(T[:, 3] / ds).astype(int) % n
        acc = np.full(n, np.nan)
        for i in range(n):
            pass
        order = np.argsort(bins); b_sorted = bins[order]; h_sorted = T[order, 2]
        starts = np.searchsorted(b_sorted, np.arange(n)); ends = np.searchsorted(b_sorted, np.arange(n), side="right")
        med = np.array([np.median(h_sorted[a:e]) if e - a >= 5 else np.nan for a, e in zip(starts, ends)])
        good = ~np.isnan(med)
        if good.sum() > n * .5:
            med = np.interp(np.arange(n), np.where(good)[0], med[good], period=n)
            f1prof = ndimage.uniform_filter1d(loop_median(med, 10), 15, mode="wrap")
            refs["F1 car positions (OpenF1 Z, %d)" % F1["year"]] = f1prof

    # ---------------- elevation checks (on the project's track heights)
    g = np.diff(np.r_[y, y[0]]) / ds                      # grade between samples (closing segment included)
    gw = (np.roll(y, -5) - np.roll(y, 5)) / (10 * ds)     # grade over ±5 samples
    dg = np.abs(np.diff(np.r_[gw, gw[0]]))                # change of grade between neighbours
    spike = np.abs(y - loop_median(y, 10))
    step_idx = np.where(np.abs(np.diff(np.r_[y, y[0]])) > 0.25)[0]
    rep["elevation"] = {
        "min_m": round(float(y.min()), 2), "max_m": round(float(y.max()), 2), "range_m": round(float(y.max() - y.min()), 2),
        "max_grade_pct": round(float(np.abs(gw).max() * 100), 1),
        "max_grade_change_pct_per_sample": round(float(dg.max() * 100), 2),
        "worst_grade_change_at_m": [round(float(s[i]), 0) for i in np.argsort(-dg)[:5]],
        "steps_over_25cm": [round(float(s[i]), 0) for i in step_idx][:10],
        "spikes_over_30cm": [round(float(s[i]), 0) for i in np.where(spike > .3)[0]][:10],
        "lap_closure_step_m": round(float(abs(y[0] - y[-1])), 3),
        "vs_sources": {},
    }
    base = y - np.nanmedian(y)
    for name, v in refs.items():
        vv = v - np.nanmedian(v); dd = base - vv
        rep["elevation"]["vs_sources"][name] = {"source_range_m": round(float(np.nanmax(v) - np.nanmin(v)), 2),
            "mean_abs_diff_m": round(float(np.nanmean(np.abs(dd))), 2), "max_abs_diff_m": round(float(np.nanmax(np.abs(dd))), 2)}

    # ---------------- layout vs F1
    pit = np.array(F1["pit"]) if F1 and F1["pit"] else np.zeros((0, 3))
    if F1:
        RL = np.array(F1["racing_line"]); rtree = spatial.cKDTree(RL)
        dapp, _ = rtree.query(cl)                       # how far the project's centre line is from where the cars really drive
        dev = ndimage.maximum_filter1d(dapp, 25, mode="wrap")
        bad = dev > Wd + 2
        sections = [[round(float(s[a_]), 0), round(float(s[b_ % n]), 0), round(float(dapp[a_:b_ + 1].max()), 1)] for a_, b_ in _runs(bad)]
        rep["layout"] = {"f1_fit": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in F1["fit"].items() if k not in ("R", "t")},
            "fastest_laps_used": F1["fastest_laps"],
            "project_centreline_to_F1_racing_line_mean_m": round(float(dapp.mean()), 2), "p95_m": round(float(np.percentile(dapp, 95)), 2), "max_m": round(float(dapp.max()), 2),
            "sections_where_project_track_is_off_the_real_track [from_m, to_m, max_off_m]": sections,
            "pit_lane": {"f1_samples": len(pit), "modelled_in_project": bool(W.get("pit"))}}
        if W.get("pit"):
            pd2, _ = spatial.cKDTree(np.array(W["pit"])).query(pit[:, :2]) if len(pit) else (np.zeros(0), None)
            rep["layout"]["pit_lane"].update({"F1_pit_samples_to_project_pit_lane_median_m": round(float(np.median(pd2)), 2) if len(pd2) else None,
                "share_of_F1_pit_samples_within_6m_pct": round(float((pd2 < 6).mean() * 100), 1) if len(pd2) else None})

    # ---------------- barriers
    segs = []  # (kind, polyline Nx2, origin)
    for g_ in W["gen"]:
        idx = np.arange(g_["a"], g_["b"] + 1) % n; o = np.array(g_["off"])
        segs.append((g_["kind"], np.c_[x[idx] + nx[idx] * g_["side"] * o, z[idx] + nz[idx] * g_["side"] * o], "generated"))
    for m in W["mapped"]:
        pts = np.array(m["pts"]).reshape(-1, 2); segs.append((m["kind"], pts, "OSM"))
    if W.get("pit"):
        raw_pit = np.array(W["pit"])
        tu_mask = np.zeros(len(raw_pit), dtype=bool)
        for ta, tb in (W.get("pitLane") or {}).get("tunnels", []) or []:
            tu_mask[max(0, int(ta)):min(len(raw_pit), int(tb) + 1)] = True
        pitsrc = raw_pit[~tu_mask]
    else:
        pitsrc = pit[:, :2] if len(pit) else np.zeros((0, 2))
    pittree = spatial.cKDTree(pitsrc) if len(pitsrc) else None
    cross_track, too_close, cross_pit = [], [], []
    for kind, pl, org in segs:
        if len(pl) < 2: continue
        dense = np.vstack([np.linspace(pl[k], pl[k + 1], max(2, int(np.hypot(*(pl[k + 1] - pl[k])) / 1) + 1)) for k in range(len(pl) - 1)])
        d, ii = ctree.query(dense); edge = d - Wd
        if (edge < -0.3).any(): cross_track.append([kind, org, round(float(s[ii[np.argmin(edge)]]), 0), round(float(edge.min()), 2)])
        elif (edge < 0.8).any() and kind != "fence": too_close.append([kind, org, round(float(s[ii[np.argmin(edge)]]), 0), round(float(edge.min()), 2)])
        if pittree is not None:
            pdd, pii = pittree.query(dense); hit = pdd < (6.0 if W.get("pit") else 3.0)
            if hit.any() and (d[hit] > Wd + 0.5).any():   # crosses pit-lane samples away from the race track
                k = np.argmin(pdd); cross_pit.append([kind, org, round(float(s[ii[k]]), 0)])
    barrier_pts = np.vstack([np.vstack([np.linspace(pl[k], pl[k + 1], max(2, int(np.hypot(*(pl[k + 1] - pl[k])) / 1) + 1)) for k in range(len(pl) - 1)]) for _, pl, _ in segs if len(pl) > 1 and _ != "fence"]) if segs else np.zeros((0, 2))
    fence_pts = np.vstack([np.vstack([np.linspace(pl[k], pl[k + 1], max(2, int(np.hypot(*(pl[k + 1] - pl[k])) / 1) + 1)) for k in range(len(pl) - 1)]) for k_, pl, _ in segs if len(pl) > 1 and k_ in ("fence",)]) if any(k == "fence" for k, _, _ in segs) else np.zeros((0, 2))
    posts = np.array([p[:2] for p in W["posts"]]) if W["posts"] else np.zeros((0, 2))
    lone = 0
    if len(posts):
        ft = spatial.cKDTree(fence_pts) if len(fence_pts) else None
        dfen = ft.query(posts)[0] if ft else np.full(len(posts), np.inf)
        lone_mask = dfen > 1.5; lone = int(lone_mask.sum())
    rep["barriers"] = {"runs": len(segs), "generated_runs": sum(1 for _, _, o in segs if o == "generated"), "mapped_runs": sum(1 for _, _, o in segs if o == "OSM"),
        "crossing_track_surface": cross_track, "closer_than_0.8m_to_track_edge": too_close[:30], "crossing_pit_lane_or_pit_openings": cross_pit,
        "posts_total": len(posts), "lone_posts_not_on_a_fence_run": lone, "floodlight_poles": len(W["lights"])}

    # ---------------- plots
    fig, ax = plt.subplots(figsize=(14, 14))
    for sgn in (1, -1):
        ax.plot(np.r_[x + nx * sgn * Wd, x[0] + nx[0] * sgn * Wd], np.r_[z + nz * sgn * Wd, z[0] + nz[0] * sgn * Wd], color="#333", lw=.8)
    for kb in W["kerbs"]:
        a, b = kb[0], kb[1]; sides = [kb[2]] if len(kb) > 2 and kb[2] else (1, -1)
        idx = np.arange(a, b + 1) % n
        for sgn in sides: ax.plot(x[idx] + nx[idx] * sgn * (Wd + .7), z[idx] + nz[idx] * sgn * (Wd + .7), color="#e74c3c", lw=2.2, alpha=.8)
    if F1: RL = np.array(F1["racing_line"]); ax.scatter(RL[:, 0], RL[:, 1], s=.6, color="#3498db", label="F1 car positions (fastest qualifying laps)")
    for r in W.get("raceway", []): r = np.array(r).reshape(-1, 2); ax.plot(r[:, 0], r[:, 1], color="#2ecc71", lw=.7, alpha=.8)
    if len(pit): ax.scatter(pit[::3, 0], pit[::3, 1], s=.6, color="#f39c12", label="F1 pit-lane / pit-area positions")
    ax.plot([], [], color="#2ecc71", lw=.7, label="OSM raceway lines (current layout)")
    seen = set()
    for kind, pl, org in segs:
        lab = f"{kind} ({org})"; ax.plot(pl[:, 0], pl[:, 1], color=COL.get(kind, "#9b59b6"), lw=1.3 if org == "generated" else 2, ls="-" if org == "generated" else "--", label=None if lab in seen else lab); seen.add(lab)
    if len(posts): ax.scatter(posts[:, 0], posts[:, 1], s=.8, color="k", label="posts / poles")
    if W.get("pit"): Pp = np.array(W["pit"]); ax.plot(Pp[:, 0], Pp[:, 1], color="#e67e22", lw=3, alpha=.6, label="project pit lane")
    for wseg in W.get("pitwall", []) or []: ax.plot([wseg[0], wseg[2]], [wseg[1], wseg[3]], color="#c0392b", lw=2.5)
    if W["lights"]: L_ = np.array(W["lights"]); ax.scatter(L_[:, 0], L_[:, 1], s=6, color="#f1c40f", marker="^", label="floodlight poles")
    ax.plot(x[0], z[0], "g*", ms=16, label="start/finish (lap start)")
    if W["island"]: I = np.array(W["island"]).reshape(-1, 2); ax.plot(np.r_[I[:, 0], I[0, 0]], np.r_[I[:, 1], I[0, 1]], color="#8d6e63", lw=1, label="island edge")
    ax.set_aspect("equal"); ax.invert_yaxis(); ax.set_title(f"{W['name']} – top-down review (north up)"); ax.legend(loc="upper right", fontsize=7, markerscale=4)
    fig.tight_layout(); fig.savefig(os.path.join(D, "topdown.png"), dpi=110); plt.close(fig)

    fig, axs = plt.subplots(2, 1, figsize=(15, 8), sharex=False)
    axs[0].plot(s, y - np.median(y), color="k", lw=2, label="project track height")
    for name, v in refs.items(): axs[0].plot(s, v - np.nanmedian(v), lw=1, label=name)
    axs[0].set_ylabel("height (m, relative)"); axs[0].set_xlabel("distance along lap (m)"); axs[0].legend(fontsize=8); axs[0].grid(alpha=.3)
    axs[0].set_title(f"{W['name']} – elevation along the lap")
    axs[1].plot(s, gw * 100, color="k", lw=1, label="project grade (%)"); axs[1].plot(s, np.r_[dg] * 100 * 10, color="#e74c3c", lw=.8, label="grade change ×10 (bumps/dips)")
    if len(pit):
        d, ii = ctree.query(pit[:, :2]); off = d > Wd + 1
        axs[1].scatter(s[ii[off]], (pit[off, 2] - np.median(pit[off, 2])) * 10, s=2, color="#f39c12", label="F1 pit-lane height ×10 (rel.) at nearest lap distance")
    axs[1].set_xlabel("distance along lap (m)"); axs[1].legend(fontsize=8); axs[1].grid(alpha=.3)
    # ---------------- pit lane & buildings (Pit Building ONLY) audit
    pb = W.get("pitBuilding") or {}
    pl_meta = W.get("pitLane") or {}
    npb = W.get("nonPitBuildings") or {"grandstands": 0, "otherBuildings": 0}
    pit_len_m = 0.0; pit_d0 = pit_d1 = pit_a0 = pit_a1 = None
    if W.get("pit") and len(W["pit"]) >= 4:
        pp = np.array(W["pit"], dtype=float)
        pdiffs = np.diff(pp, axis=0)
        pit_len_m = float(np.hypot(pdiffs[:, 0], pdiffs[:, 1]).sum())
        d0, i0 = ctree.query(pp[0]); d1, i1 = ctree.query(pp[-1])
        pit_d0, pit_d1 = round(float(d0), 2), round(float(d1), 2)
        v0 = pp[min(3, len(pp) - 1)] - pp[0]; v0 = v0 / (np.linalg.norm(v0) + 1e-9)
        v1 = pp[-1] - pp[max(0, len(pp) - 4)]; v1 = v1 / (np.linalg.norm(v1) + 1e-9)
        t0 = np.array([-nz[i0], nx[i0]]); t1 = np.array([-nz[i1], nx[i1]])
        pit_a0 = round(float(np.degrees(np.arccos(np.clip(np.dot(v0, t0), -1.0, 1.0)))), 1)
        pit_a1 = round(float(np.degrees(np.arccos(np.clip(np.dot(v1, t1), -1.0, 1.0)))), 1)
    rep["pit_lane_geometry"] = {
        "exists": bool(W.get("pit") and len(W["pit"]) >= 6),
        "source": pl_meta.get("src"),
        "length_m": round(pit_len_m, 1),
        "width_m": pl_meta.get("width"),
        "entry_dist_m": pit_d0,
        "exit_dist_m": pit_d1,
        "entry_angle_deg": pit_a0,
        "exit_angle_deg": pit_a1,
        "max_turn_deg": pl_meta.get("maxTurnDeg"),
        "tunnels": pl_meta.get("tunnels", []),
        "terrain_protrusions": pl_meta.get("terrainProtrusions", 0),
    }
    rep["buildings"] = {
        "pitBuildingCount": int(pb.get("count", 0)),
        "pitBuildingParts": int(pb.get("parts", 0)),
        "pitBuildingSource": pb.get("source", "none"),
        "grandstandCount": int(npb.get("grandstands", 0)),
        "otherBuildingCount": int(npb.get("otherBuildings", 0)),
        "nonPitBuildingCount": int(npb.get("grandstands", 0)) + int(npb.get("otherBuildings", 0)),
        "refModelException": bool(npb.get("refModelException", False)),
        "minDistToPitEdge_m": pb.get("minDistToPitEdge"),
        "minDistToTrackEdge_m": pb.get("minDistToTrackEdge"),
        "maxFloatGap_m": pb.get("maxFloatGap", 0),
    }

    fig.tight_layout(); fig.savefig(os.path.join(D, "elevation.png"), dpi=110); plt.close(fig)
    json.dump(rep, open(os.path.join(D, "validation.json"), "w"), indent=1)
    print(json.dumps(rep, indent=1))
    return rep

if __name__ == "__main__":
    args = sys.argv[1:]
    strict = "--strict" in args
    slugs = [a for a in args if a != "--strict"]
    failures = []
    for a in slugs:
        rep = main(a)
        if strict:
            pg = rep["pit_lane_geometry"]
            bl = rep["buildings"]
            br = rep["barriers"]
            el = rep["elevation"]
            if not pg["exists"]: failures.append(f"{a}: missing pit lane")
            if (pg["terrain_protrusions"] or 0) > 0: failures.append(f"{a}: {pg['terrain_protrusions']} terrain protrusions over pit lane")
            if (pg["max_turn_deg"] or 0) > 25: failures.append(f"{a}: sharp pit turn {pg['max_turn_deg']} deg")
            if (pg["entry_dist_m"] is None or pg["entry_dist_m"] > 2.0) or (pg["exit_dist_m"] is None or pg["exit_dist_m"] > 2.0): failures.append(f"{a}: pit disconnected d0={pg['entry_dist_m']} d1={pg['exit_dist_m']}")
            if bl["pitBuildingCount"] < 1: failures.append(f"{a}: pitBuildingCount={bl['pitBuildingCount']}")
            if not bl.get("refModelException") and bl["nonPitBuildingCount"] != 0: failures.append(f"{a}: nonPitBuildingCount={bl['nonPitBuildingCount']}")
            if bl["minDistToPitEdge_m"] is not None and bl["minDistToPitEdge_m"] < 2.45: failures.append(f"{a}: pit building too close to pit edge ({bl['minDistToPitEdge_m']}m)")
            if bl["minDistToTrackEdge_m"] is not None and bl["minDistToTrackEdge_m"] < 2.45: failures.append(f"{a}: pit building too close to track edge ({bl['minDistToTrackEdge_m']}m)")
            if (bl["maxFloatGap_m"] or 0) > 0: failures.append(f"{a}: floating pit building corner")
            if len(el["spikes_over_30cm"]) > 0: failures.append(f"{a}: {len(el['spikes_over_30cm'])} height spikes")
            if len(br["crossing_track_surface"]) > 0: failures.append(f"{a}: barriers crossing track")
            if len(br["crossing_pit_lane_or_pit_openings"]) > 0: failures.append(f"{a}: barriers crossing pit")
            if br["lone_posts_not_on_a_fence_run"] > 0: failures.append(f"{a}: lone posts")
    if strict and failures:
        sys.stderr.write("STRICT AUDIT FAILED:\n  " + "\n  ".join(failures) + "\n")
        sys.exit(1)
