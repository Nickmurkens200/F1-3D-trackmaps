"""Build accurate, bump-free OpenF1 heights, 3D pit lanes, data-driven kerbs,
and authentic circuit-specific run-off areas (zero brand names) for all 24 circuits
in web/index.html and web/lid/<id>.json.

Usage: python3 tools/build_circuit_data.py
"""
import json, math, os, re
import numpy as np
from scipy import ndimage, spatial

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CIRCUITS = [
    ("au-1953", "australia", "semi", 7.0, "01-australia-albert-park"),
    ("cn-2004", "china", "perm", 8.0, "02-china-shanghai"),
    ("jp-1962", "japan", "perm", 7.0, "03-japan-suzuka"),
    ("bh-2002", "bahrain", "perm", 8.0, "04-bahrain-sakhir"),
    ("sa-2021", "saudi-arabia", "street", 6.5, None),
    ("us-2022", "miami", "semi", 7.0, "05-usa-miami"),
    ("ca-1978", "canada", "semi", 6.5, "06-canada-montreal"),
    ("mc-1929", "monaco", "street", 4.6, "07-monaco"),
    ("es-1991", "barcelona", "perm", 7.5, "08-spain-barcelona-catalunya"),
    ("at-1969", "austria", "perm", 7.5, "09-austria-red-bull-ring"),
    ("gb-1948", "great-britain", "perm", 8.0, "10-britain-silverstone"),
    ("be-1925", "belgium", "perm", 7.5, "11-belgium-spa-francorchamps"),
    ("hu-1986", "hungary", "perm", 7.0, "12-hungary-hungaroring"),
    ("nl-1948", "netherlands", "perm", 6.5, "13-netherlands-zandvoort"),
    ("it-1922", "italy", "perm", 7.5, "14-italy-monza"),
    ("es-2026", "madrid", "semi", 7.0, "15-spain-madrid-madring"),
    ("az-2016", "azerbaijan", "street", 6.0, "16-azerbaijan-baku"),
    ("sg-2008", "singapore", "street", 6.0, "18-singapore-marina-bay"),
    ("us-2012", "united-states", "perm", 8.0, "19-usa-austin-cota"),
    ("mx-1962", "mexico", "perm", 7.5, "20-mexico-city"),
    ("br-1940", "brazil", "perm", 7.0, "21-brazil-interlagos"),
    ("us-2023", "las-vegas", "street", 7.0, "22-usa-las-vegas"),
    ("qa-2004", "qatar", "perm", 8.0, "23-qatar-lusail"),
    ("ae-2009", "abu-dhabi", "perm", 8.0, "24-abu-dhabi-yas-marina"),
]


def cr_point(p0, p1, p2, p3, t):
    def d(a, b):
        return (math.hypot(b[0] - a[0], b[1] - a[1]) or 1e-4) ** 0.5
    t0 = 0.0
    t1 = t0 + d(p0, p1)
    t2 = t1 + d(p1, p2)
    t3 = t2 + d(p2, p3)
    u = t1 + (t2 - t1) * t
    def L(a, b, ta, tb):
        return (((tb - u) * a[0] + (u - ta) * b[0]) / (tb - ta),
                ((tb - u) * a[1] + (u - ta) * b[1]) / (tb - ta))
    A1 = L(p0, p1, t0, t1); A2 = L(p1, p2, t1, t2); A3 = L(p2, p3, t2, t3)
    B1 = L(A1, A2, t0, t2); B2 = L(A2, A3, t1, t3)
    return L(B1, B2, t1, t2)


def build_path_py(flat, ds=2.0):
    """Exact Python mirror of buildPath() in web/index.html."""
    pts_in = np.array(flat, dtype=float).reshape(-1, 2)
    in_len = np.hypot(*np.diff(pts_in, axis=0).T).sum()
    dense_flag = (in_len / len(pts_in)) < 6.0
    n0 = len(pts_in)
    pts = []
    for i in range(n0):
        p0 = pts_in[(i - 1) % n0]; p1 = pts_in[i]; p2 = pts_in[(i + 1) % n0]; p3 = pts_in[(i + 2) % n0]
        seg = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        m = max(2, math.ceil(seg / 0.5))
        for j in range(m):
            pts.append(cr_point(p0, p1, p2, p3, j / m))
    pts = np.array(pts)
    diffs = np.diff(np.vstack([pts, pts[0]]), axis=0)
    acc = np.r_[0.0, np.cumsum(np.hypot(diffs[:, 0], diffs[:, 1]))]
    total = float(acc[-1])
    n = int(round(total / ds))
    step = total / n
    s_grid = np.arange(n) * step
    idx = np.searchsorted(acc, s_grid, side="right") - 1
    idx = np.clip(idx, 0, len(pts) - 1)
    nxt = (idx + 1) % len(pts)
    denom = np.where((acc[idx + 1] - acc[idx]) == 0, 1.0, acc[idx + 1] - acc[idx])
    f = (s_grid - acc[idx]) / denom
    x = pts[idx, 0] + (pts[nxt, 0] - pts[idx, 0]) * f
    z = pts[idx, 1] + (pts[nxt, 1] - pts[idx, 1]) * f

    def smooth(arr, w, passes):
        for _ in range(passes):
            arr = ndimage.uniform_filter1d(arr, 2 * w + 1, mode="wrap")
        return arr

    w = 2 if dense_flag else 3
    x = smooth(x, w, 2); z = smooth(z, w, 2)
    dx = np.roll(x, -1) - np.roll(x, 1)
    dz = np.roll(z, -1) - np.roll(z, 1)
    ll = np.hypot(dx, dz)
    ll = np.where(ll == 0, 1.0, ll)
    tx = dx / ll; tz = dz / ll
    head = np.arctan2(dz, dx)
    h = 4
    dh = np.roll(head, -h) - np.roll(head, h)
    dh = (dh + np.pi) % (2 * np.pi) - np.pi
    k = smooth(dh / (2 * h * step), 3, 2)
    nx = tz; nz = -tx
    return dict(n=n, ds=step, L=total, x=x, z=z, tx=tx, tz=tz, nx=nx, nz=nz, k=k)


