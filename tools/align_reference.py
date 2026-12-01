"""Align each downloaded Sketchfab reference model with the real (OSM) track and measure the
track's height profile from it.  Output: tracks/<dir>/sketchfab-reference/track-profile.json
([[x, n, height], ...] in the same local metres as centerline.json), used by trackgen.

The model is only measured; none of its geometry or textures end up in our map."""
import glob, io, json, os, struct, sys, zipfile
import numpy as np
from scipy import ndimage, spatial

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def load_gltf(d):
    ref = os.path.join(d, "sketchfab-reference")
    parts = sorted(glob.glob(os.path.join(ref, "*.part*")))
    if parts: data = b"".join(open(p, "rb").read() for p in parts); name = os.path.basename(parts[0]).split(".part")[0]
    else:
        fs = [f for f in glob.glob(os.path.join(ref, "model*")) if f.endswith((".glb", ".zip"))]
        if not fs: return None
        name = fs[0]; data = open(fs[0], "rb").read()
    if name.endswith(".glb"):
        ln = struct.unpack("<I", data[12:16])[0]
        j = json.loads(data[20:20 + ln]); off = 20 + ln
        bl = struct.unpack("<I", data[off:off + 4])[0]
        bufs = [data[off + 8: off + 8 + bl]]
    else:
        z = zipfile.ZipFile(io.BytesIO(data))
        g = [n for n in z.namelist() if n.endswith(".gltf")][0]
        j = json.loads(z.read(g)); base = os.path.dirname(g)
        bufs = [z.read(os.path.join(base, b["uri"]).lstrip("/")) for b in j["buffers"]]
    return j, bufs

def node_mat(n):
    if "matrix" in n: return np.array(n["matrix"], dtype=np.float64).reshape(4, 4).T
    t = np.array(n.get("translation", [0, 0, 0])); r = n.get("rotation", [0, 0, 0, 1]); s = np.array(n.get("scale", [1, 1, 1]))
    x, y, z, w = r
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    M = np.eye(4); M[:3, :3] = R * s; M[:3, 3] = t
    return M

def vertices(j, bufs):
    out = []
    def acc(i):
        a = j["accessors"][i]; bv = j["bufferViews"][a["bufferView"]]
        if a["componentType"] != 5126 or a["type"] != "VEC3": return None
        b = bufs[bv.get("buffer", 0)]; o = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        st = bv.get("byteStride", 12); n = a["count"]
        raw = np.frombuffer(b, dtype=np.uint8, count=st * (n - 1) + 12, offset=o)
        idx = (np.arange(n)[:, None] * st + np.arange(12)[None, :])
        return raw[idx].copy().view(np.float32).reshape(n, 3).astype(np.float64)
    def walk(i, M):
        n = j["nodes"][i]; M2 = M @ node_mat(n)
        if "mesh" in n:
            for p in j["meshes"][n["mesh"]]["primitives"]:
                v = acc(p["attributes"]["POSITION"])
                if v is not None: out.append(v @ M2[:3, :3].T + M2[:3, 3])
        for c in n.get("children", []): walk(c, M2)
    for i in j["scenes"][j.get("scene", 0)]["nodes"]: walk(i, np.eye(4))
    return np.concatenate(out)

def raster(p, cell, x0, y0, w, h):
    ij = np.floor((p - [x0, y0]) / cell).astype(int)
    ok = (ij[:, 0] >= 0) & (ij[:, 0] < w) & (ij[:, 1] >= 0) & (ij[:, 1] < h)
    img = np.zeros((h, w)); np.add.at(img, (ij[ok, 1], ij[ok, 0]), 1.0)
    return img

def best_shift(D, T):
    F = np.fft.rfft2(D, s=(D.shape[0] + T.shape[0], D.shape[1] + T.shape[1]))
    G = np.fft.rfft2(T, s=F.shape[:1] + (D.shape[1] + T.shape[1],))
    c = np.fft.irfft2(F * np.conj(G), s=(D.shape[0] + T.shape[0], D.shape[1] + T.shape[1]))
    k = np.unravel_index(np.argmax(c), c.shape)
    return c[k], k, c.shape

def align(model2d, cl, cell, angles, mirrors, around=None):
    # target: the track centre line, dilated, zero mean
    x0, y0 = cl.min(0) - 60; x1, y1 = cl.max(0) + 60
    W, H = int((x1 - x0) / cell) + 1, int((y1 - y0) / cell) + 1
    T = raster(cl, cell, x0, y0, W, H) > 0
    T = ndimage.binary_dilation(T, iterations=max(1, int(6 / cell))).astype(float); T -= T.mean()
    best = None
    for m in mirrors:
        P = model2d * [m, 1]
        for a in angles:
            c, s = np.cos(a), np.sin(a)
            Q = P @ np.array([[c, s], [-s, c]])
            if around is not None: Q = Q + around[0]  # around = (translation) for refinement window
            qx0, qy0 = Q.min(0); qx1, qy1 = Q.max(0)
            w, h = int((qx1 - qx0) / cell) + 1, int((qy1 - qy0) / cell) + 1
            if w * h > 6e6: continue
            D = np.log1p(raster(Q, cell, qx0, qy0, w, h))
            D = D - ndimage.uniform_filter(D, size=max(3, int(40 / cell)))
            v, k, shp = best_shift(D, T)
            dy = k[0] if k[0] < D.shape[0] else k[0] - shp[0]
            dx = k[1] if k[1] < D.shape[1] else k[1] - shp[1]
            # D shifted by (dx, dy) cells matches T: model point q -> q - qmin - (dx,dy)*cell + tmin
            t = np.array([x0 - qx0 - dx * cell, y0 - qy0 - dy * cell])
            if around is not None: t = t + around[0]
            if best is None or v > best[0]: best = (v, m, a, t)
    return best

