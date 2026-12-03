"""100% universal, zero-hardcoding F1 pit lane extractor and geometry conditioner.

Combines OpenF1 telemetry pit positions (multi-lap, stationary pit-box cluster
deduplication, lateral outlier rejection) with aligned OpenStreetMap raceway /
service ways (preserving OSM width and tunnel tags), then produces a smooth,
forward-oriented, tangent-matched pit polyline with zero gaps, knots, or kinks.
"""
import json, math, os
import numpy as np
from scipy import ndimage, spatial


def _cr_point(p0, p1, p2, p3, t):
    """Centripetal Catmull-Rom point between p1 and p2."""
    def d(a, b):
        return (math.hypot(b[0] - a[0], b[1] - a[1]) or 1e-4) ** 0.5
    t0 = 0.0
    t1 = t0 + d(p0, p1)
    t2 = t1 + d(p1, p2)
    t3 = t2 + d(p2, p3)
    u = t1 + (t2 - t1) * t
    def L(a, b, ta, tb):
        den = (tb - ta) or 1e-6
        return (((tb - u) * a[0] + (u - ta) * b[0]) / den,
                ((tb - u) * a[1] + (u - ta) * b[1]) / den)
    A1 = L(p0, p1, t0, t1); A2 = L(p1, p2, t1, t2); A3 = L(p2, p3, t2, t3)
    B1 = L(A1, A2, t0, t2); B2 = L(A2, A3, t1, t3)
    return L(B1, B2, t1, t2)


def _polyline_len(pts):
    if len(pts) < 2:
        return 0.0
    diffs = np.diff(pts, axis=0)
    return float(np.hypot(diffs[:, 0], diffs[:, 1]).sum())


def _resample_linear(pts, ds=2.0, vals=None):
    """Resample an open polyline to uniform arc-length spacing `ds`."""
    diffs = np.diff(pts, axis=0)
    segl = np.hypot(diffs[:, 0], diffs[:, 1])
    keep = np.r_[True, segl > 0.15]
    pts = pts[keep]
    if vals is not None:
        vals = vals[keep]
    if len(pts) < 2:
        return (pts, vals) if vals is not None else pts
    diffs = np.diff(pts, axis=0)
    acc = np.r_[0.0, np.cumsum(np.hypot(diffs[:, 0], diffs[:, 1]))]
    total = float(acc[-1])
    m = max(4, int(round(total / ds)))
    u = np.linspace(0.0, total, m + 1)
    out = np.c_[np.interp(u, acc, pts[:, 0]), np.interp(u, acc, pts[:, 1])]
    if vals is not None:
        return out, np.interp(u, acc, vals)
    return out


def _resample_catmull_rom(pts, ds=2.0, vals=None):
    """Smooth open polyline using centripetal Catmull-Rom spline + uniform arc-length resampling."""
    diffs = np.diff(pts, axis=0)
    segl = np.hypot(diffs[:, 0], diffs[:, 1])
    keep = np.r_[True, segl > 0.25]
    pts = pts[keep]
    if vals is not None:
        vals = vals[keep]
    n0 = len(pts)
    if n0 < 3:
        return _resample_linear(pts, ds, vals)
    # Phantom endpoints preserve start/end tangents
    ext = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    dense = []
    dense_v = [] if vals is not None else None
    for i in range(n0 - 1):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        seg = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        m = max(2, int(math.ceil(seg / 1.0)))
        for j in range(m):
            t = j / m
            dense.append(_cr_point(p0, p1, p2, p3, t))
            if vals is not None:
                dense_v.append(vals[i] * (1.0 - t) + vals[i + 1] * t)
    dense.append((float(pts[-1, 0]), float(pts[-1, 1])))
    if vals is not None:
        dense_v.append(float(vals[-1]))
    dense = np.array(dense, dtype=float)
    dense_v = np.array(dense_v, dtype=float) if vals is not None else None
    return _resample_linear(dense, ds, dense_v)