def loop_median(v, w):
    n = len(v)
    idx = (np.arange(n)[:, None] + np.arange(-w, w + 1)[None, :]) % n
    return np.nanmedian(v[idx], axis=1)


def ranges_from_mask(mask):
    n = len(mask)
    if mask.all():
        return [(0, n - 1)]
    if not mask.any():
        return []
    st0 = int(np.argmin(mask))
    out = []
    cur = None
    for c in range(n + 1):
        j = (st0 + c) % n
        if mask[j] and cur is None:
            cur = st0 + c
        if (not mask[j] or c == n) and cur is not None:
            out.append((cur % n, (st0 + c - 1)))
            cur = None
    return out


def extract_openf1_heights(P, F1, slug):
    """Two-stage crossover-safe, dropout-safe, bump-free height profile from OpenF1 car Z."""
    n, ds = P["n"], P["ds"]
    cl = np.c_[P["x"], P["z"]]
    ctree = spatial.cKDTree(cl)

    # Gather time-ordered qualifying laps (immune to grid/pit/red-flag stationary cars!)
    qlaps = []
    if F1.get("quali_laps"):
        for ql in F1["quali_laps"]:
            qa = np.array(ql, dtype=float)
            if len(qa) > 30:
                qlaps.append(qa)
    else:
        # Existing f1.json appends qualifying laps at the very end of `track`
        tk = np.array(F1["track"], dtype=float)
        n_rl = len(F1.get("racing_line", []))
        if n_rl > 30 and len(tk) >= n_rl:
            qraw = tk[-n_rl:, :3]
            # Split whenever consecutive points jump > 120 m (between drivers)
            step_d = np.hypot(np.diff(qraw[:, 0]), np.diff(qraw[:, 1]))
            splits = np.where(step_d > 120.0)[0] + 1
            for chunk in np.split(qraw, splits):
                if len(chunk) > 30:
                    qlaps.append(chunk)

    # Determine valid Z range (reject Z==0 dropouts when real circuit altitude != 0)
    all_qz = np.concatenate([q[:, 2] for q in qlaps]) if qlaps else np.array(F1["track"])[:, 2]
    z_nz = all_qz[np.abs(all_qz) > 0.05]
    zmed = float(np.median(z_nz)) if len(z_nz) else 0.0
    reject_zero = abs(zmed) > 2.5

    def is_valid_z(z):
        ok = np.abs(z - zmed) < 150.0
        if reject_zero:
            ok &= np.abs(z) > 0.05
        return ok

    # Stage 1: Sequential lap-tracked qualifying guide (100% crossover-safe for Suzuka!)
    q_bins = [[] for _ in range(n)]
    for lap in qlaps:
        valid = is_valid_z(lap[:, 2])
        # Track index sequentially along the lap
        d0, i0 = ctree.query(lap[0, :2])
        prev_i = int(i0)
        # Check travel direction of lap against P (forward +1 or reverse -1)
        for p_idx in range(len(lap)):
            pt = lap[p_idx, :2]; zval = lap[p_idx, 2]
            # Search local window [prev_i - 10, prev_i + 80] mod n
            win = (np.arange(prev_i - 10, prev_i + 80) % n)
            dists = np.hypot(cl[win, 0] - pt[0], cl[win, 1] - pt[1])
            k_best = int(np.argmin(dists))
            if dists[k_best] < 35.0:
                cur_i = int(win[k_best])
            else:
                dd, cur_i = ctree.query(pt)
                cur_i = int(cur_i)
                if dd > 35.0:
                    continue
            prev_i = cur_i
            if valid[p_idx]:
                q_bins[cur_i].append(float(zval))

    q_med = np.array([np.median(b) if b else np.nan for b in q_bins], dtype=float)
    q_good = ~np.isnan(q_med)
    if q_good.sum() < n * 0.15:
        # Fallback to all track samples if qualifying was too sparse
        tk = np.array(F1["track"], dtype=float)
        tk = tk[is_valid_z(tk[:, 2])]
        _, ii = ctree.query(tk[:, :2])
        order = np.argsort(ii); bs = ii[order]; hs = tk[order, 2]
        st = np.searchsorted(bs, np.arange(n)); en = np.searchsorted(bs, np.arange(n), side="right")
        q_med = np.array([np.median(hs[a:e]) if e - a >= 3 else np.nan for a, e in zip(st, en)])
        q_good = ~np.isnan(q_med)

    # Interpolate gaps in qualifying guide (e.g. sparse bins or tunnel GPS dropout)
    q_interp = np.interp(np.arange(n), np.where(q_good)[0], q_med[q_good], period=n)
    # Remove any isolated 1-2 bin glitches in guide before using as filter
    h_guide = ndimage.gaussian_filter1d(loop_median(q_interp, 8), sigma=6, mode="wrap")

    # Stage 2: Combine with all clean race samples matching h_guide within ±2.0 m
    tk = np.array(F1["track"], dtype=float)
    tk = tk[is_valid_z(tk[:, 2])]
    _, ii_near = ctree.query(tk[:, :2])
    # Universal geometric self-crossing detector (handles figure-8 bridges like Suzuka without hardcoding!)
    has_crossover = False
    d_self, i_self = ctree.query(cl[::4], k=16)
    for row_idx, (ds_row, is_row) in enumerate(zip(d_self, i_self)):
        base_i = row_idx * 4
        sep = np.minimum(np.abs(is_row - base_i), n - np.abs(is_row - base_i)) * ds
        if np.any((ds_row < 18.0) & (sep > 80.0)):
            has_crossover = True
            break
    if has_crossover:
        dists, iis = ctree.query(tk[:, :2], k=12)
        best_i = ii_near.copy()
        for idx_pt in range(len(tk)):
            zpt = tk[idx_pt, 2]
            cands = iis[idx_pt][dists[idx_pt] < 16.0]
            if len(cands) > 1:
                err = np.abs(h_guide[cands] - zpt)
                best_i[idx_pt] = cands[int(np.argmin(err))]
        ii_near = best_i

    dh = np.abs(tk[:, 2] - h_guide[ii_near])
    # Also check xy distance to centreline < 14 m so off-track cars don't contaminate
    dxy = np.hypot(tk[:, 0] - cl[ii_near, 0], tk[:, 1] - cl[ii_near, 1])
    keep = (dh < 2.0) & (dxy < 14.0)
    tk_clean = tk[keep]
    ii_clean = ii_near[keep]

    order = np.argsort(ii_clean)
    b_s = ii_clean[order]; h_s = tk_clean[order, 2]
    st = np.searchsorted(b_s, np.arange(n)); en = np.searchsorted(b_s, np.arange(n), side="right")
    med = np.array([np.median(h_s[a:e]) if e - a >= 5 else np.nan for a, e in zip(st, en)])
    good = ~np.isnan(med)
    # Fill any bin with fewer than 5 race samples from the qualifying guide
    med = np.where(good, med, h_guide)

    # Zero-phase periodic smoothing: preserve steep real hills (Spa, Austria, COTA, Interlagos, Monaco, Suzuka)
    # while making flat circuits (Australia, Miami, Montreal, Singapore, Vegas, Qatar, Mexico, Jeddah) silky smooth
    raw_rng = float(np.percentile(med, 99) - np.percentile(med, 1))
    if raw_rng < 8.0:
        w_med, sig = 8, 9.0
    elif raw_rng < 20.0:
        w_med, sig = 6, 7.0
    else:
        w_med, sig = 5, 5.5

    sm = ndimage.gaussian_filter1d(loop_median(med, w_med), sigma=sig, mode="wrap")
    sm -= sm.min()
    return sm, float(good.mean() * 100.0)