def main(d):
    cl_file = os.path.join(d, "centerline.json")
    if not os.path.exists(cl_file): print(d, "no centerline.json (run trackgen first)"); return
    g = load_gltf(d)
    if g is None: print(os.path.basename(d), "no reference model"); return
    V = vertices(*g)
    cl3 = np.array(json.load(open(cl_file))); cl = cl3[:, :2]
    m2 = np.c_[V[:, 0], -V[:, 2]]; my = V[:, 1]
    # units: compare spans
    span_m = np.percentile(m2, 98, axis=0) - np.percentile(m2, 2, axis=0); span_c = cl.max(0) - cl.min(0)
    k = np.sqrt(np.prod(span_m) / np.prod(span_c))
    scale = 1.0
    for s in (0.01, 0.1, 1.0, 10.0, 100.0):
        if 0.3 < k * s < 3.5: scale = s; break
    m2 = m2 * scale; my = my * scale
    c = m2.mean(0); m2 = m2 - c
    rng = np.random.default_rng(1)
    sub = m2[rng.choice(len(m2), min(len(m2), 400000), replace=False)]
    best = align(sub, cl, 6.0, np.radians(np.arange(0, 360, 2.0)), (1, -1))
    _, mir, ang, t = best
    rot = lambda P, a: P @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    A = rot(m2 * [mir, 1], ang) + t
    # refine on the circuit area only
    lo, hi = cl.min(0) - 150, cl.max(0) + 150
    crop = A[(A[:, 0] > lo[0]) & (A[:, 0] < hi[0]) & (A[:, 1] > lo[1]) & (A[:, 1] < hi[1])]
    cc = crop.mean(0)
    sub2 = crop[rng.choice(len(crop), min(len(crop), 400000), replace=False)] - cc
    b2 = align(sub2, cl, 3.0, np.radians(np.arange(-3.0, 3.01, 0.5)), (1,))
    if b2 is not None:
        _, _, da, t2 = b2
        A = rot(A - cc, da) + t2; ang += da
    t = np.zeros(2)
    # final fine translation by local search
    tree0 = spatial.cKDTree(A + t)
    def score(tt):
        dd, _ = tree0.query(cl - tt, k=1, distance_upper_bound=6.0); return np.mean(np.minimum(dd, 6.0))
    bt = np.zeros(2); bs = score(bt)
    for step in (2.0, 1.0, 0.5):
        for dx in (-step, 0, step):
            for dy in (-step, 0, step):
                s = score(bt + [dx, dy])
                if s < bs: bs, bt = s, bt + [dx, dy]
    A = A + t + bt
    tree = spatial.cKDTree(A)
    prof = []; cover = 0
    for (x, n, hd) in cl3:
        idx = tree.query_ball_point([x, n], 3.5)
        if len(idx) < 4: continue
        cover += 1
        prof.append([x, n, float(np.percentile(my[idx], 25))])
    frac = cover / len(cl3)
    if frac < 0.6:
        print(os.path.basename(d), f"alignment failed (coverage {frac:.0%}, mean dist {bs:.1f} m) – not used"); return
    P = np.array(prof)
    # remove outliers (gantries, bridges above): compare against a running median
    h = P[:, 2]; med = ndimage.median_filter(h, size=31, mode="wrap")
    ok = np.abs(h - med) < 2.5
    P = P[ok]
    # absolute level: match the terrain scan on average
    dem = {(round(a, 3), round(b, 3)): c for a, b, c in cl3}
    off = np.median(cl3[:, 2]) - np.median(P[:, 2])
    P[:, 2] += off
    out = os.path.join(d, "sketchfab-reference", "track-profile.json")
    json.dump([[round(a, 2), round(b, 2), round(c, 2)] for a, b, c in P], open(out, "w"))
    rel = P[:, 2] - P[:, 2].min()
    print(os.path.basename(d), f"aligned: rot {np.degrees(ang):.1f}°, mirror {mir == -1}, scale {scale}, coverage {frac:.0%}, "
          f"fit {bs:.2f} m, height range {rel.max():.1f} m", flush=True)

if __name__ == "__main__":
    ds = sys.argv[1:] or sorted(os.listdir(os.path.join(ROOT, "tracks")))
    for d in ds: main(os.path.join(ROOT, "tracks", d))
