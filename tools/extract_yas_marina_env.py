"""Extract Yas Marina Circuit (ae-2009) exact pit lane, Turn 1 -> Turn 2/3
underground tunnel routing, alternate-layout track connectors, brand-free
run-offs (solid Yas Blue, parallel blue bands, light-grey Turn 3 run-off,
sand/gravel gore wedges, grass infields), red/white/green kerbs, and exact
barrier walls/Armco/Tecpro/catch-fences from:
  tracks/24-abu-dhabi-yas-marina/sketchfab-reference/model.glb

Strictly obeys all rules:
  - NEVER touches window.TRACKS['ae-2009'].p or web/lid/ae-2009.json.
  - Updates ONLY ae-2009's pit, pitTu, pitW, pitSrc in web/index.html.
  - Writes compact quantized Int16 binary web/models/ae-2009-env.bin + .json
    (magic "YASE", 13 merged material buckets) with relative vertical offsets
    dy above model.glb local surface so runtime anchors every vertex cleanly
    to our real 2026 OpenF1 elevation field H(x, z).
  - Excludes ALL sponsor meshes (m[15], m[16], m[29], m[37], m[77]).
  - Clips out obsolete 2021 inner chicane walls at the two 2026-reprofiled
    corners (Turn 5 North Hairpin & Turn 9 Marsa Corner) so ZERO barriers
    ever cross or clip our untouched 2026 main track or pit lane.
"""
import io
import json
import math
import os
import re
import struct
import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

from extract_yas_marina_assets import (
    ROOT, GLB_PATH, HTML_PATH, QA_DIR,
    load_glb, read_mesh, solve_alignment, transform_pts, catmull_rom_resample,
)

OUT_ENV_BIN = os.path.join(ROOT, "web", "models", "ae-2009-env.bin")
OUT_ENV_JSON = os.path.join(ROOT, "web", "models", "ae-2009-env.json")

W_TRK = 7.5   # Yas Marina main track half-width (15 m total, untouched 1:1)
W_PIT = 5.0   # Yas Marina pit lane half-width (10 m total, untouched 1:1)


def read_mesh_with_uv(gltf, buf, M, mi):
    """Read transformed 3D vertices, triangle indices, and TEXCOORD_0 UVs (if present)."""
    vh, idx = read_mesh(gltf, buf, M, mi)
    pr = gltf["meshes"][mi]["primitives"][0]
    uv = None
    if "TEXCOORD_0" in pr["attributes"]:
        a = gltf["accessors"][pr["attributes"]["TEXCOORD_0"]]
        bv = gltf["bufferViews"][a["bufferView"]]
        o = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        st = bv.get("byteStride", 8)
        raw = np.frombuffer(buf, dtype=np.uint8, count=a["count"] * st, offset=o).reshape(a["count"], st)
        uv = np.frombuffer(raw[:, :8].tobytes(), dtype=np.float32).reshape(-1, 2)
    return vh, idx, uv