def extract_pit_lane(P, W, tid, F1):
    """Extract clean 3D pit lane polyline [x0, z0, ...] using OSM raceway + OpenF1 pit samples."""
    osm_path = os.path.join(ROOT, "web", "osm", tid + ".json")
    pit_f1 = np.array(F1.get("pit", []), dtype=float)
    cl = np.c_[P["x"], P["z"]]
    ctree = spatial.cKDTree(cl)
    n, ds = P["n"], P["ds"]

    pit_valid = np.zeros((0, 3))
    s_rel = np.zeros(0)
    if len(pit_f1) >= 20:
        dp, ip = ctree.query(pit_f1[:, :2])
        m_ok = (dp > W - 1.5) & (dp < 75.0)
        if m_ok.sum() >= 20:
            pit_valid = pit_f1[m_ok]
            s_pit = ip[m_ok] * ds
            s_rel = ((s_pit + P["L"] / 2) % P["L"]) - P["L"] / 2
            near_sf = np.abs(s_rel) < 900.0
            if near_sf.sum() > len(pit_valid) * 0.4:
                pit_valid = pit_valid[near_sf]
                s_rel = s_rel[near_sf]

    # Try OSM hw:raceway pit lane first (exact mapped road geometry!)
    if os.path.exists(osm_path):
        raw_osm = json.load(open(osm_path))
        # Apply same prepOSM alignment as web/index.html
        race_pts = []
        for e in raw_osm:
            if e.get("c") == "hw:raceway":
                for role, f in e.get("r", []):
                    arr = np.array(f, dtype=float).reshape(-1, 2) / 2.0
                    race_pts.append(arr)
        dx, dz = 0.0, 0.0
        if race_pts:
            all_rp = np.vstack(race_pts)
            rtree = spatial.cKDTree(all_rp)
            dd, ii = rtree.query(cl[::10])
            ok = dd < 40.0
            if ok.sum() > n / 30:
                dx = float(np.median(all_rp[ii[ok], 0] - cl[::10][ok, 0]))
                dz = float(np.median(all_rp[ii[ok], 1] - cl[::10][ok, 1]))
                if math.hypot(dx, dz) > 25.0:
                    dx = dz = 0.0

        pftree = spatial.cKDTree(pit_valid[:, :2]) if len(pit_valid) >= 20 else None
        cand_segs = []
        for e in raw_osm:
            if e.get("c") != "hw:raceway":
                continue
            for role, f in e.get("r", []):
                if role != "l" or len(f) < 4:
                    continue
                arr = np.array(f, dtype=float).reshape(-1, 2) / 2.0 - [dx, dz]
                d_trk, i_trk = ctree.query(arr)
                s_trk = ((i_trk * ds + P["L"] / 2) % P["L"]) - P["L"] / 2
                near_f1 = (pftree.query(arr)[0] < 10.0).mean() > 0.45 and (pftree.query(arr)[0] < 10.0).sum() >= 3 if pftree is not None else False
                near_sf_pit = ((np.abs(s_trk) < 650.0).mean() > 0.55 and (d_trk > W + 0.5).mean() > 0.5
                               and np.median(d_trk) < 35.0 and (d_trk < 80.0).all())
                if (near_f1 and (d_trk > W - 0.5).mean() > 0.35) or near_sf_pit:
                    cand_segs.append(arr)

        if cand_segs:
            chains = [s.tolist() for s in cand_segs]
            merged = True
            while merged:
                merged = False
                for i in range(len(chains)):
                    for j in range(len(chains)):
                        if i == j:
                            continue
                        a, b = chains[i], chains[j]
                        if math.hypot(a[-1][0] - b[0][0], a[-1][1] - b[0][1]) < 6.0:
                            chains[i] = a + b[1:]; chains.pop(j); merged = True; break
                        if math.hypot(a[-1][0] - b[-1][0], a[-1][1] - b[-1][1]) < 6.0:
                            chains[i] = a + b[-2::-1]; chains.pop(j); merged = True; break
                        if math.hypot(a[0][0] - b[-1][0], a[0][1] - b[-1][1]) < 6.0:
                            chains[i] = b + a[1:]; chains.pop(j); merged = True; break
                        if math.hypot(a[0][0] - b[0][0], a[0][1] - b[0][1]) < 6.0:
                            chains[i] = b[::-1] + a[1:]; chains.pop(j); merged = True; break
                    if merged:
                        break
            def chain_len(ch):
                arr = np.array(ch)
                return float(np.hypot(*np.diff(arr, axis=0).T).sum()) if len(arr) > 1 else 0.0
            # Prefer a chain near F1 pit points if available, else longest chain near s=0
            def chain_score(ch):
                arr = np.array(ch)
                L_ch = chain_len(ch)
                if L_ch < 220.0 or L_ch > 1200.0: return -1.0
                if pftree is not None:
                    d_ch = np.median(pftree.query(arr)[0])
                    if d_ch < 15.0: return L_ch + 2000.0 - d_ch * 20.0
                return L_ch
            best_ch = max(chains, key=chain_score)
            best = np.array(best_ch)
            if chain_score(best_ch) > 0:
                mid = len(best) // 2
                _, i1 = ctree.query(best[max(0, mid - 2)])
                _, i2 = ctree.query(best[min(len(best) - 1, mid + 2)])
                di = (i2 - i1) % n
                if di > n / 2:
                    best = best[::-1]
                diffs = np.diff(best, axis=0)
                seg_l = np.hypot(diffs[:, 0], diffs[:, 1])
                keep_v = np.r_[True, seg_l > 0.2]
                best = best[keep_v]
                diffs = np.diff(best, axis=0)
                acc = np.r_[0.0, np.cumsum(np.hypot(diffs[:, 0], diffs[:, 1]))]
                m = max(10, int(round(acc[-1] / 4.0)))
                u = np.linspace(0, acc[-1], m + 1)
                px = np.interp(u, acc, best[:, 0])
                pz = np.interp(u, acc, best[:, 1])
                return np.round(np.c_[px, pz], 1).ravel().tolist()

    # Fallback: trace smoothed pit lane directly from OpenF1 pit samples ordered by lap arc length!
    # Use s_rel to bin pit points every 8 m along the main straight
    if len(s_rel) < 20:
        return None
    s_min, s_max = float(np.percentile(s_rel, 2)), float(np.percentile(s_rel, 98))
    if s_max - s_min < 180.0 or s_max - s_min > 1200.0:
        return None
    bins = np.arange(s_min, s_max, 8.0)
    pts_out = []
    for b0 in bins:
        m = (s_rel >= b0) & (s_rel < b0 + 12.0)
        if m.sum() >= 3:
            pts_out.append([float(np.median(pit_valid[m, 0])), float(np.median(pit_valid[m, 1]))])
    if len(pts_out) < 12:
        return None
    arr = np.array(pts_out)
    # Smooth pit polyline
    if len(arr) >= 5:
        arr[:, 0] = ndimage.uniform_filter1d(arr[:, 0], 3, mode="nearest")
        arr[:, 1] = ndimage.uniform_filter1d(arr[:, 1], 3, mode="nearest")
    # Extend smoothly to join track at entry & exit if ends are slightly off track
    for end_idx, step_sign in [(0, -1), (-1, 1)]:
        d_end, i_end = ctree.query(arr[end_idx])
        if d_end > W + 1.0:
            j_join = (i_end + step_sign * int(round(min(45.0, d_end * 2.2) / ds))) % n
            join_pt = cl[j_join]
            if end_idx == 0:
                arr = np.vstack([join_pt, arr])
            else:
                arr = np.vstack([arr, join_pt])
    return np.round(arr, 1).ravel().tolist()


