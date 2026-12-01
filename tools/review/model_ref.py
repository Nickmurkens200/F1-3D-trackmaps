"""Use a downloaded reference model of a circuit ONLY as a measurement source: align it to the app frame and
report, per material, where its geometry sits relative to the track (lateral offset, height, along-lap extent).
No geometry or texture from the model is copied into the app.

usage: python3 tools/review/model_ref.py <slug> <tracks-folder>
writes cache/modelref/<slug>.npz (aligned vertices per material) and review/<slug>/model_materials.json + model_textures.png"""
import io, json, os, sys, zipfile
import numpy as np
from scipy import spatial
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import align_reference as A

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def vertices_by_material(j, bufs):
    out = {}
    def acc(i):
        a = j["accessors"][i]; bv = j["bufferViews"][a["bufferView"]]
        if a["componentType"] != 5126 or a["type"] != "VEC3": return None
        b = bufs[bv.get("buffer", 0)]; o = bv.get("byteOffset", 0) + a.get("byteOffset", 0); st = bv.get("byteStride", 12); n = a["count"]
        raw = np.frombuffer(b, dtype=np.uint8, count=st * (n - 1) + 12, offset=o)
        return raw[(np.arange(n)[:, None] * st + np.arange(12)[None, :])].copy().view(np.float32).reshape(n, 3).astype(np.float64)
    def walk(i, M):
        n = j["nodes"][i]; M2 = M @ A.node_mat(n)
        if "mesh" in n:
            for p in j["meshes"][n["mesh"]]["primitives"]:
                v = acc(p["attributes"]["POSITION"])
                if v is not None: out.setdefault(p.get("material", -1), []).append(v @ M2[:3, :3].T + M2[:3, 3])
        for c in n.get("children", []): walk(c, M2)
    for i in j["scenes"][j.get("scene", 0)]["nodes"]: walk(i, np.eye(4))
    return {k: np.concatenate(v) for k, v in out.items()}

def main(slug, folder):
    W = json.load(open(os.path.join(ROOT, "review", slug, "world.json")))
    cl = np.c_[W["x"], W["z"]]; y = np.array(W["y"]); ds = W["ds"]; n = W["n"]; nx, nz = np.array(W["nx"]), np.array(W["nz"])
    j, bufs = A.load_gltf(os.path.join(ROOT, "tracks", folder))
    byM = vertices_by_material(j, bufs)
    V = np.concatenate(list(byM.values()))
    m2 = np.c_[V[:, 0], V[:, 2]]  # app frame: x, z(south) – mirror search covers the handedness
    c = m2.mean(0); m2c = m2 - c; rng = np.random.default_rng(1)
    sub = m2c[rng.choice(len(m2c), min(len(m2c), 400000), replace=False)]
    best = A.align(sub, cl, 6.0, np.radians(np.arange(0, 360, 2.0)), (1, -1)); _, mir, ang, t = best
    rot = lambda P, a: P @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    Aall = rot(m2c * [mir, 1], ang) + t
    lo, hi = cl.min(0) - 150, cl.max(0) + 150
    crop = Aall[(Aall[:, 0] > lo[0]) & (Aall[:, 0] < hi[0]) & (Aall[:, 1] > lo[1]) & (Aall[:, 1] < hi[1])]; cc = crop.mean(0)
    b2 = A.align(crop[rng.choice(len(crop), min(len(crop), 400000), replace=False)] - cc, cl, 3.0, np.radians(np.arange(-3, 3.01, .5)), (1,))
    da, t2 = (b2[2], b2[3]) if b2 else (0.0, cc)
    T = lambda P: rot(rot((P - c) * [mir, 1], ang) + t - cc, da) + t2
    # vertical: match the model's road height to the project track height (median offset near the centre line)
    tree = spatial.cKDTree(cl)
    out = {}; info = []
    allxy = T(m2); dd, ii = tree.query(allxy); road = dd < W["W"] * .6
    yoff = np.median(y[ii[road]] - V[road, 1])
    for mi, v in byM.items():
        xy = T(np.c_[v[:, 0], v[:, 2]]); h = v[:, 1] + yoff
        d, ii = tree.query(xy); lat = (xy[:, 0] - cl[ii, 0]) * nx[ii] + (xy[:, 1] - cl[ii, 1]) * nz[ii]; above = h - y[ii]
        out[str(mi)] = np.c_[xy, h, ii, lat, above].astype(np.float32)
        near = d < 60
        info.append(dict(material=int(mi), name=(j["materials"][mi]["name"] if mi >= 0 else None), verts=int(len(v)), near_share=round(float(near.mean()), 2),
            lat_abs_p10=round(float(np.percentile(np.abs(lat), 10)), 1), lat_abs_p50=round(float(np.percentile(np.abs(lat), 50)), 1),
            above_p5=round(float(np.percentile(above, 5)), 1), above_p95=round(float(np.percentile(above, 95)), 1),
            lap_cover_pct=round(float(len(np.unique(ii[near] // 10)) / (n / 10) * 100), 1)))
    os.makedirs(os.path.join(ROOT, "cache", "modelref"), exist_ok=True)
    np.savez_compressed(os.path.join(ROOT, "cache", "modelref", slug + ".npz"), **out)
    d, _ = tree.query(allxy[rng.choice(len(allxy), 200000)]); print("alignment: mirror", mir, "rotation %.1f°" % np.degrees(ang + da), "share of model within 10 m of the track line %.0f%%" % ((d < 10).mean() * 100))
    json.dump(sorted(info, key=lambda r: -r["verts"]), open(os.path.join(ROOT, "review", slug, "model_materials.json"), "w"), indent=0)
    # contact sheet of the model's textures, labelled with material number (reference only)
    from PIL import Image, ImageDraw
    z = None
    ref = os.path.join(ROOT, "tracks", folder, "sketchfab-reference")
    zf = [f for f in os.listdir(ref) if f.endswith(".zip")]
    if zf:
        z = zipfile.ZipFile(os.path.join(ref, zf[0])); names = z.namelist()
        tiles = []
        for r in sorted(info, key=lambda r: r["material"]):
            mi = r["material"]
            if mi < 0: continue
            m = j["materials"][mi]; t = m.get("pbrMetallicRoughness", {}).get("baseColorTexture", {}).get("index")
            im = Image.new("RGB", (128, 128), tuple(int(255 * c) for c in m.get("pbrMetallicRoughness", {}).get("baseColorFactor", [1, 1, 1])[:3]))
            if t is not None:
                uri = j["images"][j["textures"][t]["source"]].get("uri", ""); cand = [nm for nm in names if nm.endswith(uri)]
                if cand:
                    try: im = Image.open(io.BytesIO(z.read(cand[0]))).convert("RGB").resize((128, 128))
                    except Exception: pass
            dr = ImageDraw.Draw(im); dr.rectangle([0, 0, 127, 14], fill=(0, 0, 0)); dr.text((2, 1), f"{mi} |{r['lat_abs_p50']}m h{r['above_p95']}", fill=(255, 255, 0)); tiles.append(im)
        cols = 12; sheet = Image.new("RGB", (cols * 128, ((len(tiles) + cols - 1) // cols) * 128), "white")
        for k, im in enumerate(tiles): sheet.paste(im, ((k % cols) * 128, (k // cols) * 128))
        sheet.save(os.path.join(ROOT, "review", slug, "model_textures.png"))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
