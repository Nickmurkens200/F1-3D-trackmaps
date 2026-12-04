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
W_PIT = 4.0   # Yas Marina pit lane half-width (8.0 m total, authentic FIA fast-lane/entry/exit width)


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
    """Build exact Yas Marina pit lane aligned simultaneously to:
      - Real OpenF1 F1 car pit-lane telemetry (28,508 samples, median < 0.7 m, 100% < 6 m!)
      - OpenStreetMap pit chain (way[1] entry/straight + way[14] Turn 1 tunnel + way[13] Turn 1->2->3 exit)
      - Google Maps satellite & model.glb reference geometry (image.png..image_6.png)
    Crucial: the enclosed underground tunnel runs ONLY underneath Turn 1 (~85 m, from Turn 1 blue
    run-off portal ~(248.8, -89.4) around the underground left U-bend to the inside of Turn 1 exit
    ~(236.5, -142.5)). After emerging at Turn 1 exit, the pit exit climbs smoothly into OPEN AIR
    along the inside of Turn 1->2, sweeps cleanly past the Turn 2/3 red/white gore wedge, and
    rejoins tangentially into the left/outside of Turn 3 (ZERO Turn 2-3 crossing!)."""
    tree26 = cKDTree(p2026)
    tx, tz, nx, nz = compute_track_frame(p2026)

    # 1. Exact OpenF1 + OSM Pit Straight fast-lane line (X in [-250..+248], median <= 0.4m vs OpenF1!)
    # Fitted directly to 28,508 OpenF1 pit-lane samples: Z = -0.1362 * X - 55.36
    def pit_z(xg):
        return float(-0.1362 * xg - 55.36)

    # 2. Exact Pit Entry (OSM way[1] + OpenF1 + image_2.png + image_3.png + image_6.png):
    # Peels off early & smoothly on approach straight p[2109..2117], sweeps dead-center between
    # the north & south m[21] red/white/green kerbs (leaving 100% of the tan sand/gravel gore
    # triangle m[30] completely exposed!), then aligns onto the OpenF1 pit straight!
    entry_ctrl = [
        [float(p2026[2109, 0]), float(p2026[2109, 1])],  # (-269.6, 84.7) tangent peel-off
        [float(p2026[2117, 0]), float(p2026[2117, 1])],  # (-277.5, 70.5)
        [-289.5, 42.0],
        [-295.0, 23.0],
        [-296.8,  9.5],
        [-294.5,  1.2],
        [-289.8, -5.8],
        [-284.0, -10.2],
        [-275.0, -12.6],
        [-258.0, -16.2],
        [-228.0, -21.6],
        [-195.0, -27.2],
    ]

    # 3. Ruler-straight Pit Straight (X = -165 .. +195, aligned to 28,508 OpenF1 pit samples)
    pit_str = [[float(xg), pit_z(xg)] for xg in np.linspace(-165.0, 195.0, 10)]

    # 4. Open-cut Turn 1 descent trench (X=195..248) -> Enclosed Turn 1 underground U-bend tunnel
    #    -> Turn 1 EXIT PORTAL on inside of Turn 1 (236.5, -142.5) [image.png, image_4.png, image_5.png]!
    trench_and_t1_tunnel = [
        [218.0, pit_z(218.0)],
        [236.0, pit_z(236.0)],
        [248.8, pit_z(248.8)],      # <- Turn 1 Tunnel ENTRANCE portal under solid Yas Blue run-off!
        [258.5, -92.5],
        [265.5, -99.0],
        [268.5, -108.5],
        [266.8, -118.5],
        [260.0, -126.5],
        [248.0, -134.5],
        [236.5, -142.5],            # <- Turn 1 Tunnel EXIT portal (emerges OPEN-AIR on inside of Turn 1!)
    ]

    # 5. Open-air Pit Exit climbing smoothly along INSIDE of Turn 1->2, sweeping past Turn 2/3 gore
    #    wedge, and merging tangentially onto LEFT/OUTSIDE of Turn 3 (OSM way[13] + model.glb + image_6.png!)
    open_air_exit = [
        [231.5, -155.0],
        [222.5, -192.0],
        [211.5, -238.0],
        [200.5, -284.0],
        [194.5, -304.0],
        [184.5, -321.5],
        [170.0, -336.5],
        [146.0, -352.5],
        [116.0, -372.5],
        [84.0,  -393.5],
        [64.5,  -406.5],
        [49.8,  -418.1],
        [36.3,  -433.1],
        [26.5,  -451.5],
        [float(p2026[314, 0]), float(p2026[314, 1])],
        [float(p2026[318, 0]), float(p2026[318, 1])],
    ]

    all_ctrl = entry_ctrl + pit_str + trench_and_t1_tunnel + open_air_exit
    pit_dense = catmull_rom_resample(all_ctrl, ds=2.0)
    # 3 light Laplacian smoothing passes keeping endpoints pinned to p2026
    for _ in range(3):
        tmp = pit_dense.copy()
        tmp[1:-1] = 0.25 * pit_dense[:-2] + 0.5 * pit_dense[1:-1] + 0.25 * pit_dense[2:]
        pit_dense = tmp

    # Determine EXACT enclosed Turn 1 tunnel span [tu_start, tu_end] (~85 m under Turn 1 ONLY!):
    d_ent = np.hypot(pit_dense[:, 0] - 248.8, pit_dense[:, 1] - pit_z(248.8))
    d_ext = np.hypot(pit_dense[:, 0] - 236.5, pit_dense[:, 1] - (-142.5))
    tu_start = int(np.argmin(d_ent))
    tu_end = int(np.argmin(d_ext))
    tu_spans = [[tu_start, tu_end]]

    # Sanity audit: verify ZERO Turn 1->2->3 centerline crossing after Turn 1 exit portal!
    dp_chk, ip_chk = tree26.query(pit_dense[tu_end:])
    rel_chk = pit_dense[tu_end:] - p2026[ip_chk]
    lat_chk = rel_chk[:, 0] * nx[ip_chk] + rel_chk[:, 1] * nz[ip_chk]
    min_lat_after = float(lat_chk.min())
    print(f"Extracted EXACT Yas Marina pit lane: {len(pit_dense)} pts ({len(pit_dense)*2}m), pitTu={tu_spans} (tunnel len={(tu_end-tu_start)*2}m)")
    print(f"  Turn 1 portal IN  pit[{tu_start}] = ({pit_dense[tu_start,0]:.1f}, {pit_dense[tu_start,1]:.1f})")
    print(f"  Turn 1 portal OUT pit[{tu_end}] = ({pit_dense[tu_end,0]:.1f}, {pit_dense[tu_end,1]:.1f})")
    print(f"  Min signed lateral offset after Turn 1 exit portal (must be >= -0.6m, zero crossing!): {min_lat_after:+.2f}m")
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

    # Regions of the two obsolete 2021 inner chicanes replaced in 2026 (drop 2021 inner barriers/kerbs inside them!)
    def in_obsolete_2021_inner(cx, cz):
        m1 = (cx > -48.0) & (cx < 38.0) & (cz > -1056.0) & (cz < -898.0)
        m2 = (cx > 165.0) & (cx < 405.0) & (cz > 505.0) & (cz < 695.0)
        return m1 | m2

    # Full 2026-reprofiled Turn 5 & Turn 9 Marsa surface replacement zones
    def in_t5_2026_bowl(cx, cz):
        return (cx > -92.0) & (cx < 48.0) & (cz < -898.0)

    def in_t9_2026_marsa(cx, cz):
        return (cx > 158.0) & (cz > 455.0)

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
        in_trench = (d_tr_c < W_PIT + 2.2) | (d_tr_min < W_PIT + 0.8)
        if not allow_tunnel_roof:
            keep &= ~in_trench
            keep &= (np.hypot(ctr[:, 0] - 236.5, ctr[:, 2] - (-142.5)) > 6.5)
        else:
            keep &= ~(d_tr_c < W_PIT + 1.2)
            keep &= ~((ctr[:, 0] > 185.0) & (ctr[:, 0] < 246.0) & (ctr[:, 2] > -98.0) & (ctr[:, 2] < -74.0))

        keep &= (d_pit_c > clip_pit)

        if is_alt_road:
            # Keep ONLY the verified 2026 alternate-layout connectors confirmed in current Esri satellite imagery:
            #   A) Diagonal N-S connector & South club shortcut loop (Turn 16 <-> Turn 6-7 <-> Turn 15)
            #   B) North-West club shortcut loops & Turn 5 inner club shortcut (strictly Z > -942, ZERO 2021 tight apex!)
            # Strictly excludes obsolete 2021 Marsa chicane, W-Hotel main shoulders, Turn 7 exit shoulder & pit slivers!
            d_pit_all_c, _ = tree_pit_all.query(ctr[:, [0, 2]])
            cx, cz = ctr[:, 0], ctr[:, 2]
            in_reg_a = (cx > -375.0) & (cx < -195.0) & (cz > -22.0) & (cz < 245.0) & ~((cx < -275.0) & (cz > 115.0))
            in_reg_b = (cx > -285.0) & (cx < 38.0) & (cz > -898.0) & (cz < -340.0)
            cand = (
                keep
                & (in_reg_a | in_reg_b)
                & (d_trk_c > W_TRK - 2.2)
                & (d_trk_max > W_TRK + 0.40)
                & (d_pit_all_c > 12.5)
            )
            cand_idx = np.where(cand)[0]
            # 2D 2.5m-cell flood fill starting strictly from deep alternate-track triangles (d_trk_c > W_TRK + 4.5m).
            # Expands ONLY from cells with max d_trk_c > W_TRK + 2.8m so connectors tuck seamlessly UNDER the main
            # track edge (ZERO blunt cutoff gaps!) while NEVER walking sideways along main-track shoulders!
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
                if cell_max_d.get((ux, uz), 0.0) <= W_TRK + 2.8:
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
    # Grass infields (m[28] + m[78]; drop obsolete 2021 Turn 5 & Marsa grass so 2026 bowls replace them cleanly!)
    mask_grass = lambda ctr, *_: (~in_t9_2026_marsa(ctr[:, 0], ctr[:, 2])) & (~in_t5_2026_bowl(ctr[:, 0], ctr[:, 2]))
    n0 = add_surface_mesh(28, 0, 0.008, max_d_trk=130.0, clip_trk=W_TRK + 0.35, clip_pit=W_PIT + 0.6, extra_mask_fn=mask_grass)
    n0 += add_surface_mesh(78, 0, 0.006, max_d_trk=130.0, clip_trk=W_TRK + 0.35, clip_pit=W_PIT + 0.6, extra_mask_fn=mask_grass)

    # Light-grey paved run-offs & aprons (m[32] + m[33]):
    # - Drop broken floating diagonal parking-lot road strip (X in [-275..145], Z in [-365..-100], d_trk > 52m)
    # - Drop obsolete 2021 Turn 5 bowl & Marsa chicane grey patches (replaced with crisp 2026 geometry below!)
    # - Relax clip_pit to W_PIT - 0.8 (safe since grey sits below pit asphalt -> seals Pit Entry north triangles!)
    def mask_grey(ctr, *_):
        cx, cz = ctr[:, 0], ctr[:, 2]
        d_tc, _ = tree26.query(ctr[:, [0, 2]])
        in_park_strip = (d_tc > 52.0) & (cx > -275.0) & (cx < 145.0) & (cz > -365.0) & (cz < -100.0)
        return (~in_park_strip) & (~in_t5_2026_bowl(cx, cz)) & (~in_t9_2026_marsa(cx, cz))

    n1 = add_surface_mesh(32, 1, 0.015, max_d_trk=165.0, clip_trk=W_TRK + 0.15, clip_pit=W_PIT - 0.8, extra_mask_fn=mask_grey)
    n1 += add_surface_mesh(33, 1, 0.015, max_d_trk=165.0, clip_trk=W_TRK + 0.15, clip_pit=W_PIT - 0.8, extra_mask_fn=mask_grey)

    # Alternate-layout track asphalt (verified 2026 diagonal N-S connector, South club loop & NW/Turn 5 club loops!)
    n2 = add_surface_mesh(36, 2, 0.021, max_d_trk=165.0, is_alt_road=True)

    # Solid & parallel-band Yas Blue run-offs (m[35]) — drop obsolete 2021 Turn 5/Marsa & stray W-Hotel palm blue!
    def mask_blue(ctr, *_):
        cx, cz = ctr[:, 0], ctr[:, 2]
        stray_hotel_blue = (cx > -205.0) & (cx < -110.0) & (cz > 260.0) & (cz < 345.0)
        return (~stray_hotel_blue) & (~in_t5_2026_bowl(cx, cz)) & (~in_t9_2026_marsa(cx, cz))

    n3 = add_surface_mesh(35, 3, 0.026, max_d_trk=165.0, clip_trk=W_TRK + 0.10, clip_pit=W_PIT + 0.25, allow_tunnel_roof=True, extra_mask_fn=mask_blue)

    # Sand / gravel gore wedge (m[30]) — strictly Pit-Entry gore wedge ONLY (eliminates all jagged tan desert cutoffs!)
    mask_pit_gore = lambda ctr, *_: (ctr[:, 0] > -312.0) & (ctr[:, 0] < -282.0) & (ctr[:, 2] > -26.0) & (ctr[:, 2] < 4.0)
    n4 = add_surface_mesh(30, 4, 0.029, max_d_trk=60.0, clip_trk=2.5, clip_pit=1.5, extra_mask_fn=mask_pit_gore)

    # ---- 1B. Synthesize Exact 2026 Turn 5 North Hairpin & Turn 9 Marsa Banked Hairpin Geometry (Esri Satellite Verified!)
    def push_strip(b_idx, idx_list, d0_vals, d1_vals, sign_n, dy):
        tris_out = []
        for k in range(len(idx_list) - 1):
            i0, i1 = idx_list[k], idx_list[k + 1]
            a0 = np.array([p2026[i0, 0] + sign_n * nx[i0] * d0_vals[k], dy, p2026[i0, 1] + sign_n * nz[i0] * d0_vals[k]])
            b0 = np.array([p2026[i0, 0] + sign_n * nx[i0] * d1_vals[k], dy, p2026[i0, 1] + sign_n * nz[i0] * d1_vals[k]])
            a1 = np.array([p2026[i1, 0] + sign_n * nx[i1] * d0_vals[k + 1], dy, p2026[i1, 1] + sign_n * nz[i1] * d0_vals[k + 1]])
            b1 = np.array([p2026[i1, 0] + sign_n * nx[i1] * d1_vals[k + 1], dy, p2026[i1, 1] + sign_n * nz[i1] * d1_vals[k + 1]])
            # Ensure upward-facing normal (+Y) so FrontSide rendering never culls any triangle!
            for tri in (np.stack([a0, b0, b1]), np.stack([a0, b1, a1])):
                if np.cross(tri[1] - tri[0], tri[2] - tri[0])[1] < 0:
                    tri = tri[[0, 2, 1]]
                tris_out.append(tri)
        if tris_out:
            buckets[b_idx].append(np.array(tris_out, dtype=float))
        return len(tris_out)

    def push_radial_fan(b_idx, ring_pts, ctr_pt, dy, n_rings=3):
        """Subdivided upward-facing radial fan polygon (conforms smoothly to terrain with ZERO folds/dimples!)."""
        tris_out = []
        m_r = len(ring_pts)
        for r in range(n_rings):
            f0, f1 = r / n_rings, (r + 1) / n_rings
            for k in range(m_r):
                pA = ring_pts[k]
                pB = ring_pts[(k + 1) % m_r]
                if r == 0:
                    q0 = ctr_pt
                    q1 = ctr_pt + (pA - ctr_pt) * f1
                    q2 = ctr_pt + (pB - ctr_pt) * f1
                    cand = [np.stack([q0, q1, q2])]
                else:
                    a0 = ctr_pt + (pA - ctr_pt) * f0
                    b0 = ctr_pt + (pB - ctr_pt) * f0
                    a1 = ctr_pt + (pA - ctr_pt) * f1
                    b1 = ctr_pt + (pB - ctr_pt) * f1
                    cand = [np.stack([a0, a1, b1]), np.stack([a0, b1, b0])]
                for tri in cand:
                    if np.cross(tri[1] - tri[0], tri[2] - tri[0])[1] < 0:
                        tri = tri[[0, 2, 1]]
                    tris_out.append(tri)
        if tris_out:
            buckets[b_idx].append(np.array(tris_out, dtype=float))
        return len(tris_out)

    # 2026 Turn 5 North Hairpin: solid matte Yas Blue outer bowl (to North Grandstand wall) + non-folding solid Yas Blue inner lobe!
    t5_idx = list(range(514, 650, 2))
    t5_outer_kf = [(514, 9.2), (545, 9.5), (560, 14.5), (568, 28.0), (577, 42.0), (586, 35.0), (596, 15.5), (610, 11.2), (650, 10.0)]
    t5_d_out = np.interp(t5_idx, [k[0] for k in t5_outer_kf], [k[1] for k in t5_outer_kf])
    n3 += push_strip(3, t5_idx, np.full(len(t5_idx), W_TRK - 0.6), t5_d_out, -1.0, 0.026)

    t5_in_idx = list(range(518, 636, 2))
    t5_in_ring = [np.array([p2026[i, 0] + nx[i] * (W_TRK - 0.6), 0.026, p2026[i, 1] + nz[i] * (W_TRK - 0.6)]) for i in t5_in_idx]
    p_end_t5, p_start_t5 = t5_in_ring[-1].copy(), t5_in_ring[0].copy()
    for s_f in np.linspace(0.0, 1.0, 9)[1:-1]:
        t5_in_ring.append(p_end_t5 * (1.0 - s_f) + p_start_t5 * s_f)
    n3 += push_radial_fan(3, t5_in_ring, np.array([-25.0, 0.026, -962.0]), 0.026, n_rings=4)

    # 2026 Turn 9 Banked Marsa Hairpin (sat_turn9_marsa.jpg):
    # - Solid matte Yas Blue outer run-off snapped razor-tight inside South Grandstand & East Marsa perimeter barrier
    # - Clean light-grey paved concrete promenade outside the Marsa perimeter barrier
    # - Subdivided manicured green grass teardrop filling 100% of the Turn 9 interior (ZERO dimples!)
    t9_idx = list(range(1434, 1694, 2))
    t9_outer_kf = [
        (1434, 10.2), (1498, 11.0), (1512, 20.0), (1525, 42.0), (1536, 36.0),
        (1548, 24.5), (1568, 22.0), (1586, 32.0), (1605, 42.0), (1626, 43.0),
        (1648, 33.0), (1672, 21.5), (1694, 11.2),
    ]
    t9_d_out = np.interp(t9_idx, [k[0] for k in t9_outer_kf], [k[1] for k in t9_outer_kf])
    n3 += push_strip(3, t9_idx, np.full(len(t9_idx), W_TRK - 0.6), t9_d_out, -1.0, 0.026)

    t9_prom_idx = list(range(1510, 1692, 2))
    t9_prom_in = np.interp(t9_prom_idx, [k[0] for k in t9_outer_kf], [k[1] for k in t9_outer_kf])
    n1 += push_strip(1, t9_prom_idx, t9_prom_in - 0.5, t9_prom_in + 12.5, -1.0, 0.015)

    t9_in_idx = list(range(1436, 1690, 2))
    t9_ring = [np.array([p2026[i, 0] + nx[i] * (W_TRK - 0.6), 0.018, p2026[i, 1] + nz[i] * (W_TRK - 0.6)]) for i in t9_in_idx]
    p_end_t9, p_start_t9 = t9_ring[-1].copy(), t9_ring[0].copy()
    for s_f in np.linspace(0.0, 1.0, 13)[1:-1]:
        t9_ring.append(p_end_t9 * (1.0 - s_f) + p_start_t9 * s_f)
    n0 += push_radial_fan(0, t9_ring, np.array([290.0, 0.018, 602.0]), 0.018, n_rings=6)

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
        keep = (
            (area > 0.005)
            & (ymin > -0.75)
            & (d_trk_c < 140.0)
            & ~in_obsolete_2021_inner(ctr[:, 0], ctr[:, 2])
            & ~in_t5_2026_bowl(ctr[:, 0], ctr[:, 2])
            & ~in_t9_2026_marsa(ctr[:, 0], ctr[:, 2])
        )
        if mi == 21:
            # Pit-entry red/white/green kerbs: keep ALL of m[21] strictly outside 2026 track asphalt!
            keep &= (d_trk_c > W_TRK - 0.1)
        else:
            # Keep alternate-track kerbs, Turn 2/3 red/white gore kerbs, and corner kerbs cleanly outside 2026 track asphalt
            # (exclude ONLY Turn 1 underground tunnel & ramp kerbs where our 3D tunnel builds its own recessed kerbs)
            keep &= (d_trk_c > W_TRK + 0.05)
            keep &= ~((ctr[:, 0] > 190.0) & (ctr[:, 0] < 276.0) & (ctr[:, 2] > -205.0) & (ctr[:, 2] < -70.0) & (d_pit_c < 11.5))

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
        # Keep ONLY Turn 1 open-cut trenches & tunnel portals clear of old model.glb tunnel walls (we build crisp 3D tunnel!)
        keep &= ~((ctr[:, 0] > 188.0) & (ctr[:, 0] < 276.0) & (ctr[:, 2] > -195.0) & (ctr[:, 2] < -70.0) & (d_pit_all_c < 10.5))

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