def build_kerbs(P, W, F1, tid):
    """Data-driven kerbs [from_m, to_m, side, alt] from curvature + F1 racing line proximity."""
    n, ds = P["n"], P["ds"]
    k = P["k"]
    cl = np.c_[P["x"], P["z"]]
    nx, nz = P["nx"], P["nz"]

    # Track curvature smoothed
    ks = ndimage.uniform_filter1d(k, 9, mode="wrap")
    # Inside of real corners: k > 0 = RIGHT turn -> inside is RIGHT (-1); k < 0 = LEFT turn -> inside is LEFT (+1)
    k_thresh = 1.0 / 175.0
    inL = ndimage.maximum_filter1d((ks < -k_thresh).astype(int), 13, mode="wrap").astype(bool)
    inR = ndimage.maximum_filter1d((ks > k_thresh).astype(int), 13, mode="wrap").astype(bool)

    # Outside kerbs where F1 racing line comes within 2.6 m of outside edge near corners
    outL = np.zeros(n, dtype=bool)
    outR = np.zeros(n, dtype=bool)
    corner_zone = ndimage.maximum_filter1d((np.abs(ks) > 1.0 / 240.0).astype(int), 35, mode="wrap").astype(bool)
    if F1 and F1.get("racing_line"):
        RL = np.array(F1["racing_line"], dtype=float)
        ctree = spatial.cKDTree(cl)
        d, ii = ctree.query(RL)
        ok = d < W + 4.0
        lat = (RL[ok, 0] - cl[ii[ok], 0]) * nx[ii[ok]] + (RL[ok, 1] - cl[ii[ok], 1]) * nz[ii[ok]]
        maxL = np.full(n, -99.0); maxR = np.full(n, -99.0)
        for idx_i, lv in zip(ii[ok], lat):
            if lv > maxL[idx_i]: maxL[idx_i] = lv
            if -lv > maxR[idx_i]: maxR[idx_i] = -lv
        # Outside of RIGHT turn (ks > 0) is LEFT (+1); outside of LEFT turn (ks < 0) is RIGHT (-1)
        hitL = (maxL > W - 2.6) & corner_zone
        hitR = (maxR > W - 2.6) & corner_zone
        outL = ndimage.maximum_filter1d(hitL.astype(int), 9, mode="wrap").astype(bool)
        outR = ndimage.maximum_filter1d(hitR.astype(int), 9, mode="wrap").astype(bool)

    maskL = inL | outL
    maskR = inR | outR
    # Bridge small gaps < 12 m (6 samples)
    for mask in (maskL, maskR):
        inv = ~mask
        for a, b in ranges_from_mask(inv):
            if b - a < 6:
                for q in range(a, b + 1):
                    mask[q % n] = True

    kerbs = []
    for sd, mask in [(1, maskL), (-1, maskR)]:
        for a, b in ranges_from_mask(mask):
            if b - a < 4:
                continue
            aM = round(a * ds, 1)
            bM = round(b * ds, 1)
            alt = 0
            # Special iconic alternate-color kerb corners!
            if tid == "ca-1978" and aM < 520:
                alt = 1  # Montreal T1-T2 Senna yellow/green tribute kerbs!
            elif tid == "gb-1948" and (aM < 700 or (2400 < aM < 3400) or aM > 5100):
                alt = 1  # Silverstone red/white accents alongside classic black/white
            elif tid == "us-2012" and (1100 < aM < 2200 or 3800 < aM < 4700):
                alt = 1  # COTA blue/white kerb sections alongside red/white
            elif tid == "at-1969" and (bM > 3200):
                alt = 1  # Red Bull Ring final corners red/yellow kerbs
            elif tid == "it-1922" and (3400 < aM < 4400):
                alt = 1  # Monza Ascari Italian tricolour kerbs
            elif tid == "es-2026" and (2100 < aM < 2900):
                alt = 1  # Madring banked corner Spanish red/yellow kerbs
            kerbs.append([aM, bM, sd, alt] if alt else [aM, bM, sd])
    return kerbs