def _hermite_curve(p0, t0, p1, t1, ds=2.0):
    """Cubic Hermite curve from p0 (unit tangent t0) to p1 (unit tangent t1)."""
    dist = float(np.hypot(p1[0] - p0[0], p1[1] - p0[1]))
    if dist < 1.0:
        return np.array([p0, p1], dtype=float)
    # Scale tangents smoothly by chord length (gentle S-curve without overshoot)
    s = dist * 0.85
    m0 = t0 * s
    m1 = t1 * s
    k = max(4, int(round(dist / ds)))
    u = np.linspace(0.0, 1.0, k + 1)
    h00 = 2 * u ** 3 - 3 * u ** 2 + 1
    h10 = u ** 3 - 2 * u ** 2 + u
    h01 = -2 * u ** 3 + 3 * u ** 2
    h11 = u ** 3 - u ** 2
    pts = (h00[:, None] * p0 + h10[:, None] * m0 + h01[:, None] * p1 + h11[:, None] * m1)
    return pts


def _clean_openf1_pit(F1, P, W, cl, ctree):
    """Deduplicate stationary pit-box clusters & reject retired-car outliers from F1 pit data."""
    if not F1 or not F1.get("pit"):
        return np.zeros((0, 2)), None, 0.0
    raw = np.array(F1["pit"], dtype=float)
    if len(raw) < 20:
        return np.zeros((0, 2)), None, 0.0
    dp, ip = ctree.query(raw[:, :2])
    ok = (dp > W - 1.5) & (dp < 85.0)
    if ok.sum() < 20:
        return np.zeros((0, 2)), None, 0.0
    pts = raw[ok, :2]
    ip_ok = ip[ok]
    L, ds = P["L"], P["ds"]

    # Circular mean arc length finds the real pit corridor even if P[0] is elsewhere on the lap
    ang = ip_ok * ds / L * 2.0 * math.pi
    c_ang = math.atan2(float(np.mean(np.sin(ang))), float(np.mean(np.cos(ang))))
    s_center = (c_ang / (2.0 * math.pi) * L) % L
    s_rel = ((ip_ok * ds - s_center + L / 2.0) % L) - L / 2.0
    near_corridor = np.abs(s_rel) < 1100.0
    if near_corridor.sum() >= 20:
        pts = pts[near_corridor]
        ip_ok = ip_ok[near_corridor]

    # Spatial 2.0 m voxel deduplication collapses stationary tire-change clusters
    cell_xy = np.floor(pts / 2.0).astype(int)
    buckets = {}
    for idx_pt, (cx, cz) in enumerate(cell_xy):
        buckets.setdefault((int(cx), int(cz)), []).append(idx_pt)
    dedup = np.array([np.median(pts[idxs], axis=0) for idxs in buckets.values()], dtype=float)
    if len(dedup) < 8:
        return dedup, spatial.cKDTree(dedup) if len(dedup) else None, s_center

    # Reject extreme lateral outliers (retired cars pushed deep into garages)
    dd, ii = ctree.query(dedup)
    lat = (dedup[:, 0] - cl[ii, 0]) * P["nx"][ii] + (dedup[:, 1] - cl[ii, 1]) * P["nz"][ii]
    med_lat = float(np.median(lat))
    inlier = np.abs(lat - med_lat) < 28.0
    if inlier.sum() >= 8:
        dedup = dedup[inlier]
    return dedup, spatial.cKDTree(dedup), s_center


def _osm_alignment_shift(raw_osm, cl, n):
    """Exact mirror of prepOSM() median alignment shift in web/index.html."""
    race_pts = []
    for e in raw_osm:
        if e.get("c") == "hw:raceway":
            for _, f in e.get("r", []):
                race_pts.append(np.array(f, dtype=float).reshape(-1, 2) / 2.0)
    if not race_pts:
        return 0.0, 0.0
    all_rp = np.vstack(race_pts)
    dd, ii = spatial.cKDTree(all_rp).query(cl[::10])
    ok = dd < 40.0
    if ok.sum() <= n / 30:
        return 0.0, 0.0
    dx = float(np.median(all_rp[ii[ok], 0] - cl[::10][ok, 0]))
    dz = float(np.median(all_rp[ii[ok], 1] - cl[::10][ok, 1]))
    if math.hypot(dx, dz) > 25.0:
        return 0.0, 0.0
    return dx, dz