def load_mesh_texture_rgb(gltf, buf, mi):
    """Return HxWx3 uint8 RGB numpy array for mesh mi's baseColorTexture, or None."""
    mat_idx = gltf["meshes"][mi]["primitives"][0].get("material", -1)
    if mat_idx < 0:
        return None
    pbr = gltf["materials"][mat_idx].get("pbrMetallicRoughness", {})
    bct = pbr.get("baseColorTexture")
    if not bct:
        return None
    ii = gltf["textures"][bct["index"]]["source"]
    bv = gltf["bufferViews"][gltf["images"][ii]["bufferView"]]
    raw = buf[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
    return np.array(Image.open(io.BytesIO(raw)).convert("RGB"))


def sample_tri_rgb(tex, uv, idx):
    """Sample average RGB color at centroid UV for every triangle in idx."""
    H, W, _ = tex.shape
    uvm = (uv[idx[:, 0]] + uv[idx[:, 1]] + uv[idx[:, 2]]) / 3.0
    u = np.mod(uvm[:, 0], 1.0)
    v = np.mod(uvm[:, 1], 1.0)
    px = np.clip((u * (W - 1)).astype(int), 0, W - 1)
    py = np.clip((v * (H - 1)).astype(int), 0, H - 1)
    return tex[py, px].astype(float)


def compute_track_frame(p2026):
    """Compute unit tangents (tx, tz) and LEFT normals (nx, nz) = (tz, -tx) of p2026."""
    dp = np.roll(p2026, -1, axis=0) - np.roll(p2026, 1, axis=0)
    dl = np.hypot(dp[:, 0], dp[:, 1])
    dl[dl < 1e-6] = 1.0
    tx, tz = dp[:, 0] / dl, dp[:, 1] / dl
    nx, nz = tz, -tx  # verified: at Turn 1-2 going North, (nx, nz) points West/Left!
    return tx, tz, nx, nz


def extract_pit_lane_exact(gltf, buf, M, A, t, sc, p2026):
    """Build exact tangential Pit Entry (matching ddb88ff0.jpg & m[21]),
    ruler-straight Pit Lane, open-cut Turn 1 entry trench (202ff89d.jpg),
    enclosed Turn 1 -> Turn 2/3 underground tunnel, and smooth Turn 3 LEFT-side
    rejoin (9216a7ed.jpg) that NEVER crosses Turn 2-3 centerline!"""
    v36, _ = read_mesh(gltf, buf, M, 36)
    pts36 = transform_pts(v36, A, t, sc)
    tree26 = cKDTree(p2026)
    tx, tz, nx, nz = compute_track_frame(p2026)

    # 1. Fit ruler-straight Pit Straight centerline south of main straight (X in [-195..+180])
    pit_str_pts = []
    for xg in np.linspace(-195, 180, 12):
        cand = np.where((np.abs(p2026[:, 0] - xg) < 12) & (p2026[:, 1] > -120) & (p2026[:, 1] < 40))[0]
        if len(cand):
            j = cand[np.argmin(np.abs(p2026[cand, 0] - xg))]
            sub = pts36[
                (np.abs(pts36[:, 0] - xg) < 12)
                & (pts36[:, 2] > p2026[j, 1] + 14)
                & (pts36[:, 2] < p2026[j, 1] + 32)
                & (pts36[:, 1] > -1.5)
            ]
            if len(sub) > 20:
                pit_str_pts.append([float(xg), float(np.median(sub[:, 2]))])
            else:
                pit_str_pts.append([float(xg), float(p2026[j, 1] + 22.0)])
    ps_arr = np.array(pit_str_pts)
    slope, intercept = np.polyfit(ps_arr[:, 0], ps_arr[:, 1], 1)
    # Pit straight runs from X=-195 to X=+185
    pit_str = [[float(xg), float(slope * xg + intercept)] for xg in np.linspace(-195, 185, 12)]

    # 2. Exact tangential Pit Entry matching ddb88ff0.jpg & dead-center through m[21] (red/white/green pit-entry kerb!)
    # Peels off tangentially from inside of final corner p[2132..2142], sweeps monotonically around
    # the sand/gravel gore wedge directly onto ruler-straight pit lane (ZERO S-wiggle, ZERO kerb overlap!).
    def pit_z(xg):
        return float(slope * xg + intercept)

    entry_ctrl = [
        [float(p2026[2132, 0]), float(p2026[2132, 1])],
        [float(p2026[2142, 0]), float(p2026[2142, 1])],
        [-299.2, 10.0],
        [-295.2, -1.0],
        [-288.0, -8.4],
        [-275.0, pit_z(-275.0) + 0.6],
        [-255.0, pit_z(-255.0)],
        [-225.0, pit_z(-225.0)],
        [-195.0, pit_z(-195.0)],
    ]

    # 3. Open-cut Turn 1 entry trench (202ff89d.jpg) -> Enclosed Turn 1 U-tunnel -> Turn 2/3 portal (9216a7ed.jpg)
    def refine_ref(x, z, r=10.0, y_max=None):
        mask = np.hypot(pts36[:, 0] - x, pts36[:, 2] - z) < r
        if y_max is not None:
            mask &= pts36[:, 1] < y_max
        sub = pts36[mask]
        if len(sub) >= 12:
            return [float(np.median(sub[:, 0])), float(np.median(sub[:, 2]))]
        return [float(x), float(z)]

    trench_and_tunnel_ctrl = [
        refine_ref(205, -77, 10, y_max=-0.3),
        refine_ref(228, -80, 10, y_max=-1.0),
        refine_ref(248, -85, 10, y_max=-2.0),   # <- Turn 1 tunnel entrance portal under blue run-off!
        refine_ref(263, -98, 10, y_max=-2.5),
        refine_ref(254, -118, 10, y_max=-2.5),
        refine_ref(232, -136, 10, y_max=-2.5),
        refine_ref(217, -168, 12, y_max=-1.2),
        refine_ref(207, -215, 12, y_max=-0.5),
        refine_ref(196, -268, 12, y_max=0.2),
        [185.0, -304.0],
        [168.0, -333.0],
        [142.0, -352.0],                        # <- Turn 2/3 tunnel exit portal! (lat ~ +26m LEFT of p[244])
    ]

    # 4. Smooth Turn 3 LEFT-side climbing exit ramp tapering tangentially onto p[296] (ZERO track crossing!)
    def left_of(pi, lat_m):
        return [float(p2026[pi, 0] + nx[pi] * lat_m), float(p2026[pi, 1] + nz[pi] * lat_m)]

    exit_rejoin_ctrl = [
        left_of(254, 20.5),   # just outside Turn 2/3 portal with red/white chevron nose
        left_of(264, 14.5),   # running cleanly parallel alongside Turn 3 outside
        left_of(274, 10.2),   # smoothly tapering toward Turn 3 edge
        left_of(284, 5.5),
        left_of(292, 2.0),
        [float(p2026[298, 0]), float(p2026[298, 1])],
        [float(p2026[303, 0]), float(p2026[303, 1])],
    ]

    all_ctrl = entry_ctrl + pit_str[1:] + trench_and_tunnel_ctrl + exit_rejoin_ctrl
    pit_dense = catmull_rom_resample(all_ctrl, ds=2.0)
    # 4 light Laplacian smoothing passes keeping endpoints pinned to p2026
    for _ in range(4):
        tmp = pit_dense.copy()
        tmp[1:-1] = 0.25 * pit_dense[:-2] + 0.5 * pit_dense[1:-1] + 0.25 * pit_dense[2:]
        pit_dense = tmp

    # Determine EXACT enclosed tunnel span [tu_start, tu_end]:
    # Starts right where pit lane enters underneath Turn 1's blue run-off (~X=246, Z=-84)
    # Ends cleanly at the Turn 2/3 inflection portal (~(142, -352))!
    d_ent = np.hypot(pit_dense[:, 0] - 246.0, pit_dense[:, 1] - (-84.0))
    d_ext = np.hypot(pit_dense[:, 0] - 142.0, pit_dense[:, 1] - (-352.0))
    tu_start = int(np.argmin(d_ent))
    tu_end = int(np.argmin(d_ext))
    tu_spans = [[tu_start, tu_end]]

    # Sanity audit: verify ZERO Turn 2-3 crossing after tu_end!
    dp_chk, ip_chk = tree26.query(pit_dense[tu_end:])
    rel_chk = pit_dense[tu_end:] - p2026[ip_chk]
    lat_chk = rel_chk[:, 0] * nx[ip_chk] + rel_chk[:, 1] * nz[ip_chk]
    min_lat_after = float(lat_chk.min())
    print(f"Extracted EXACT Yas Marina pit lane: {len(pit_dense)} pts ({len(pit_dense)*2}m), pitTu={tu_spans}")
    print(f"  Turn 1 portal start pit[{tu_start}] = ({pit_dense[tu_start,0]:.1f}, {pit_dense[tu_start,1]:.1f})")
    print(f"  Turn 2/3 portal exit pit[{tu_end}] = ({pit_dense[tu_end,0]:.1f}, {pit_dense[tu_end,1]:.1f})")
    print(f"  Min signed lateral offset after Turn 2/3 portal (must be >= -0.5m, zero crossing!): {min_lat_after:+.2f}m")
    assert min_lat_after >= -0.6, f"Pit exit crossed track centerline! min_lat={min_lat_after}"
    return pit_dense, tu_spans


def extract_yas_environment(gltf, buf, M, A, t, sc, p2026, pit_pts, pit_tu):
    """Extract ALL Yas Marina alternate-layout asphalt, exact brand-free run-offs
    (solid Yas Blue, parallel blue bands, light-grey paved run-offs, sand/gravel
    gore wedges, grass infields), red/white/green kerbs, and exact barriers
    (concrete walls, Armco guardrails, corner Tecpro, catch fencing) from model.glb
    into web/models/ae-2009-env.bin + .json."""
    tree26 = cKDTree(p2026)
    tx, tz, nx, nz = compute_track_frame(p2026)
    tu_a, tu_b = pit_tu[0]

    # Open-air pit points (excluding enclosed underground tunnel)
    open_pit_mask = np.ones(len(pit_pts), dtype=bool)
    open_pit_mask[tu_a:tu_b + 1] = False
    open_pit_pts = pit_pts[open_pit_mask]
    tree_pit_open = cKDTree(open_pit_pts)
    tree_pit_all = cKDTree(pit_pts)
    trench_ent_pts = pit_pts[max(0, tu_a - 28):tu_a]
    trench_ext_pts = pit_pts[tu_b + 1:min(len(pit_pts), tu_b + 22)]
    tree_trench = cKDTree(np.vstack([trench_ent_pts, trench_ext_pts]))

    # Local model.glb surface elevation reference from flat road/runoff meshes (Y > -0.8m)
    g_list = []
    for mi in (32, 33, 35, 36):
        vh, _ = read_mesh(gltf, buf, M, mi)
        pts = transform_pts(vh, A, t, sc)
        pts = pts[pts[:, 1] > -0.8]
        g_list.append(pts[::3])
    g_pts = np.vstack(g_list)
    tree_glb_gnd = cKDTree(g_pts[:, [0, 2]])

    def sample_glb_gnd(xz):
        _, gi = tree_glb_gnd.query(xz)
        return g_pts[gi, 1]

    # Regions of the two obsolete 2021 inner chicanes replaced in 2026 (drop 2021 barriers/kerbs inside them!)
    def in_obsolete_2021_inner(cx, cz):
        m1 = (cx > -34.0) & (cx < 38.0) & (cz > -1032.0) & (cz < -902.0)
        m2 = (cx > 220.0) & (cx < 405.0) & (cz > 505.0) & (cz < 695.0)
        return m1 | m2

    # 13 clean matte brand-free material buckets
    buckets = [[] for _ in range(13)]

    def add_surface_mesh(mi, b_idx, dy_fixed, max_d_trk=190.0, clip_trk=W_TRK + 0.05,
                         clip_pit=W_PIT + 0.25, allow_tunnel_roof=False, is_alt_road=False,
                         extra_mask_fn=None):
        vh, idx = read_mesh(gltf, buf, M, mi)
        pts = transform_pts(vh, A, t, sc)
        p0, p1, p2 = pts[idx[:, 0]], pts[idx[:, 1]], pts[idx[:, 2]]
        cross = np.cross(p1 - p0, p2 - p0)
        area = 0.5 * np.linalg.norm(cross, axis=1)
        ny = np.abs(cross[:, 1]) / np.maximum(1e-9, 2.0 * area)
        ctr = (p0 + p1 + p2) / 3.0
        ymax = np.maximum(np.maximum(p0[:, 1], p1[:, 1]), p2[:, 1])
        ymin = np.minimum(np.minimum(p0[:, 1], p1[:, 1]), p2[:, 1])

        d_trk_c, _ = tree26.query(ctr[:, [0, 2]])
        d_trk_0, _ = tree26.query(p0[:, [0, 2]])
        d_trk_1, _ = tree26.query(p1[:, [0, 2]])
        d_trk_2, _ = tree26.query(p2[:, [0, 2]])
        d_trk_min = np.minimum(np.minimum(d_trk_0, d_trk_1), d_trk_2)
        d_trk_max = np.maximum(np.maximum(d_trk_0, d_trk_1), d_trk_2)

        d_pit_c, _ = tree_pit_open.query(ctr[:, [0, 2]])
        d_tr_c, _ = tree_trench.query(ctr[:, [0, 2]])
        d_tr_min = np.minimum(
            np.minimum(tree_trench.query(p0[:, [0, 2]])[0], tree_trench.query(p1[:, [0, 2]])[0]),
            tree_trench.query(p2[:, [0, 2]])[0],
        )

        keep = (area > 0.01) & (ny > 0.65) & (ymin > -0.75) & (ymax < 6.5) & (d_trk_c < max_d_trk)
        in_trench = (d_tr_c < W_PIT + 2.4) | (d_tr_min < W_PIT + 0.9)
        if not allow_tunnel_roof:
            keep &= ~in_trench
        else:
            keep &= ~(d_tr_c < W_PIT + 1.4)
            keep &= ~((ctr[:, 0] > 175.0) & (ctr[:, 0] < 244.0) & (ctr[:, 2] > -92.0) & (ctr[:, 2] < -68.0))

        keep &= (d_pit_c > clip_pit)
        keep &= (np.hypot(ctr[:, 0] - 142.0, ctr[:, 2] - (-352.0)) > 8.0)

        if is_alt_road:
            # Keep ONLY genuine alternate-layout connectors (seeded from triangles far from main track, > W+4.5m,
            # grown smoothly across spatial grid to connect right up to main-track edge W+0.1m — ZERO main-track shoulder slivers!)
            d_pit_all_c, _ = tree_pit_all.query(ctr[:, [0, 2]])
            cand = (
                keep
                & (d_trk_c > W_TRK + 0.10)
                & (d_trk_max > W_TRK + 0.65)
                & (d_pit_all_c > 8.5)
                & ~in_obsolete_2021_inner(ctr[:, 0], ctr[:, 2])
                & ~((ctr[:, 0] > 350.0) & (ctr[:, 2] > 550.0))
            )
            cand_idx = np.where(cand)[0]
            # 2D 2.5m-cell flood fill starting strictly from deep alternate-track triangles (d_trk_c > W_TRK + 4.5m).
            # Crucial: ONLY expand BFS out of cells whose max d_trk_c > W_TRK + 2.6m, so junction cells meet
            # the main track flush with ZERO gap, while BFS NEVER walks sideways along main-track shoulder slivers!
            cell_map = {}
            cell_max_d = {}
            for ci in cand_idx:
                g = (int(math.floor(ctr[ci, 0] / 2.5)), int(math.floor(ctr[ci, 2] / 2.5)))
                cell_map.setdefault(g, []).append(ci)
                dc = float(d_trk_c[ci])
                if dc > cell_max_d.get(g, -1.0):
                    cell_max_d[g] = dc
            seed_cells = {g for g, md in cell_max_d.items() if md > W_TRK + 4.5}
            vis = set(seed_cells)
            q = list(seed_cells)
            while q:
                ux, uz = q.pop()
                if cell_max_d.get((ux, uz), 0.0) <= W_TRK + 2.6:
                    continue
                for dx in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        nb = (ux + dx, uz + dz)
                        if nb in cell_map and nb not in vis:
                            vis.add(nb)
                            q.append(nb)
            ks = np.array([ci for g in vis for ci in cell_map[g]], dtype=int)
            if not len(ks):
                return 0
            tris = np.stack([p0[ks], p1[ks], p2[ks]], axis=1)
            tris[:, :, 1] = dy_fixed
            buckets[b_idx].append(tris)
            return len(ks)
        else:
            keep &= (d_trk_c > clip_trk) & (d_trk_min > clip_trk - 1.2)

        if extra_mask_fn is not None:
            keep &= extra_mask_fn(ctr, p0, p1, p2)

        ks = np.where(keep)[0]
        if not len(ks):
            return 0
        tris = np.stack([p0[ks], p1[ks], p2[ks]], axis=1)
        tris[:, :, 1] = dy_fixed
        buckets[b_idx].append(tris)
        return len(ks)

    # ---- 1. Surface layers (strictly ordered dy offsets -> ZERO z-fighting!)
    # Grass infields (m[28] + m[78])
    n0 = add_surface_mesh(28, 0, 0.008, max_d_trk=130.0, clip_trk=W_TRK + 0.35, clip_pit=W_PIT + 0.6)
    n0 += add_surface_mesh(78, 0, 0.006, max_d_trk=130.0, clip_trk=W_TRK + 0.35, clip_pit=W_PIT + 0.6)

    # Light-grey paved run-offs & aprons (m[32] + m[33]) — includes sweeping Turn 3 light-grey run-off!
    n1 = add_surface_mesh(32, 1, 0.015, max_d_trk=165.0, clip_trk=W_TRK + 0.15, clip_pit=W_PIT + 0.35)
    n1 += add_surface_mesh(33, 1, 0.015, max_d_trk=165.0, clip_trk=W_TRK + 0.15, clip_pit=W_PIT + 0.35)

    # Alternate-layout track asphalt (diagonal N-S connector, curved inner shortcut loop, club connectors!)
    n2 = add_surface_mesh(36, 2, 0.021, max_d_trk=165.0, is_alt_road=True)

    # Solid & parallel-band Yas Blue run-offs (m[35]) — ZERO radial fan stripes!
    n3 = add_surface_mesh(35, 3, 0.026, max_d_trk=165.0, clip_trk=W_TRK + 0.10, clip_pit=W_PIT + 0.30, allow_tunnel_roof=True)

    # Sand / gravel gore wedges (m[30]) — includes exact pit-entry gore wedge (ddb88ff0.jpg)!
    n4 = add_surface_mesh(30, 4, 0.029, max_d_trk=60.0, clip_trk=2.5, clip_pit=1.5)

    # ---- 2. Kerbs (m[21] red/white/green pit-entry kerb + m[23,24] alternate-track & gore kerbs)
    n5 = n6 = n7 = 0
    for mi in (21, 23, 24):
        vh, idx, uv = read_mesh_with_uv(gltf, buf, M, mi)
        pts = transform_pts(vh, A, t, sc)
        tex = load_mesh_texture_rgb(gltf, buf, mi)
        p0, p1, p2 = pts[idx[:, 0]], pts[idx[:, 1]], pts[idx[:, 2]]
        cross = np.cross(p1 - p0, p2 - p0)
        area = 0.5 * np.linalg.norm(cross, axis=1)
        ctr = (p0 + p1 + p2) / 3.0
        ymin = np.minimum(np.minimum(p0[:, 1], p1[:, 1]), p2[:, 1])

        d_trk_c, _ = tree26.query(ctr[:, [0, 2]])
        d_pit_c, _ = tree_pit_all.query(ctr[:, [0, 2]])

        # Surface kerbs only (tunnel kerbs are built directly on the 3D tunnel floor in web/index.html!)
        keep = (area > 0.005) & (ymin > -0.75) & (d_trk_c < 140.0) & ~in_obsolete_2021_inner(ctr[:, 0], ctr[:, 2])
        if mi == 21:
            # Pit-entry red/white/green kerbs: keep ALL of m[21] strictly outside 2026 track asphalt!
            keep &= (d_trk_c > W_TRK - 0.1)
        else:
            # Keep alternate-track kerbs, gore-wedge kerbs, and corner kerbs cleanly outside 2026 track asphalt
            # (exclude old Turn 1-2 pit-exit kerbs where our tunnel is now underground)
            keep &= (d_trk_c > W_TRK + 0.05)
            keep &= ~((ctr[:, 0] > 130.0) & (ctr[:, 0] < 270.0) & (ctr[:, 2] > -365.0) & (ctr[:, 2] < -70.0) & (d_pit_c < 14.0))

        ks = np.where(keep)[0]
        if not len(ks):
            continue
        rgb = sample_tri_rgb(tex, uv, idx[ks]) if (tex is not None and uv is not None) else np.full((len(ks), 3), 240.0)
        R, G, B = rgb[:, 0], rgb[:, 1], rgb[:, 2]
        is_green = (G > R + 18) & (G > B + 10)
        is_red = (R > G + 28) & (R > B + 28) & ~is_green
        is_white = ~is_green & ~is_red

        for mask_c, b_idx in ((is_red, 5), (is_white, 6), (is_green, 7)):
            sub_k = ks[mask_c]
            if not len(sub_k):
                continue
            tris = np.stack([p0[sub_k], p1[sub_k], p2[sub_k]], axis=1)
            tris[:, :, 1] = 0.044
            buckets[b_idx].append(tris)
            if b_idx == 5: n5 += len(sub_k)
            elif b_idx == 6: n6 += len(sub_k)
            else: n7 += len(sub_k)

    # ---- 3. Exact Barriers, Walls, Corner Tecpro & Catch Fencing (strictly preserving ALL open gaps!)
    barrier_sample_pts = []

    def add_barrier_mesh(mi, b_idx, min_y=-0.8, max_h=6.5, split_rw=False, is_fence=False):
        vh, idx, uv = read_mesh_with_uv(gltf, buf, M, mi)
        pts = transform_pts(vh, A, t, sc)
        p0, p1, p2 = pts[idx[:, 0]], pts[idx[:, 1]], pts[idx[:, 2]]
        cross = np.cross(p1 - p0, p2 - p0)
        area = 0.5 * np.linalg.norm(cross, axis=1)
        ctr = (p0 + p1 + p2) / 3.0
        ymin = np.minimum(np.minimum(p0[:, 1], p1[:, 1]), p2[:, 1])
        ymax = np.maximum(np.maximum(p0[:, 1], p1[:, 1]), p2[:, 1])

        # Compute height above local model.glb surface
        g_c = sample_glb_gnd(ctr[:, [0, 2]])
        h_top = ymax - g_c
        h_bot = ymin - g_c

        d_trk_c, _ = tree26.query(ctr[:, [0, 2]])
        d_trk_min = np.minimum(
            np.minimum(tree26.query(p0[:, [0, 2]])[0], tree26.query(p1[:, [0, 2]])[0]),
            tree26.query(p2[:, [0, 2]])[0],
        )
        d_pit_open_c, _ = tree_pit_open.query(ctr[:, [0, 2]])
        d_pit_all_c, _ = tree_pit_all.query(ctr[:, [0, 2]])

        keep = (
            (area > 0.004)
            & (ymin > min_y)
            & (h_top > 0.15)
            & (h_top < max_h)
            & (d_trk_c < 145.0)
            & (d_trk_min > W_TRK + 1.45)       # NEVER clip 2026 main track!
            & (d_pit_open_c > W_PIT + 0.55)    # NEVER clip open-air pit lane!
            & ~in_obsolete_2021_inner(ctr[:, 0], ctr[:, 2])  # drop old 2021 North Hairpin & Marsa inner chicanes!
        )
        # Keep Turn 1 open-cut trench & Turn 2/3 portal clear of old model.glb tunnel walls (we build crisp 3D tunnel!)
        keep &= ~((ctr[:, 0] > 180.0) & (ctr[:, 0] < 275.0) & (ctr[:, 2] > -145.0) & (ctr[:, 2] < -68.0) & (d_pit_all_c < 12.0))
        keep &= ~(np.hypot(ctr[:, 0] - 142.0, ctr[:, 2] - (-352.0)) < 11.0)
        # Drop old pit-exit inner/outer walls along the now-underground Turn 1->2/3 stretch (Z in [-360..-140], d_pit < 11)
        keep &= ~((ctr[:, 0] > 135.0) & (ctr[:, 0] < 230.0) & (ctr[:, 2] > -360.0) & (ctr[:, 2] < -140.0) & (d_pit_all_c < 11.0))

        ks = np.where(keep)[0]
        if not len(ks):
            return 0

        # Anchor every vertex's dy cleanly relative to local glb surface (with buried base skirt -0.25m so zero floating!)
        tris = np.stack([p0[ks], p1[ks], p2[ks]], axis=1)
        g_tri = g_c[ks][:, None]
        dy_v = tris[:, :, 1] - g_tri
        if not is_fence:
            # Snap lowest base vertices cleanly -0.25m into terrain so sloped ground never leaves a gap
            base_m = dy_v < 0.12
            dy_v[base_m] = np.minimum(dy_v[base_m], -0.22)
        tris[:, :, 1] = np.clip(dy_v, -0.5, max_h + 0.5)

        if not is_fence:
            barrier_sample_pts.append(ctr[ks, :][:, [0, 2]])

        if split_rw:
            tex = load_mesh_texture_rgb(gltf, buf, mi)
            rgb = sample_tri_rgb(tex, uv, idx[ks]) if (tex is not None and uv is not None) else np.full((len(ks), 3), 240.0)
            is_red = (rgb[:, 0] > rgb[:, 1] + 25) & (rgb[:, 0] > rgb[:, 2] + 25)
            if is_red.any():
                buckets[10].append(tris[is_red])
            if (~is_red).any():
                buckets[11].append(tris[~is_red])
            return len(ks)
        else:
            buckets[b_idx].append(tris)
            return len(ks)

    n8 = add_barrier_mesh(18, 8, min_y=-0.6, max_h=3.0)               # FIA Concrete Walls
    n9 = add_barrier_mesh(19, 9, min_y=-0.6, max_h=2.5)               # Galvanized Steel Armco Guardrails
    n10 = add_barrier_mesh(75, 10, min_y=-0.5, max_h=2.5)             # Red Corner Tecpro Barriers
    n11 = add_barrier_mesh(50, 11, min_y=-0.5, max_h=3.2)             # White Tecpro / Concrete Straight Walls
    n14 = add_barrier_mesh(14, 10, min_y=-0.5, max_h=2.2, split_rw=True)  # Red/White Tyre & Corner End-Caps
    n12 = add_barrier_mesh(82, 12, min_y=-0.6, max_h=6.5, is_fence=True)  # FIA Catch Fencing
    n12 += add_barrier_mesh(81, 12, min_y=-0.5, max_h=4.5, is_fence=True) # Secondary Fencing

    print(
        f"Extracted Yas Marina ENV triangles:\n"
        f"  Surfaces: grass={n0}, greyRunoff={n1}, altAsphalt={n2}, yasBlue={n3}, gravel={n4}\n"
        f"  Kerbs:    red={n5}, white={n6}, green={n7}\n"
        f"  Barriers: concrete={n8}, armco={n9}, redTecpro={n10}, whiteTecpro={n11}, rwCap={n14}, fence={n12}"
    )

    # Pack into compact quantized Int16 binary: web/models/ae-2009-env.bin
    # Format (little-endian):
    #   Header: magic "YASE" (4B), uint32 nBuckets (13), float32 cx, float32 cz, float32 xzScaleInv (25.0), float32 yScaleInv (100.0)
    #   uint32 counts[13] (triangle count per bucket)
    #   For each bucket b in 0..12:
    #     counts[b] * 9 int16 values: (vx-cx)*25, dy*100, (vz-cz)*25 for v0, v1, v2
    # Range: XZ = +/- 1310m at 4cm resolution; Y = +/- 327m at 1cm vertical resolution!
    cx_env = float((p2026[:, 0].min() + p2026[:, 0].max()) * 0.5)
    cz_env = float((p2026[:, 1].min() + p2026[:, 1].max()) * 0.5)
    XZ_INV = 25.0
    Y_INV = 100.0

    merged = []
    counts = []
    for b in range(13):
        if buckets[b]:
            arr = np.concatenate(buckets[b], axis=0)  # (N, 3, 3)
            merged.append(arr)
            counts.append(len(arr))
        else:
            merged.append(np.zeros((0, 3, 3), dtype=np.float32))
            counts.append(0)

    chunks = [struct.pack("<4sIffff13I", b"YASE", 13, cx_env, cz_env, XZ_INV, Y_INV, *counts)]
    for b in range(13):
        if counts[b] == 0:
            continue
        arr = merged[b].reshape(-1, 3)  # (N*3, 3)
        q = np.empty((len(arr), 3), dtype="<i2")
        q[:, 0] = np.clip(np.round((arr[:, 0] - cx_env) * XZ_INV), -32767, 32767).astype("<i2")
        q[:, 1] = np.clip(np.round(arr[:, 1] * Y_INV), -32767, 32767).astype("<i2")
        q[:, 2] = np.clip(np.round((arr[:, 2] - cz_env) * XZ_INV), -32767, 32767).astype("<i2")
        chunks.append(q.tobytes())

    blob = b"".join(chunks)
    os.makedirs(os.path.dirname(OUT_ENV_BIN), exist_ok=True)
    with open(OUT_ENV_BIN, "wb") as f:
        f.write(blob)

    # Downsample barrier 2D points onto a 4m grid for runtime floodlight placement & tree exclusion
    b_all = np.vstack(barrier_sample_pts) if barrier_sample_pts else np.zeros((0, 2))
    if len(b_all):
        cells = {}
        for x, z in b_all:
            k = (int(round(x / 4.0)), int(round(z / 4.0)))
            if k not in cells:
                cells[k] = [round(float(x), 1), round(float(z), 1)]
        b_pts_out = list(cells.values())
    else:
        b_pts_out = []

    # Also compute per-track-sample max outer barrier distance on Left (+1) and Right (-1) for floodlights & trees!
    bar_L = np.zeros(len(p2026), dtype=float)
    bar_R = np.zeros(len(p2026), dtype=float)
    if len(b_pts_out):
        bp_arr = np.array(b_pts_out)
        db, ib = tree26.query(bp_arr)
        for k_i in range(len(bp_arr)):
            if db[k_i] > 55.0:
                continue
            ii = ib[k_i]
            lat = (bp_arr[k_i, 0] - p2026[ii, 0]) * nx[ii] + (bp_arr[k_i, 1] - p2026[ii, 1]) * nz[ii]
            for q_off in range(-4, 5):
                jj = (ii + q_off) % len(p2026)
                if lat >= 0:
                    bar_L[jj] = max(bar_L[jj], abs(lat))
                else:
                    bar_R[jj] = max(bar_R[jj], abs(lat))

    # Downsample alternate-track & runoff points onto a 5m grid for strict tree exclusion
    no_tree_cells = {}
    for b_idx in (1, 2, 3, 4):
        if counts[b_idx]:
            c_xy = merged[b_idx].mean(axis=1)[:, [0, 2]]
            for x, z in c_xy:
                k = (int(round(x / 5.0)), int(round(z / 5.0)))
                if k not in no_tree_cells:
                    no_tree_cells[k] = [round(float(x), 1), round(float(z), 1)]

    manifest = {
        "buckets": 13,
        "triangles": int(sum(counts)),
        "counts": counts,
        "bytes": len(blob),
        "cx": round(cx_env, 2),
        "cz": round(cz_env, 2),
        "xzScaleInv": XZ_INV,
        "yScaleInv": Y_INV,
        "pitEntry": [round(float(pit_pts[0, 0]), 1), round(float(pit_pts[0, 1]), 1)],
        "t1Portal": [round(float(pit_pts[tu_a, 0]), 1), round(float(pit_pts[tu_a, 1]), 1)],
        "t23Portal": [round(float(pit_pts[tu_b, 0]), 1), round(float(pit_pts[tu_b, 1]), 1)],
        "barPts": [v for pt in b_pts_out for v in pt],
        "noTreePts": [v for pt in no_tree_cells.values() for v in pt],
    }
    with open(OUT_ENV_JSON, "w") as f:
        json.dump(manifest, f, separators=(",", ":"))
    print(f"Wrote {OUT_ENV_BIN}: {len(blob)/1024:.1f} KB ({sum(counts)} tris across 13 buckets)")
    print(f"Wrote {OUT_ENV_JSON}: {os.path.getsize(OUT_ENV_JSON)/1024:.1f} KB (barPts={len(b_pts_out)}, noTreePts={len(no_tree_cells)})")
    return merged, counts


def main():
    os.makedirs(QA_DIR, exist_ok=True)
    html = open(HTML_PATH, encoding="utf-8").read()
    m = re.search(r"window\.TRACKS\s*=\s*", html)
    tracks, end_pos = json.JSONDecoder().raw_decode(html, m.end())
    tr = tracks["ae-2009"]
    p2026 = np.array(tr["p"], dtype=float).reshape(-1, 2)

    gltf, buf, M = load_glb(GLB_PATH)
    A, t, sc = solve_alignment(gltf, buf, M, p2026)

    pit_pts, pit_tu = extract_pit_lane_exact(gltf, buf, M, A, t, sc, p2026)
    merged, counts = extract_yas_environment(gltf, buf, M, A, t, sc, p2026, pit_pts, pit_tu)

    # Update ONLY ae-2009's pit, pitTu, pitW, pitSrc in web/index.html (NEVER touching 'p'!)
    tr["pit"] = [round(float(v), 2) for pt in pit_pts for v in pt]
    tr["pitTu"] = pit_tu
    tr["pitW"] = W_PIT
    tr["pitSrc"] = "ref3d+openf1"
    new_json = json.dumps(tracks, separators=(",", ":"))
    new_html = html[:m.end()] + new_json + html[end_pos:]
    with open(HTML_PATH, "w", encoding="utf-8") as f:
        f.write(new_html)
    print("Updated ae-2009 pit lane & Turn 1->2/3 tunnel in web/index.html (2026 track 'p' 100% untouched!)")


if __name__ == "__main__":
    main()