def build_runoffs(P, W, tid, kind):
    """Build authentic circuit-specific run-off zones [from_m, to_m, side, inner_off, outer_off, type].
    Types: 'p' = circuit painted run-off (no brand names), 'g' = gravel trap, 'a' = tarmac apron, 'm' = painted kerbside margin.
    Note: k > 0 is RIGHT turn -> outside is LEFT (+1); k < 0 is LEFT turn -> outside is RIGHT (-1).
    """
    n, ds, L = P["n"], P["ds"], P["L"]
    k = P["k"]
    ks = ndimage.uniform_filter1d(k, 11, mode="wrap")

    # ---- Exact hand-researched corner-by-corner run-off map for Spa-Francorchamps (be-1925) ----
    if tid == "be-1925":
        return [
            # La Source (T1, RIGHT hairpin s=200..310m): tarmac apron + 2022 gravel trap outside LEFT (+1)
            [150, 340, 1, W + 0.1, W + 11.0, "a"],
            [180, 320, 1, W + 10.5, W + 24.0, "g"],
            # Eau Rouge / Raidillon (T2-T4, s=860..1280m): iconic Belgian black/yellow/red banded run-off!
            [890, 1270, 1, W + 0.2, W + 24.0, "p"],   # Raidillon outside LEFT (huge Belgian flag ribbon)
            [850, 1045, -1, W + 0.2, W + 13.5, "p"],  # Eau Rouge right entry Belgian run-off
            [1045, 1230, -1, W + 3.5, W + 20.0, "g"], # 2022 Raidillon top-right gravel trap
            # Les Combes & Malmedy (T5-T7, s=2180..2660m): painted apron + gravel traps
            [2170, 2410, 1, W + 0.2, W + 7.5, "a"],
            [2200, 2410, 1, W + 7.0, W + 22.0, "g"],
            [2460, 2650, 1, W + 4.0, W + 19.0, "g"],
            # Bruxelles / Rivage (T8, RIGHT hairpin s=2780..3080m): gravel trap outside LEFT (+1)
            [2760, 3070, 1, W + 0.2, W + 6.0, "a"],
            [2790, 3060, 1, W + 5.5, W + 22.0, "g"],
            # T9 Speaker's Corner (LEFT s=3080..3260m): tarmac apron outside RIGHT (-1)
            [3080, 3260, -1, W + 0.2, W + 14.0, "a"],
            # Pouhon (T10-T11, Double Gauche LEFT s=3560..4000m): wide tarmac + outer gravel outside RIGHT (-1)
            [3560, 3980, -1, W + 0.2, W + 11.0, "a"],
            [3600, 3960, -1, W + 10.5, W + 26.0, "g"],
            # Fagnes / Campus (T12 RIGHT -> T13 LEFT s=4280..4660m)
            [4280, 4490, 1, W + 0.2, W + 6.0, "a"],
            [4300, 4490, 1, W + 5.5, W + 20.0, "g"],
            [4470, 4660, -1, W + 0.2, W + 15.0, "a"],
            # Stavelot / Courbe Paul Frere (T14-T15 RIGHT s=4700..5150m): tarmac + gravel trap outside LEFT (+1)
            [4700, 5140, 1, W + 0.2, W + 6.5, "a"],
            [4720, 5120, 1, W + 6.0, W + 22.0, "g"],
            # Blanchimont (T16-T17 fast LEFT s=5940..6280m): tarmac + enlarged 2022 gravel trap outside RIGHT (-1)
            [5940, 6270, -1, W + 0.2, W + 8.0, "a"],
            [5970, 6260, -1, W + 7.5, W + 25.0, "g"],
            # Bus Stop Chicane (T18 RIGHT -> T19 LEFT s=6460..6800m): Belgian black/yellow/red striped run-off!
            [6450, 6660, 1, W + 0.2, W + 19.0, "p"],  # T18 entry/outside Belgian stripes
            [6600, 6810, -1, W + 0.2, W + 16.0, "p"], # T19 exit outside Belgian stripes
        ]

    # ---- Albert Park already has measured T.bar gravel traps; add clean green kerbside margins ----
    if tid == "au-1953":
        zones = []
        for sgn, mask in [(1, ks > 1 / 210), (-1, ks < -1 / 210)]:
            dil = ndimage.maximum_filter1d(mask.astype(int), 16, mode="wrap").astype(bool)
            for a, b in ranges_from_mask(dil):
                if b - a < 6: continue
                zones.append([round(a * ds, 1), round(b * ds, 1), sgn, W + 1.5, W + 4.0, "m"])
        return zones

    # ---- Per-circuit archetype rules for all remaining 22 circuits ----
    # Classify each circuit's real-life run-off composition (zero brand names!)
    ARCH = {
        # Painted-asphalt heavy circuits
        "ae-2009": ("paint_all", 22.0, False, True),     # Abu Dhabi: wide Yas Blue everywhere!
        "us-2012": ("paint_heavy", 22.0, True, True),    # COTA: bold red/white/blue stripes + gravel
        "at-1969": ("paint_gravel", 22.0, True, True),   # Red Bull Ring: red/navy stripes + gravel traps
        "us-2022": ("paint_semi", 15.0, False, True),    # Miami: aqua/coral painted aprons
        "qa-2004": ("paint_gravel", 20.0, True, True),   # Qatar: maroon/white/green + desert gravel strips
        "es-1991": ("paint_gravel", 21.0, True, True),   # Barcelona: green strip + blue apron + ochre gravel
        "br-1940": ("paint_gravel", 20.0, True, True),   # Interlagos: green/blue painted + brown gravel
        "mx-1962": ("paint_heavy", 19.0, False, True),   # Mexico: green/blue painted run-offs
        "gb-1948": ("paint_gravel", 22.0, True, True),   # Silverstone: green/blue aprons + gravel traps
        "hu-1986": ("margin_gravel", 19.0, True, True),  # Hungaroring: green verges + tarmac + gravel
        "it-1922": ("margin_gravel", 22.0, True, True),  # Monza: green kerbside strips + classic gravel traps
        "jp-1962": ("gravel_heavy", 22.0, True, True),   # Suzuka: green astroturf + deep gravel traps!
        "nl-1948": ("gravel_direct", 20.0, True, False), # Zandvoort: dune-sand gravel right behind kerbs!
        "bh-2002": ("margin_tarmac", 22.0, True, True),  # Bahrain: green strip + wide tarmac + desert sand gravel
        "cn-2004": ("margin_gravel", 21.0, True, True),  # Shanghai: green strip + tarmac + gravel traps
        "ca-1978": ("semi_gravel", 14.0, True, True),    # Montreal: tarmac + gravel at heavy braking hairpins
        "es-2026": ("paint_gravel", 16.0, True, True),   # Madring: Spanish red/yellow accents + gravel
        # Street circuits
        "mc-1929": ("monaco_blue", 11.0, False, False),  # Monaco: blue painted Sainte Devote & Nouvelle Chicane
        "sa-2021": ("street_margin", 6.0, False, True),  # Jeddah: teal-green painted trackside margin
        "az-2016": ("street_tarmac", 8.0, False, False),
        "sg-2008": ("street_tarmac", 8.0, False, False),
        "us-2023": ("street_tarmac", 8.0, False, False),
    }
    mode, max_w, has_gravel, has_margin = ARCH.get(tid, ("margin_tarmac", 16.0, False, False))

    zones = []
    # Find outside-of-corner runs: k > 0 -> outside LEFT (+1); k < 0 -> outside RIGHT (-1)
    k_corner = 1.0 / 240.0 if kind == "perm" else 1.0 / 160.0
    for sgn, raw_mask in [(1, ks > k_corner), (-1, ks < -k_corner)]:
        dil = ndimage.maximum_filter1d(raw_mask.astype(int), 20 if kind == "perm" else 12, mode="wrap").astype(bool)
        for a, b in ranges_from_mask(dil):
            if b - a < 6:
                continue
            idx = np.arange(a, b + 1) % n
            k_peak = float(np.abs(ks[idx]).max())
            aM, bM = round(a * ds, 1), round(b * ds, 1)
            # Width scales with sharpness of corner
            w_out = min(max_w, max(9.0, 9.0 + k_peak * 420.0))

            if mode == "paint_all":
                # Abu Dhabi: Yas Blue painted run-off directly from kerb to barrier!
                zones.append([aM, bM, sgn, W + 0.1, W + w_out, "p"])
            elif mode == "paint_heavy":
                # COTA / Mexico: bold painted run-off apron across the whole run-off!
                zones.append([aM, bM, sgn, W + 0.1, W + w_out, "p"])
                if has_gravel and k_peak > 0.018:
                    zones.append([round((a + 3) * ds, 1), round((b - 3) * ds, 1), sgn, W + w_out * 0.62, W + w_out, "g"])
            elif mode == "paint_gravel":
                # Austria, Qatar, Barcelona, Interlagos, Silverstone, Madring: painted apron + outer gravel on sharp corners!
                if has_margin and tid in ("es-1991", "gb-1948", "br-1940"):
                    zones.append([aM, bM, sgn, W + 1.4, W + 4.0, "m"])
                if k_peak > 0.013 and has_gravel:
                    split = W + (4.2 if tid == "qa-2004" else max(5.5, w_out * 0.48))
                    zones.append([aM, bM, sgn, W + 0.1, split, "p"])
                    zones.append([aM, bM, sgn, split - 0.3, W + w_out, "g"])
                else:
                    zones.append([aM, bM, sgn, W + 0.1, W + w_out * 0.85, "p"])
            elif mode == "paint_semi":
                # Miami: iconic aqua/coral painted run-offs at corners!
                zones.append([aM, bM, sgn, W + 0.1, W + min(max_w, max(6.5, w_out * 0.72)), "p"])
            elif mode == "gravel_direct":
                # Zandvoort: dune-sand gravel traps right behind the kerbs!
                zones.append([aM, bM, sgn, W + 1.5, W + w_out, "g"])
            elif mode == "gravel_heavy":
                # Suzuka: green astroturf margin + deep gravel traps!
                zones.append([aM, bM, sgn, W + 1.4, W + 3.8, "m"])
                zones.append([aM, bM, sgn, W + 3.5, W + w_out, "g"])
            elif mode == "margin_gravel":
                # Monza, Hungaroring, Shanghai: green kerbside strip + tarmac apron + gravel on heavy corners
                zones.append([aM, bM, sgn, W + 1.4, W + 4.2, "m"])
                if k_peak > 0.011:
                    zones.append([aM, bM, sgn, W + 4.0, W + 9.0, "a"])
                    zones.append([aM, bM, sgn, W + 8.5, W + w_out, "g"])
                else:
                    zones.append([aM, bM, sgn, W + 4.0, W + w_out * 0.75, "a"])
            elif mode == "margin_tarmac":
                # Bahrain: green painted strip + wide tarmac run-off + desert sand gravel on heavy corners
                zones.append([aM, bM, sgn, W + 1.4, W + 4.5, "m"])
                zones.append([aM, bM, sgn, W + 4.2, W + w_out, "a"])
                if has_gravel and k_peak > 0.017:
                    zones.append([aM, bM, sgn, W + w_out * 0.65, W + w_out, "g"])
            elif mode == "semi_gravel":
                # Montreal: green kerbside verge + gravel at tight hairpins/chicanes
                zones.append([aM, bM, sgn, W + 1.4, W + 3.6, "m"])
                if k_peak > 0.022:
                    zones.append([aM, bM, sgn, W + 3.4, W + min(max_w, 13.0), "g"])
                else:
                    zones.append([aM, bM, sgn, W + 3.4, W + 8.5, "a"])
            elif mode == "monaco_blue":
                # Monaco: blue painted run-offs at Sainte Devote (T1, s<400m) & Nouvelle Chicane (1500<s<2000m)
                if aM < 450 or (1450 < aM < 2050):
                    zones.append([aM, bM, sgn, W + 0.1, W + 9.5, "p"])
                else:
                    zones.append([aM, bM, sgn, W + 0.1, W + 3.5, "a"])
            elif mode == "street_margin":
                # Jeddah: teal-green painted margins behind kerbs
                zones.append([aM, bM, sgn, W + 1.2, W + 4.2, "p"])
            elif mode == "street_tarmac":
                # Baku, Singapore, Las Vegas: clean tarmac escape zones on sharpest corners
                if k_peak > 0.024:
                    zones.append([aM, bM, sgn, W + 0.1, W + 6.5, "a"])

    # Also add continuous painted kerbside accents on straights/exits for Jeddah & Abu Dhabi
    if tid == "sa-2021":
        for sd in (1, -1):
            zones.append([0.0, round(L - 4, 1), sd, W + 0.1, W + 1.8, "m"])
    elif tid == "ae-2009":
        # Yas Blue strips even on sweeping corners/straights
        for sgn, raw_mask in [(1, ks < -1 / 240), (-1, ks > 1 / 240)]:
            dil = ndimage.maximum_filter1d(raw_mask.astype(int), 12, mode="wrap").astype(bool)
            for a, b in ranges_from_mask(dil):
                if b - a < 6: continue
                zones.append([round(a * ds, 1), round(b * ds, 1), sgn, W + 1.4, W + 5.5, "p"])
    return zones