def _chain_osm_segments(segs, ctree, W, pftree):
    """Chain adjacent OSM pit segments without ever chaining across a track rejoin."""
    # Each chain: dict(pts=[[x,z],...], tu=[0|1,...], widths=[...])
    chains = [dict(pts=s["pts"].tolist(), tu=s["tu"].tolist(), widths=list(s["widths"])) for s in segs]

    def on_track(pt):
        return float(ctree.query(pt)[0]) < W * 0.65

    def unit_vec(a, b):
        dx, dz = b[0] - a[0], b[1] - a[1]
        l = math.hypot(dx, dz) or 1e-6
        return dx / l, dz / l

    while True:
        best_merge = None
        best_cost = 1e9
        for i in range(len(chains)):
            a = chains[i]["pts"]
            if len(a) < 2:
                continue
            for j in range(i + 1, len(chains)):
                b = chains[j]["pts"]
                if len(b) < 2:
                    continue
                # 4 endpoint combinations: (a_end, b_end)
                combos = [
                    (a[-1], unit_vec(a[-2], a[-1]), b[0], unit_vec(b[0], b[1]), 0),
                    (a[-1], unit_vec(a[-2], a[-1]), b[-1], unit_vec(b[-1], b[-2]), 1),
                    (a[0], unit_vec(a[1], a[0]), b[-1], unit_vec(b[-2], b[-1]), 2),
                    (a[0], unit_vec(a[1], a[0]), b[0], unit_vec(b[1], b[0]), 3),
                ]
                for pa, va, pb, vb, mode in combos:
                    gap = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
                    if gap > 6.5:
                        continue
                    # Never glue a new segment onto an endpoint that already rejoined the main track!
                    if on_track(pa) and on_track(pb):
                        continue
                    # Tangent continuity check: va points out of a, vb points into b (for modes 0,1)
                    # For modes 2,3 va points out of a[0] (backwards) and vb points into b (backwards)
                    dot = va[0] * vb[0] + va[1] * vb[1]
                    if mode in (2, 3):
                        # Reverse check: moving along b into a[0] should align with a[0]->a[1]
                        va_in = (-va[0], -va[1])
                        vb_out = (vb[0], vb[1]) if mode == 2 else (-vb[0], -vb[1])
                        dot = va_in[0] * vb_out[0] + va_in[1] * vb_out[1]
                    if dot < 0.25:  # > ~75 deg sharp kink -> reject perpendicular service roads
                        continue
                    # Cost prefers tiny gap, smooth continuation, and F1 pit proximity
                    ang_pen = (1.0 - dot) * 12.0
                    f1_pen = 0.0
                    if pftree is not None:
                        f1_pen = min(20.0, float(pftree.query(pa)[0])) * 0.25
                    cost = gap + ang_pen + f1_pen
                    if cost < best_cost:
                        best_cost = cost
                        best_merge = (i, j, mode)
        if best_merge is None:
            break
        i, j, mode = best_merge
        ci, cj = chains[i], chains[j]
        if mode == 0:
            ci["pts"] = ci["pts"] + cj["pts"][1:]
            ci["tu"] = ci["tu"] + cj["tu"][1:]
        elif mode == 1:
            ci["pts"] = ci["pts"] + cj["pts"][-2::-1]
            ci["tu"] = ci["tu"] + cj["tu"][-2::-1]
        elif mode == 2:
            ci["pts"] = cj["pts"] + ci["pts"][1:]
            ci["tu"] = cj["tu"] + ci["tu"][1:]
        else:
            ci["pts"] = cj["pts"][::-1] + ci["pts"][1:]
            ci["tu"] = cj["tu"][::-1] + ci["tu"][1:]
        ci["widths"].extend(cj["widths"])
        chains.pop(j)
    return chains


def _extract_osm_pit_chain(raw_osm, P, W, cl, ctree, dedup_f1, pftree, s_center):
    """Extract the best OSM pit lane chain from hw:raceway (and hw:service fallback if verified by F1)."""
    n, ds, L = P["n"], P["ds"], P["L"]
    dx, dz = _osm_alignment_shift(raw_osm, cl, n)
    has_f1 = pftree is not None and len(dedup_f1) >= 10

    def collect_segments(allowed_classes):
        segs = []
        for e in raw_osm:
            if e.get("c") not in allowed_classes:
                continue
            is_tu = 1.0 if e.get("tu") else 0.0
            ew = e.get("w")
            for role, f in e.get("r", []):
                if role != "l" or len(f) < 4:
                    continue
                arr = np.array(f, dtype=float).reshape(-1, 2) / 2.0 - [dx, dz]
                # Densify very long 2-pt segments slightly for accurate track distance check
                mid_pts = _resample_linear(arr, ds=8.0) if len(arr) < 5 else arr
                dt, it = ctree.query(mid_pts)
                if has_f1:
                    sr = ((it * ds - s_center + L / 2.0) % L) - L / 2.0
                    in_corridor = (np.abs(sr) < 1150.0).mean() > 0.45
                else:
                    sr = ((it * ds + L / 2.0) % L) - L / 2.0
                    in_corridor = (np.abs(sr) < 1050.0).mean() > 0.45
                if not in_corridor:
                    continue
                # Exclude segments completely ON the main racing line or far away from the circuit
                if float(dt.max()) < W * 0.72:
                    continue
                if float(dt.min()) > 75.0:
                    continue
                if float(dt.max()) > 105.0 and not (has_f1 and float(pftree.query(mid_pts)[0].min()) < 12.0):
                    continue
                # For non-raceway classes, require close F1 pit corroboration
                if e.get("c") != "hw:raceway":
                    if not has_f1 or (pftree.query(mid_pts)[0] < 10.0).mean() < 0.55:
                        continue
                segs.append(dict(
                    pts=arr,
                    tu=np.full(len(arr), is_tu, dtype=float),
                    widths=[float(ew)] if ew else [],
                ))
        return segs

    for allowed in ({"hw:raceway"}, {"hw:raceway", "hw:service", "hw:living_street"}):
        segs = collect_segments(allowed)
        if not segs:
            continue
        chains = _chain_osm_segments(segs, ctree, W, pftree)
        best_score = -1e9
        best_chain = None
        for ch in chains:
            pts = np.array(ch["pts"], dtype=float)
            L_ch = _polyline_len(pts)
            if L_ch < 220.0 or L_ch > 1550.0:
                continue
            sample_pts = _resample_linear(pts, ds=6.0)
            dt, _ = ctree.query(sample_pts)
            # Must spend its middle section actually off the main track
            if float(np.percentile(dt, 50)) < W * 0.85:
                continue
            # Reject huge alternate national/endurance loops far from F1 pit lane
            if float(np.percentile(dt, 90)) > 85.0 and not (has_f1 and float(np.median(pftree.query(sample_pts)[0])) < 14.0):
                continue
            d0 = float(ctree.query(pts[0])[0])
            d1 = float(ctree.query(pts[-1])[0])
            score = L_ch * 0.5
            # Reward endpoints that genuinely join the main track
            if d0 < W + 4.0:
                score += 600.0 - d0 * 25.0
            else:
                score -= d0 * 8.0
            if d1 < W + 4.0:
                score += 600.0 - d1 * 25.0
            else:
                score -= d1 * 8.0
            # Strongly reward OpenF1 pit lane corroboration
            if has_f1:
                df1_from_ch = pftree.query(sample_pts)[0]
                med_f1 = float(np.median(df1_from_ch))
                # Also check how well this chain covers the F1 pit points
                ch_tree = spatial.cKDTree(sample_pts)
                cov_f1 = float((ch_tree.query(dedup_f1)[0] < 12.0).mean())
                if med_f1 < 18.0:
                    score += 3000.0 + cov_f1 * 1800.0 - med_f1 * 60.0
                else:
                    score -= 1200.0
            if score > best_score:
                best_score = score
                best_chain = ch
        if best_chain is not None and best_score > 0:
            pts_c = np.array(best_chain["pts"], dtype=float)
            # For non-raceway fallback (street circuits), ensure it doesn't have sharp alley turns
            if allowed != {"hw:raceway"}:
                ds_c = np.diff(pts_c, axis=0)
                sl_c = np.hypot(ds_c[:, 0], ds_c[:, 1]) + 1e-9
                uc = ds_c / sl_c[:, None]
                if len(uc) > 1 and float(np.degrees(np.arccos(np.clip((uc[:-1] * uc[1:]).sum(axis=1), -1, 1))).max()) > 55.0:
                    continue
            src = "osm+openf1" if has_f1 else "osm"
            return (
                pts_c,
                np.array(best_chain["tu"], dtype=float),
                best_chain["widths"],
                src,
            )
    return None, None, [], None