def update_singapore_centerline(TRACKS):
    """Replace coarse 115-pt sg-2008 layout with crisp 2026 OSM GP layout from tracks/18-singapore-marina-bay/centerline.json."""
    cl_path = os.path.join(ROOT, "tracks", "18-singapore-marina-bay", "centerline.json")
    osm_path = os.path.join(ROOT, "web", "osm", "sg-2008.json")
    if not (os.path.exists(cl_path) and os.path.exists(osm_path)):
        return False
    cl = np.array(json.load(open(cl_path)), dtype=float)
    q = np.c_[cl[:, 0], -cl[:, 1]]  # x east, z south
    app = np.array(TRACKS["sg-2008"]["p"], dtype=float).reshape(-1, 2)
    # Align to OSM hw:raceway (using current Marina Bay track in web/osm/sg-2008.json)
    raw_osm = json.load(open(osm_path))
    race = [np.array(f, dtype=float).reshape(-1, 2) / 2.0 for e in raw_osm if e.get("c") == "hw:raceway" for r, f in e.get("r", []) if r == "l"]
    ref = np.vstack(race) if race else app
    tree = spatial.cKDTree(ref)
    off = app.mean(0) - q.mean(0)
    for _ in range(40):
        dd, ii = tree.query(q + off)
        keep = dd < np.percentile(dd, 75)
        off += np.median(ref[ii[keep]] - (q + off)[keep], axis=0)
    q = q + off
    # Match direction & start/finish line to existing sg-2008 p[0]
    p0 = app[0]
    i0 = int(np.argmin(np.hypot(q[:, 0] - p0[0], q[:, 1] - p0[1])))
    q = np.roll(q, -i0, axis=0)
    # Check travel direction vs existing sg-2008
    v_old = app[1] - app[0]
    v_new = q[min(5, len(q) - 1)] - q[0]
    if np.dot(v_old, v_new) < 0:
        q = np.vstack([q[0:1], q[1:][::-1]])
    # Downsample slightly to ~4m spacing (~1230 pts)
    diffs = np.diff(np.vstack([q, q[0]]), axis=0)
    acc = np.r_[0.0, np.cumsum(np.hypot(diffs[:, 0], diffs[:, 1]))]
    m = int(round(acc[-1] / 4.0))
    u = np.linspace(0, acc[-1], m, endpoint=False)
    px = np.interp(u, acc, np.r_[q[:, 0], q[0, 0]])
    pz = np.interp(u, acc, np.r_[q[:, 1], q[0, 1]])
    TRACKS["sg-2008"]["p"] = np.round(np.c_[px, pz], 1).ravel().tolist()
    print(f"Updated sg-2008 layout: {len(px)} pts, L={acc[-1]:.1f}m")
    return True