def _extract_f1_fallback_chain(dedup_f1, P, W, cl, ctree, s_center):
    """Build a clean, knot-free pit polyline directly from deduplicated OpenF1 pit cells."""
    if len(dedup_f1) < 12:
        return None, None
    L, ds = P["L"], P["ds"]
    _, ip = ctree.query(dedup_f1)
    s_rel = ((ip * ds - s_center + L / 2.0) % L) - L / 2.0
    s_min, s_max = float(np.percentile(s_rel, 1)), float(np.percentile(s_rel, 99))
    if s_max - s_min < 180.0 or s_max - s_min > 1400.0:
        return None, None
    bins = np.arange(s_min, s_max + 1.0, 10.0)
    pts_out = []
    for b0 in bins:
        m = (s_rel >= b0 - 4.0) & (s_rel <= b0 + 14.0)
        if m.sum() >= 2:
            pts_out.append([float(np.median(dedup_f1[m, 0])), float(np.median(dedup_f1[m, 1]))])
    if len(pts_out) < 10:
        return None, None
    arr = np.array(pts_out, dtype=float)
    return arr, np.zeros(len(arr), dtype=float)


def _condition_pit_geometry(pts, tu, P, W, cl, ctree):
    """Orient forward, blend entry/exit tangentially onto main track, and Catmull-Rom smooth."""
    n, ds = P["n"], P["ds"]

    # 1. Orient strictly in forward race direction via net dot product along the whole pit lane
    segs = np.diff(pts, axis=0)
    mids = 0.5 * (pts[:-1] + pts[1:])
    _, imids = ctree.query(mids)
    fwd_dot = float(np.sum(segs[:, 0] * P["tx"][imids] + segs[:, 1] * P["tz"][imids]))
    if fwd_dot < 0:
        pts = pts[::-1].copy()
        tu = tu[::-1].copy()

    # 2. Resample gently first so endpoint trimming and tangent estimation are uniform
    pts, tu = _resample_catmull_rom(pts, ds=2.0, vals=tu)

    # 3. Trim redundant tail points already running deep inside the main track
    dt_all, _ = ctree.query(pts)
    st = 0
    while st < len(pts) - 10 and dt_all[st] < W * 0.42 and dt_all[st + 1] < W * 0.42:
        st += 1
    en = len(pts) - 1
    while en > st + 10 and dt_all[en] < W * 0.42 and dt_all[en - 1] < W * 0.42:
        en -= 1
    pts = pts[st:en + 1]
    tu = tu[st:en + 1]

    # 4. Smooth Hermite tangent-matched entry & exit blending into main track
    def blend_end(pts_arr, tu_arr, is_start):
        idx_tip = 0 if is_start else len(pts_arr) - 1
        d_tip, i_tip = ctree.query(pts_arr[idx_tip])
        d_tip = float(d_tip); i_tip = int(i_tip)
        # Measure pit tangent near the tip
        if is_start:
            v_pit = pts_arr[min(4, len(pts_arr) - 1)] - pts_arr[0]
        else:
            v_pit = pts_arr[-1] - pts_arr[max(0, len(pts_arr) - 5)]
        v_pit = v_pit / (np.linalg.norm(v_pit) + 1e-9)
        t_trk = np.array([P["tx"][i_tip], P["tz"][i_tip]])
        ang_deg = math.degrees(math.acos(float(np.clip(np.dot(v_pit, t_trk), -1.0, 1.0))))

        needs_blend = (d_tip > 1.2) or (ang_deg > 22.0)
        if not needs_blend:
            return pts_arr, tu_arr

        # If tip touches track abruptly (ang > 22 deg), trim ~18m off-track so Hermite can curve smoothly
        if d_tip <= 2.5 and ang_deg > 22.0 and len(pts_arr) > 20:
            trim_k = min(10, len(pts_arr) // 8)
            if is_start:
                pts_arr = pts_arr[trim_k:]; tu_arr = tu_arr[trim_k:]
            else:
                pts_arr = pts_arr[:-trim_k]; tu_arr = tu_arr[:-trim_k]
            idx_tip = 0 if is_start else len(pts_arr) - 1
            d_tip, i_tip = ctree.query(pts_arr[idx_tip])
            d_tip = float(d_tip); i_tip = int(i_tip)

        if is_start:
            v_end = pts_arr[min(5, len(pts_arr) - 1)] - pts_arr[0]
            v_end = v_end / (np.linalg.norm(v_end) + 1e-9)
        else:
            v_beg = pts_arr[-1] - pts_arr[max(0, len(pts_arr) - 6)]
            v_beg = v_beg / (np.linalg.norm(v_beg) + 1e-9)
        v_ref = v_end if is_start else v_beg

        # Pick ramp length that lands on a track point whose tangent aligns with pit direction
        # (prevents jumping around a tight hairpin right before pit entry or after pit exit)
        target_ramp = max(28.0, min(80.0, d_tip * 3.8 + 18.0))
        best_j = (i_tip - int(round(target_ramp / ds))) % n if is_start else (i_tip + int(round(target_ramp / ds))) % n
        best_sc = -1e9
        for cand_m in np.linspace(12.0, target_ramp, 12):
            step_i = max(2, int(round(cand_m / ds)))
            jc = (i_tip - step_i) % n if is_start else (i_tip + step_i) % n
            tc = np.array([P["tx"][jc], P["tz"][jc]])
            chord = (pts_arr[0] - cl[jc]) if is_start else (cl[jc] - pts_arr[-1])
            clen = float(np.linalg.norm(chord)) + 1e-9
            cu = chord / clen
            align = float(np.dot(tc, cu)) + float(np.dot(v_ref, cu))
            sc = align * 2.0 + (cand_m / target_ramp) * 0.6
            if float(np.dot(tc, v_ref)) < 0.15:
                sc -= 3.0
            if sc > best_sc:
                best_sc = sc
                best_j = jc
        j_join = best_j
        p_join = cl[j_join]
        t_join = np.array([P["tx"][j_join], P["tz"][j_join]])

        if is_start:
            curve = _hermite_curve(p_join, t_join, pts_arr[0], v_end, ds=2.0)
            pts_out = np.vstack([curve[:-1], pts_arr])
            tu_out = np.r_[np.zeros(len(curve) - 1, dtype=float), tu_arr]
        else:
            curve = _hermite_curve(pts_arr[-1], v_beg, p_join, t_join, ds=2.0)
            pts_out = np.vstack([pts_arr, curve[1:]])
            tu_out = np.r_[tu_arr, np.zeros(len(curve) - 1, dtype=float)]
        return pts_out, tu_out

    pts, tu = blend_end(pts, tu, is_start=True)
    pts, tu = blend_end(pts, tu, is_start=False)

    # 5. Final Catmull-Rom + light Gaussian anti-kink pass (pinning first & last 3 pts on track)
    pts, tu = _resample_catmull_rom(pts, ds=2.0, vals=tu)
    if len(pts) >= 15:
        smx = ndimage.gaussian_filter1d(pts[:, 0], sigma=2.2, mode="nearest")
        smz = ndimage.gaussian_filter1d(pts[:, 1], sigma=2.2, mode="nearest")
        m = len(pts)
        w = np.ones(m, dtype=float)
        ramp = min(6, m // 5)
        for k in range(ramp):
            f = k / float(ramp)
            w[k] = f
            w[m - 1 - k] = f
        pts[:, 0] = pts[:, 0] * (1.0 - w) + smx * w
        pts[:, 1] = pts[:, 1] * (1.0 - w) + smz * w

    # 6. Universal tunnel / underpass span detection:
    #    Triggered ONLY by explicit OSM tunnel=yes tag OR a genuine interior lateral track crossover
    #    (where signed lateral offset changes sign from one side of the track to the other!).
    m = len(pts)
    dt_final, it_final = ctree.query(pts)
    lat_final = (pts[:, 0] - cl[it_final, 0]) * P["nx"][it_final] + (pts[:, 1] - cl[it_final, 1]) * P["nz"][it_final]
    idx_frac = np.linspace(0.0, 1.0, m)
    tu_mask = (tu >= 0.45) & (idx_frac > 0.08) & (idx_frac < 0.92)
    # Also detect un-tagged crossovers: interior point crosses centerline (d < W * 0.4) with opposite signs ±15 pts away
    for k in range(int(m * 0.14), int(m * 0.86)):
        if dt_final[k] < W * 0.45:
            k0 = max(0, k - 15); k1 = min(m - 1, k + 15)
            if lat_final[k0] * lat_final[k1] < -25.0:
                tu_mask[max(0, k - 6):min(m, k + 7)] = True
    tu_ranges = []
    in_run = False
    a0 = 0
    for k, flag in enumerate(tu_mask):
        if flag and not in_run:
            a0 = k; in_run = True
        elif not flag and in_run:
            if k - a0 >= 3:
                tu_ranges.append([int(a0), int(k - 1)])
            in_run = False
    if in_run and m - a0 >= 3:
        tu_ranges.append([int(a0), int(m - 1)])

    # Check max turn angle along conditioned pit lane
    diffs = np.diff(pts, axis=0)
    segl = np.hypot(diffs[:, 0], diffs[:, 1]) + 1e-9
    u = diffs / segl[:, None]
    dots = np.clip((u[:-1] * u[1:]).sum(axis=1), -1.0, 1.0)
    max_turn = float(np.degrees(np.arccos(dots)).max()) if len(dots) else 0.0

    return pts, tu_ranges, max_turn


def extract_pit_lane_universal(P, W, osm_path, F1, is_street=False):
    """Universal pit lane extractor returning dict(pit, pitW, pitTu, pitSrc, stats)."""
    cl = np.c_[P["x"], P["z"]]
    ctree = spatial.cKDTree(cl)

    dedup_f1, pftree, s_center = _clean_openf1_pit(F1, P, W, cl, ctree)

    pts = tu = None
    widths = []
    src = None
    if osm_path and os.path.exists(osm_path):
        raw_osm = json.load(open(osm_path))
        pts, tu, widths, src = _extract_osm_pit_chain(raw_osm, P, W, cl, ctree, dedup_f1, pftree, s_center)

    if pts is None:
        pts, tu = _extract_f1_fallback_chain(dedup_f1, P, W, cl, ctree, s_center)
        src = "openf1" if pts is not None else None

    if pts is None or len(pts) < 6:
        return None

    pts, tu_ranges, max_turn = _condition_pit_geometry(pts, tu, P, W, cl, ctree)

    # If an OSM chain still ended up with a sharp kink (> 22 deg) and clean F1 fallback exists, prefer F1
    if max_turn > 22.0 and src != "openf1" and len(dedup_f1) >= 12:
        f_pts, f_tu = _extract_f1_fallback_chain(dedup_f1, P, W, cl, ctree, s_center)
        if f_pts is not None:
            f_pts, f_tu_r, f_max_t = _condition_pit_geometry(f_pts, f_tu, P, W, cl, ctree)
            if f_max_t < max_turn:
                pts, tu_ranges, max_turn, src = f_pts, f_tu_r, f_max_t, "openf1"

    # Realistic half-width from OSM width tag when available (bounded 4.5..6.0 m -> 9..12 m full width)
    valid_w = [max(4.5, min(6.0, w / 2.0)) for w in widths if 7.0 <= w <= 14.0]
    if valid_w:
        pit_w = round(float(np.median(valid_w)), 2)
    else:
        pit_w = 4.75 if is_street else 5.25

    d0 = float(ctree.query(pts[0])[0])
    d1 = float(ctree.query(pts[-1])[0])
    L_pit = _polyline_len(pts)

    return {
        "pit": np.round(pts, 2).ravel().tolist(),
        "pitW": pit_w,
        "pitTu": tu_ranges,
        "pitSrc": src,
        "stats": {
            "pts": len(pts),
            "len_m": round(L_pit, 1),
            "d0": round(d0, 2),
            "d1": round(d1, 2),
            "max_turn_deg": round(max_turn, 1),
            "tunnels": tu_ranges,
        },
    }