def main():
    html_path = os.path.join(ROOT, "web", "index.html")
    html = open(html_path, encoding="utf-8").read()
    m = re.search(r"window\.TRACKS=(\{.*?\});?\s*</script>", html, re.S)
    assert m, "Could not locate window.TRACKS in web/index.html"
    TRACKS = json.loads(m.group(1))

    # 1. Update Singapore layout if still coarse (< 300 pts)
    if len(TRACKS["sg-2008"]["p"]) < 600:
        update_singapore_centerline(TRACKS)

    os.makedirs(os.path.join(ROOT, "web", "lid"), exist_ok=True)
    summary = []

    for tid, slug, kind, W, folder in CIRCUITS:
        T = TRACKS[tid]
        P = build_path_py(T["p"], 2.0)
        f1_path = os.path.join(ROOT, "review", slug, "f1.json")
        F1 = json.load(open(f1_path)) if os.path.exists(f1_path) else None

        # If sg-2008 layout was just updated, re-fit F1 to the new layout P right here!
        if tid == "sg-2008" and F1 is not None:
            import sys
            sys.path.insert(0, os.path.join(ROOT, "tools", "review"))
            import f1data
            cl = np.c_[P["x"], P["z"]]
            rl_raw = f1data.invert(F1["fit"], np.array(F1["racing_line"]))
            Tfit = f1data.fit(rl_raw, cl)
            print(f"  Re-fitted sg-2008 F1 onto updated 2026 layout: med={Tfit['median']:.2f}m p95={Tfit['p95']:.2f}m")
            rxy = f1data.apply(Tfit, rl_raw)
            tk_old = np.array(F1["track"])
            tk_xy = f1data.apply(Tfit, f1data.invert(F1["fit"], tk_old[:, :2]))
            _, ii = spatial.cKDTree(cl).query(tk_xy)
            F1["fit"] = Tfit
            F1["racing_line"] = np.round(rxy, 2).tolist()
            F1["track"] = np.round(np.c_[tk_xy, tk_old[:, 2], ii * P["ds"]], 2).tolist()
            if F1.get("pit"):
                po = np.array(F1["pit"])
                pxy = f1data.apply(Tfit, f1data.invert(F1["fit"], po[:, :2]))
                F1["pit"] = np.c_[pxy, po[:, 2]].round(2).tolist()
            if F1.get("quali_laps"):
                ql_new = []
                for ql in F1["quali_laps"]:
                    qa = np.array(ql)
                    qxy = f1data.apply(Tfit, f1data.invert(F1["fit"], qa[:, :2]))
                    ql_new.append(np.c_[qxy, qa[:, 2]].round(2).tolist())
                F1["quali_laps"] = ql_new
            json.dump(F1, open(f1_path, "w"))

        # 2. Bump-free OpenF1 heights -> web/lid/<tid>.json
        rng_m = max_grd = max_stp = max_spk = 0.0
        if F1 is not None:
            h_prof, cov = extract_openf1_heights(P, F1, slug)
            lid_obj = {"s": [int(round(v * 100)) for v in h_prof], "src": "openf1", "year": F1.get("year", 2026)}
            json.dump(lid_obj, open(os.path.join(ROOT, "web", "lid", tid + ".json"), "w"), separators=(",", ":"))
            rng_m = float(h_prof.max() - h_prof.min())
            gw = (np.roll(h_prof, -5) - np.roll(h_prof, 5)) / (10 * P["ds"])
            max_grd = float(np.abs(gw).max() * 100)
            max_stp = float(np.abs(np.diff(np.r_[h_prof, h_prof[0]])).max() * 100)
            max_spk = float(np.abs(h_prof - loop_median(h_prof, 10)).max() * 100)

        # 3. 100% Universal Pit Lane (all 24 circuits — OpenF1 + OSM, tangent-blended, tunnel-aware)
        from pit_lane import extract_pit_lane_universal
        osm_path = os.path.join(ROOT, "web", "osm", tid + ".json")
        pit_res = extract_pit_lane_universal(P, W, osm_path, F1, is_street=(kind == "street"))
        if pit_res:
            T["pit"] = pit_res["pit"]
            T["pitW"] = pit_res["pitW"]
            T["pitSrc"] = pit_res["pitSrc"]
            if pit_res["pitTu"]:
                T["pitTu"] = pit_res["pitTu"]
            else:
                T.pop("pitTu", None)
        # Remove legacy per-circuit building overrides so every circuit uses the universal pit-building-only engine
        T.pop("pitb", None)
        T.pop("noStands", None)

        # 4. Data-driven kerbs
        T["kerbs"] = build_kerbs(P, W, F1, tid)

        # 5. Circuit-specific run-offs (painted run-offs + gravel traps + kerbside margins, zero brand names!)
        T["runoffs"] = build_runoffs(P, W, tid, kind)

        pit_len = len(T.get("pit", [])) // 2
        pst = pit_res["stats"] if pit_res else {}
        summary.append(
            f"{slug:15s} {tid:7s} h_rng={rng_m:6.2f}m grd={max_grd:4.1f}% spk={max_spk:4.1f}cm pit={pit_len:3d}pts({pst.get('len_m',0):5.0f}m,{T.get('pitSrc','')},tu={len(T.get('pitTu',[]))}) kerbs={len(T.get('kerbs', [])):2d}"
        )

    # Write updated window.TRACKS back into web/index.html
    new_tracks_str = "window.TRACKS=" + json.dumps(TRACKS, separators=(",", ":")) + ";</script>"
    new_html = html[:m.start()] + new_tracks_str + html[m.end():]
    open(html_path, "w", encoding="utf-8").write(new_html)
    print("\n".join(summary))
    print("\nUpdated web/index.html and web/lid/*.json for all 24 circuits!")


if __name__ == "__main__":
    main()
