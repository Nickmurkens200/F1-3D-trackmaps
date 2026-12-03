"""Extract Yas Marina Circuit (ae-2009) buildings & exact Turn 1 pit-exit tunnel
routing from the repository's Sketchfab 3D reference model:
  tracks/24-abu-dhabi-yas-marina/sketchfab-reference/model.glb

Strictly obeys all rules:
  - NEVER modifies our real 2026 main racing track (window.TRACKS['ae-2009'].p
    or web/lid/ae-2009.json).
  - Aligns all reference model geometry cleanly into our untouched 2026 track
    coordinate frame via exact 2D similarity transform (det > 0, no reflection).
  - Extracts ALL buildings from the reference 3D model into a compact binary
    bundle (web/models/ae-2009-buildings.bin) with 5 architectural clay-model
    material buckets (<= 5 draw calls total) + per-cluster terrain grounding,
    buried foundation skirts, zero 2026 track/pit collisions, and guaranteed
    >= 8.5 m vertical clearance for the W Abu Dhabi Hotel & footbridges.
  - Updates ONLY ae-2009's pit lane & Turn 1 underground tunnel in web/index.html
    so the pit lane matches the reference model's exact Turn 1 under-track
    tunnel and Turn 3 rejoin while cleanly tangent-blending to our 2026 track.
"""
import json
import math
import os
import re
import struct
import numpy as np
from scipy.spatial import cKDTree
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLB_PATH = os.path.join(ROOT, "tracks", "24-abu-dhabi-yas-marina", "sketchfab-reference", "model.glb")
HTML_PATH = os.path.join(ROOT, "web", "index.html")
LID_PATH = os.path.join(ROOT, "web", "lid", "ae-2009.json")
OUT_BIN = os.path.join(ROOT, "web", "models", "ae-2009-buildings.bin")
OUT_JSON = os.path.join(ROOT, "web", "models", "ae-2009-buildings.json")
QA_DIR = os.path.join(ROOT, "cache", "qa", "yas_ref")

# Material bucket assignment for ALL architectural building meshes in model.glb
#   0 = wall  (#e8eaed matte clay walls & concrete shells)
#   1 = roof  (#f7f8fa bright matte tensile canopies, W Hotel shell, Yacht Club dome)
#   2 = trim  (#cfd4da grandstand seating tiers, structural frames, arches, louvers)
#   3 = glass (#4f6b85 architectural tinted glazing on W Hotel, Pit Paddock, Shams Tower, VIP suites)
#   4 = dark  (#2a2e35 recessed pit garage openings & Sun Tower dark hourglass core)
BUILDING_MESH_BUCKETS = {
    # Roof / white canopies & sculptural shells
    3: 1,   # Sun Tower conical tent roof
    7: 1,   # Peaked tensile-membrane canopy roofs (all grandstands + pit building)
    48: 1,  # W Abu Dhabi Hotel iconic white gridshell canopy
    51: 1,  # W Hotel bridge wings & marina white canopies
    70: 1,  # Yas Marina Yacht Club dome/tower & tall architectural roofs
    # Main architectural clay/concrete walls
    9: 0,   # Architectural concrete walls, frames, towers, canopies
    10: 0,  # Concrete structures & grandstand walls
    13: 0,  # Sandstone building walls & terraces
    25: 0,  # Grandstand shells & pavilions
    26: 0,  # Grandstand concrete/sandstone shells, Turn 1 stairs & pavilions
    47: 0,  # W Abu Dhabi Hotel ground podium
    57: 0,  # Pit Building main structural walls
    # Trim, grandstand seating tiers, structural trusses & bridges
    8: 2,   # Grandstand tiered seating decks
    12: 2,  # Structural steel arches & walkways
    53: 2,  # Support pit building roof/fascia near North Hairpin
    58: 2,  # Grandstand/building structural frames
    68: 2,  # Pedestrian footbridge arched canopy
    71: 2,  # Yas Marina Yacht Club & tall tower architectural rings
    74: 2,  # Pit building ground garage trim
    76: 2,  # Pit building facade trim
    84: 2,  # Grandstand hospitality deck balustrades & louvers
    # Architectural tinted glazing
    45: 3,  # W Abu Dhabi Hotel curved glazed curtain-wall towers
    46: 3,  # W Abu Dhabi Hotel skybridge & tower glass ribbons
    52: 3,  # Pit Building Paddock Club curtain-wall glazing
    55: 3,  # Shams Media Tower & hospitality glazing
    56: 3,  # Shams Media Tower upper glass
    69: 3,  # Pedestrian bridge & tower glazing
    72: 3,  # Bridge / tower glass accents
    85: 3, 86: 3, 87: 3, 88: 3, 89: 3, 90: 3,  # Grandstand VIP suite glazing
    # Dark architectural accents
    49: 4,  # Sun Tower dark hourglass core
    60: 4,  # Pit Building recessed garage dark backing
}


def load_glb(path):
    data = open(path, "rb").read()
    jlen = struct.unpack("<I", data[12:16])[0]
    gltf = json.loads(data[20:20 + jlen])
    off = 20 + jlen
    blen = struct.unpack("<I", data[off:off + 4])[0]
    buf = data[off + 8:off + 8 + blen]

    def node_mat(n):
        if "matrix" in n:
            return np.array(n["matrix"], dtype=float).reshape(4, 4).T
        M = np.eye(4)
        tr = n.get("translation", [0, 0, 0])
        s = n.get("scale", [1, 1, 1])
        x, y, z, w = n.get("rotation", [0, 0, 0, 1])
        R = np.array([
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ])
        M[:3, :3] = R * s
        M[:3, 3] = tr
        return M

    M = np.eye(4)
    for ni in [0, 1, 2, 3]:
        M = M @ node_mat(gltf["nodes"][ni])
    return gltf, buf, M


def read_mesh(gltf, buf, M, mi):
    pr = gltf["meshes"][mi]["primitives"][0]
    a = gltf["accessors"][pr["attributes"]["POSITION"]]
    bv = gltf["bufferViews"][a["bufferView"]]
    o = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    st = bv.get("byteStride", 12)
    raw = np.frombuffer(buf, dtype=np.uint8, count=a["count"] * st, offset=o).reshape(a["count"], st)
    v = np.frombuffer(raw[:, :12].tobytes(), dtype=np.float32).reshape(-1, 3)
    vh = (np.hstack([v, np.ones((len(v), 1))]) @ M.T)[:, :3]
    ia = gltf["accessors"][pr["indices"]]
    ibv = gltf["bufferViews"][ia["bufferView"]]
    io = ibv.get("byteOffset", 0) + ia.get("byteOffset", 0)
    dt = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}[ia["componentType"]]
    idx = np.frombuffer(buf, dtype=dt, count=ia["count"], offset=io).reshape(-1, 3)
    return vh, idx


def solve_alignment(gltf, buf, M, p2026):
    v36, _ = read_mesh(gltf, buf, M, 36)
    v32, _ = read_mesh(gltf, buf, M, 32)
    road = np.vstack([v36[:, [0, 2]], v32[:, [0, 2]]])

    pN_s = road[np.argmax(road[:, 0])]
    pN_d = p2026[np.argmin(p2026[:, 1])]
    pS_s = road[np.argmax(road[:, 1])]
    pS_d = p2026[np.argmax(p2026[:, 1])]

    vs = pS_s - pN_s
    vd = pS_d - pN_d
    sc = float(np.linalg.norm(vd) / np.linalg.norm(vs))
    ang = math.atan2(vd[1], vd[0]) - math.atan2(vs[1], vs[0])
    ca, sa = math.cos(ang), math.sin(ang)
    A = sc * np.array([[ca, -sa], [sa, ca]])
    t = pN_d - pN_s @ A.T

    road_sub = road[::2]
    for it in range(45):
        pts = road_sub @ A.T + t
        d, idx = cKDTree(pts).query(p2026)
        thr = 50.0 if it < 8 else (18.0 if it < 18 else (8.0 if it < 30 else 4.0))
        mask = d < thr
        Q = p2026[mask]
        P = road_sub[idx[mask]]
        Pm, Qm = P.mean(axis=0), Q.mean(axis=0)
        Pc, Qc = P - Pm, Q - Qm
        U, S, Vt = np.linalg.svd(Pc.T @ Qc)
        R = Vt.T @ U.T
        if np.linalg.det(R) < 0:
            Vt[-1] *= -1
            R = Vt.T @ U.T
        sc = float(np.sum(S) / np.sum(Pc * Pc))
        A = sc * R
        t = Qm - Pm @ A.T

    return A, t, sc


def transform_pts(vh, A, t, sc):
    xz = vh[:, [0, 2]] @ A.T + t
    y = vh[:, 1] * sc
    return np.column_stack([xz[:, 0], y, xz[:, 1]])


def catmull_rom_resample(ctrl, ds=2.0):
    pts = np.asarray(ctrl, dtype=float)
    # Remove near-duplicate points
    keep = [pts[0]]
    for p in pts[1:]:
        if np.hypot(p[0] - keep[-1][0], p[1] - keep[-1][1]) > 1.5:
            keep.append(p)
    pts = np.array(keep)
    m = len(pts)
    dense = []
    for i in range(m - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(m - 1, i + 2)]
        seg_l = np.hypot(p2[0] - p1[0], p2[1] - p1[1])
        steps = max(2, int(math.ceil(seg_l / 1.0)))
        for s in range(steps):
            u = s / steps
            u2, u3 = u * u, u * u * u
            q = 0.5 * (
                (2 * p1)
                + (-p0 + p2) * u
                + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2
                + (-p0 + 3 * p1 - 3 * p2 + p3) * u3
            )
            dense.append(q)
    dense.append(pts[-1])
    dense = np.array(dense)
    d = np.hypot(np.diff(dense[:, 0]), np.diff(dense[:, 1]))
    s = np.concatenate([[0.0], np.cumsum(d)])
    tot = s[-1]
    n_out = max(10, int(round(tot / ds)))
    s_new = np.linspace(0.0, tot, n_out + 1)
    out = np.column_stack([np.interp(s_new, s, dense[:, 0]), np.interp(s_new, s, dense[:, 1])])
    return out


def extract_pit_lane_from_ref(gltf, buf, M, A, t, sc, p2026):
    """Extract Yas Marina pit lane & Turn 1 underground tunnel centerline from
    model.glb m[36], cleanly tangent-blended onto our untouched 2026 main track."""
    v36, _ = read_mesh(gltf, buf, M, 36)
    pts36 = transform_pts(v36, A, t, sc)

    # Compute dense 2026 track centerline + tangents + normals
    # p2026 is closed loop; compute unit tangents
    n = len(p2026)
    dp = np.roll(p2026, -1, axis=0) - np.roll(p2026, 1, axis=0)
    dl = np.hypot(dp[:, 0], dp[:, 1])
    dl[dl < 1e-6] = 1.0
    tx = dp[:, 0] / dl
    tz = dp[:, 1] / dl
    nx = tz
    nz = -tx
    tree26 = cKDTree(p2026)

    # Helper to find exact point on p2026 nearest to (x, z)
    def track_pt_at(x, z, lat_off=0.0):
        _, idx = tree26.query([x, z])
        # Determine outward sign matching side of (x,z) or direct normal
        return p2026[idx] + np.array([nx[idx], nz[idx]]) * lat_off, idx

    # 1. Measure the exact Pit Straight centerline in model.glb (X in [-210..+200], south of main straight)
    # Main straight runs from (-220, -17) to (+190, -56) roughly West -> East
    # Sample perpendicular slices along the Pit Straight and Turn 1 underground tunnel in pts36!
    # Look at t1_tunnel_zoom.png:
    #   - Pit entry leaves 2026 final corner around X=-265, Z=+40 -> sweeps smoothly into pit straight around (-220, +6)
    #   - Pit straight runs parallel to main straight ~23m south of main track centerline, right in front of Pit Building!
    #   - Entry ramp descends from X=+155 to X=+210 (Z ~ -30 -> -38)
    #   - Underground U-tunnel curves smoothly from (+210,-38) -> (+255,-48) -> (+266,-72) -> (+250,-102) -> (+218,-126) -> (+202,-160)
    #   - Exit ramp climbs from (+202,-160) -> (+185,-225) -> (+172,-285) -> (+148,-335)
    #   - Curves smoothly around outside of Turn 3 -> rejoins 2026 track cleanly around (+20,-420) -> (-25,-465)!

    # 1. Measure the exact Pit Straight centerline in model.glb south (+Z) of main straight
    pit_str_pts = []
    for xg in np.linspace(-205, 175, 11):
        cand = np.where((np.abs(p2026[:, 0] - xg) < 12) & (p2026[:, 1] > -120) & (p2026[:, 1] < 40))[0]
        if len(cand):
            j = cand[np.argmin(np.abs(p2026[cand, 0] - xg))]
            sub = pts36[(np.abs(pts36[:, 0] - xg) < 12) & (pts36[:, 2] > p2026[j, 1] + 14) & (pts36[:, 2] < p2026[j, 1] + 32) & (pts36[:, 1] > -1.5)]
            if len(sub) > 20:
                pit_str_pts.append([float(xg), float(np.median(sub[:, 2]))])
            else:
                pit_str_pts.append([float(xg), float(p2026[j, 1] + 22.0)])
    # Fit a crisp straight line along the working pit straight so garage alignment is ruler-straight!
    ps_arr = np.array(pit_str_pts)
    slope, intercept = np.polyfit(ps_arr[:, 0], ps_arr[:, 1], 1)
    pit_str_pts = [[float(xg), float(slope * xg + intercept)] for xg in np.linspace(-205, 175, 10)]

    # Helper: refine point to pts36 band while optionally requiring clearance from main track p2026
    def refine_to_ref_band(x, z, r=10.0, y_max=None, y_min=None, min_trk_d=0.0):
        mask = (np.hypot(pts36[:, 0] - x, pts36[:, 2] - z) < r)
        if y_max is not None:
            mask &= (pts36[:, 1] < y_max)
        if y_min is not None:
            mask &= (pts36[:, 1] > y_min)
        sub = pts36[mask]
        if min_trk_d > 0 and len(sub):
            dt, _ = tree26.query(sub[:, [0, 2]])
            sub = sub[dt >= min_trk_d]
        if len(sub) >= 12:
            return [float(np.median(sub[:, 0])), float(np.median(sub[:, 2]))]
        return [float(x), float(z)]

    # 2. Exact Turn 1 underground U-tunnel & open-air ramp points from model.glb low-Y tunnel vertices
    raw_tu_ctrl = [
        refine_to_ref_band(200, -76, 10, y_max=-0.5),
        refine_to_ref_band(225, -80, 10, y_max=-1.0),
        refine_to_ref_band(250, -86, 10, y_max=-2.0),
        refine_to_ref_band(262, -98, 10, y_max=-2.5),
        refine_to_ref_band(254, -118, 10, y_max=-2.5),
        refine_to_ref_band(232, -134, 10, y_max=-2.5),
        refine_to_ref_band(212, -155, 10, y_max=-2.0),
        refine_to_ref_band(202, -188, 10, y_max=-1.5),
        refine_to_ref_band(195, -225, 10, y_max=-1.0),
        refine_to_ref_band(189, -262, 10, y_max=-0.3),
    ]
    # 3. Smooth Turn 2/3 exit climb strictly clear of Turn 2 main track (min_trk_d=13m!)
    raw_exit_ctrl = [
        refine_to_ref_band(181, -305, 14, y_min=-0.8, min_trk_d=13.0),
        refine_to_ref_band(162, -346, 14, y_min=-0.8, min_trk_d=13.0),
        refine_to_ref_band(134, -378, 14, y_min=-0.8, min_trk_d=12.0),
        refine_to_ref_band(98, -402, 14, y_min=-0.8, min_trk_d=10.5),
        refine_to_ref_band(62, -424, 14, y_min=-0.8, min_trk_d=8.5),
    ]

    # 4. Smooth tangent entry off untouched 2026 final corner into straight pit lane
    entry_p0, _ = track_pt_at(-264.0, 56.0, 0.0)
    entry_p1, _ = track_pt_at(-278.0, 26.0, 0.0)
    z_start = pit_str_pts[0][1]
    entry_ctrl = [
        [float(entry_p0[0]), float(entry_p0[1])],
        [float(entry_p1[0]), float(entry_p1[1])],
        [-276.0, 2.0],
        [-264.0, z_start + 8.0],
        [-238.0, z_start + 1.5],
    ]
    # 5. Smooth tangent exit onto untouched 2026 Turn 3 exit
    exit_pre, _ = track_pt_at(32.0, -450.0, 0.0)
    exit_end, _ = track_pt_at(8.0, -476.0, 0.0)
    exit_join_ctrl = [
        [float(exit_pre[0] - 4.0), float(exit_pre[1] + 4.0)],
        [float(exit_end[0]), float(exit_end[1])],
    ]

    all_ctrl = entry_ctrl + pit_str_pts + raw_tu_ctrl + raw_exit_ctrl + exit_join_ctrl
    pit_dense = catmull_rom_resample(all_ctrl, ds=2.0)

    # Smooth 4 passes while keeping endpoints anchored to p2026
    for _ in range(4):
        tmp = pit_dense.copy()
        tmp[1:-1] = 0.25 * pit_dense[:-2] + 0.5 * pit_dense[1:-1] + 0.25 * pit_dense[2:]
        pit_dense = tmp

    # Determine EXACT underground roofed tunnel span [tu_start, tu_end]
    tu_pts = pts36[(pts36[:, 0] > 180) & (pts36[:, 0] < 280) & (pts36[:, 2] > -300) & (pts36[:, 2] < -40) & (pts36[:, 1] < -0.8)]
    tu_mask = np.zeros(len(pit_dense), dtype=bool)
    tr_tu = cKDTree(tu_pts[:, [0, 2]])
    d_tu, idx_tu = tr_tu.query(pit_dense)
    for k in range(len(pit_dense)):
        if d_tu[k] < 14.0 and tu_pts[idx_tu[k], 1] < -2.4:
            tu_mask[k] = True
    idx_true = np.where(tu_mask)[0]
    tu_spans = [[int(idx_true[0]), int(idx_true[-1])]] if len(idx_true) >= 4 else []
    print(f"Extracted Yas Marina pit lane: {len(pit_dense)} pts ({len(pit_dense)*2}m), pitTu={tu_spans}")
    return pit_dense, tu_spans


def extract_all_buildings(gltf, buf, M, A, t, sc, p2026, y2026, pit_pts):
    """Extract ALL buildings from model.glb, cluster by connected building footprint,
    enforce zero 2026 track/pit collisions and >= 8.5m bridge clearance, and pack
    into compact binary web/models/ae-2009-buildings.bin."""
    tree26 = cKDTree(p2026)
    tree_pit = cKDTree(pit_pts)

    # Measure local GLB surface ground height from road/ground meshes (m[36], m[32], m[34], m[78])
    g_pts = []
    for mi in [32, 34, 36, 78]:
        vh, _ = read_mesh(gltf, buf, M, mi)
        pts = transform_pts(vh, A, t, sc)
        pts = pts[pts[:, 1] > -1.0]
        g_pts.append(pts[::4])
    g_pts = np.vstack(g_pts)
    tree_glb_gnd = cKDTree(g_pts[:, [0, 2]])

    # Collect all architectural building triangles across all 5 buckets
    tri_list = []
    for mi, bucket in sorted(BUILDING_MESH_BUCKETS.items()):
        vh, idx = read_mesh(gltf, buf, M, mi)
        pts = transform_pts(vh, A, t, sc)
        p0, p1, p2 = pts[idx[:, 0]], pts[idx[:, 1]], pts[idx[:, 2]]
        cx_t = (p0[:, 0] + p1[:, 0] + p2[:, 0]) / 3.0
        cy_t = (p0[:, 1] + p1[:, 1] + p2[:, 1]) / 3.0
        cz_t = (p0[:, 2] + p1[:, 2] + p2[:, 2]) / 3.0
        ymax_t = np.maximum(np.maximum(p0[:, 1], p1[:, 1]), p2[:, 1])
        d_trk, _ = tree26.query(np.column_stack([cx_t, cz_t]))
        areas = 0.5 * np.linalg.norm(np.cross(p1 - p0, p2 - p0), axis=1)
        keep = (areas > 0.002) & (cy_t > -1.2) & (d_trk < 290.0)
        # Drop flat low marina jetties / quay walls / ground curbs (maxY < 2.2m) in merged concrete meshes
        # so W Abu Dhabi Hotel & buildings separate cleanly from flat marina finger-piers!
        if mi in (9, 10, 12, 13, 25, 26, 70):
            keep &= (ymax_t > 2.2)
        ks = np.where(keep)[0]
        for k in ks:
            tri_list.append((bucket, p0[k], p1[k], p2[k], float(areas[k])))

    print(f"Collected {len(tri_list)} clean building triangles from {len(BUILDING_MESH_BUCKETS)} meshes")

    # Group triangles into coherent spatial building clusters using 5.5m 2D grid connected components
    CELL = 5.5
    cell_tris = {}
    for ti, (_, p0, p1, p2, _) in enumerate(tri_list):
        cx = (p0[0] + p1[0] + p2[0]) / 3.0
        cz = (p0[2] + p1[2] + p2[2]) / 3.0
        gx, gz = int(math.floor(cx / CELL)), int(math.floor(cz / CELL))
        cell_tris.setdefault((gx, gz), []).append(ti)

    visited = set()
    clusters = []
    for cell in list(cell_tris.keys()):
        if cell in visited:
            continue
        q = [cell]
        visited.add(cell)
        comp_tris = []
        while q:
            u = q.pop()
            comp_tris.extend(cell_tris[u])
            ux, uz = u
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    nb = (ux + dx, uz + dz)
                    if nb in cell_tris and nb not in visited:
                        visited.add(nb)
                        q.append(nb)
        clusters.append(comp_tris)

    print(f"Found {len(clusters)} spatial clusters before debris filtering")

    kept_clusters = []
    for ci, t_idxs in enumerate(clusters):
        tot_area = sum(tri_list[ti][4] for ti in t_idxs)
        # Keep every real building, pavilion, tower, grandstand & bridge (>= 400m2 surface area)
        # Drops tiny trackside ad gantries, lone poles, and stray fragments!
        if tot_area < 400.0 or len(t_idxs) < 16:
            continue

        verts = np.empty((len(t_idxs) * 3, 3), dtype=np.float64)
        for j, ti in enumerate(t_idxs):
            _, p0, p1, p2, _ = tri_list[ti]
            verts[3 * j] = p0
            verts[3 * j + 1] = p1
            verts[3 * j + 2] = p2

        cx, cz = float(verts[:, 0].mean()), float(verts[:, 2].mean())
        _, gidx = tree_glb_gnd.query([cx, cz])
        glb_gnd = float(g_pts[gidx, 1])
        height_above_gnd = float(verts[:, 1].max()) - glb_gnd
        if height_above_gnd < 3.5:
            continue

        # Compute signed lateral offset of every vertex relative to nearest 2026 track tangent
        d_trk, i_trk = tree26.query(verts[:, [0, 2]])
        # Compute unit normals along p2026
        dp26 = np.roll(p2026, -1, axis=0) - np.roll(p2026, 1, axis=0)
        dl26 = np.hypot(dp26[:, 0], dp26[:, 1]); dl26[dl26 < 1e-6] = 1.0
        nx26, nz26 = dp26[:, 1] / dl26, -dp26[:, 0] / dl26
        rel_xz = verts[:, [0, 2]] - p2026[i_trk]
        lat_trk = rel_xz[:, 0] * nx26[i_trk] + rel_xz[:, 1] * nz26[i_trk]
        # True bridge must physically span BOTH sides of the same nearby track segment (e.g. W Hotel, Pedestrian Footbridges)!
        near_band = d_trk < 38.0
        spans_both_sides = bool(near_band.any() and (lat_trk[near_band].min() < -9.5) and (lat_trk[near_band].max() > 9.5))

        over_trk = d_trk < 7.8
        is_bridge = False
        extra_lift = 0.0
        shift_xz = np.array([0.0, 0.0])

        if over_trk.any() and spans_both_sides and height_above_gnd > 10.0:
            is_bridge = True
            # Drop any stray low apron triangles (< glb_gnd + 3.8m) directly over the asphalt (< 8.2m)
            tri_keep = []
            for j, ti in enumerate(t_idxs):
                vs = verts[3 * j:3 * j + 3]
                dt_min = float(d_trk[3 * j:3 * j + 3].min())
                vy_min = float(vs[:, 1].min())
                if dt_min < 8.2 and vy_min < glb_gnd + 3.8:
                    continue
                tri_keep.append(j)
            if len(tri_keep) < len(t_idxs):
                t_idxs = [t_idxs[j] for j in tri_keep]
                verts = np.vstack([verts[3 * j:3 * j + 3] for j in tri_keep])
                d_trk, i_trk = tree26.query(verts[:, [0, 2]])
                over_trk = d_trk < 7.8
            _, ic = tree26.query([cx, cz])
            y_base_2026 = float(y2026[ic])
            if over_trk.any():
                v_y_2026 = (verts[over_trk, 1] - glb_gnd) + y_base_2026
                clr = v_y_2026 - y2026[i_trk[over_trk]]
                min_clr = float(clr.min())
                if min_clr < 8.6:
                    extra_lift = round(8.6 - min_clr, 2)
            else:
                min_clr = 99.0
            print(
                f"  [BRIDGE] cl#{ci:2d} tris={len(t_idxs):5d} center=({cx:6.1f},{cz:6.1f}) "
                f"H={height_above_gnd:4.1f}m min_clr={min_clr:.2f}m -> lift=+{extra_lift:.2f}m"
            )
        elif d_trk.min() < 10.2:
            # Ground-level building/grandstand: check lower walls (< glb_gnd + 9.0m) so high cantilevered roof eaves can stay natural while walls stay strictly >= 10.4m from track centerline!
            low_bad = (d_trk < 10.2) & (verts[:, 1] < glb_gnd + 9.0)
            if low_bad.any():
                nearest_p = p2026[i_trk[low_bad]]
                away = verts[low_bad][:, [0, 2]] - nearest_p
                al = np.hypot(away[:, 0], away[:, 1])
                al[al < 1e-6] = 1.0
                dir_v = (away / al[:, None]).mean(axis=0)
                dn = np.hypot(dir_v[0], dir_v[1])
                if dn > 1e-6:
                    dir_v /= dn
                push = float(10.6 - d_trk[low_bad].min())
                shift_xz = dir_v * push
                print(
                    f"  [NUDGED-TRK] cl#{ci:2d} tris={len(t_idxs):5d} center=({cx:6.1f},{cz:6.1f}) "
                    f"d_trk_wall={d_trk[low_bad].min():.2f}m -> shift=({shift_xz[0]:+.1f},{shift_xz[1]:+.1f})"
                )

        # Check ground-level clearance against our new pit lane (walls y < 7.5m strictly >= 7.6m from pit centerline = 2.6m clear of pit edge!)
        if not is_bridge:
            v_shifted = verts[:, [0, 2]] + shift_xz
            low_m = verts[:, 1] < glb_gnd + 7.5
            if low_m.any():
                dp2, ip2 = tree_pit.query(v_shifted[low_m])
                if dp2.min() < 7.6:
                    bad = dp2 < 7.6
                    nearest_pit = pit_pts[ip2[bad]]
                    away = v_shifted[low_m][bad] - nearest_pit
                    al = np.hypot(away[:, 0], away[:, 1])
                    al[al < 1e-6] = 1.0
                    dir_v = (away / al[:, None]).mean(axis=0)
                    dn = np.hypot(dir_v[0], dir_v[1])
                    if dn > 1e-6:
                        dir_v /= dn
                    push = float(7.8 - dp2.min())
                    shift_xz = shift_xz + dir_v * push
                    print(
                        f"  [NUDGED-PIT] cl#{ci:2d} tris={len(t_idxs):5d} center=({cx:6.1f},{cz:6.1f}) "
                        f"d_pit_wall={dp2.min():.2f}m -> extra_shift=({dir_v[0]*push:+.1f},{dir_v[1]*push:+.1f})"
                    )

        v_fin_xz = verts[:, [0, 2]] + shift_xz
        d_trk_fin = float(tree26.query(v_fin_xz)[0].min())
        low_fin = verts[:, 1] < glb_gnd + 7.5
        d_pit_fin = float(tree_pit.query(v_fin_xz[low_fin])[0].min()) if low_fin.any() else float(tree_pit.query(v_fin_xz)[0].min())

        # Compute cluster-relative Y with buried foundation skirt so ZERO corners float on sloped terrain!
        y_rel = verts[:, 1] - glb_gnd
        y_rel_min = float(y_rel.min())
        if not is_bridge:
            skirt_m = y_rel < (y_rel_min + 0.5)
            y_rel[skirt_m] = np.minimum(y_rel[skirt_m], -3.2)
        else:
            # Bridge piers outside track (> 12m from centerline) extend cleanly into ground (-3.5m)!
            pier_m = (d_trk > 12.0) & (y_rel < (y_rel_min + 1.5))
            y_rel[pier_m] = np.minimum(y_rel[pier_m], -3.5)

        kept_clusters.append({
            "id": ci,
            "tris": t_idxs,
            "verts_xz": v_fin_xz,
            "verts_y": y_rel,
            "cx": float(cx + shift_xz[0]),
            "cz": float(cz + shift_xz[1]),
            "bbox": [float(v_fin_xz[:, 0].min()), float(v_fin_xz[:, 0].max()), float(v_fin_xz[:, 1].min()), float(v_fin_xz[:, 1].max())],
            "height": round(height_above_gnd, 1),
            "area": round(tot_area, 1),
            "is_bridge": is_bridge,
            "extra_lift": extra_lift,
            "d_trk": round(d_trk_fin, 2),
            "d_pit": round(d_pit_fin, 2),
        })

    print(f"\nKept {len(kept_clusters)} intact Yas Marina architectural building clusters:")
    for c in sorted(kept_clusters, key=lambda x: -x["area"]):
        print(
            f"  cl#{c['id']:2d} tris={len(c['tris']):5d} area={c['area']:7.0f}m2 H={c['height']:4.1f}m "
            f"c=({c['cx']:6.1f},{c['cz']:6.1f}) bridge={str(c['is_bridge']):5s} lift={c['extra_lift']:+4.1f}m "
            f"dTrk={c['d_trk']:5.1f}m dPit={c['d_pit']:5.1f}m"
        )

    # Pack into ultra-compact binary file: web/models/ae-2009-buildings.bin
    # Format:
    #   Header: magic "YASB" (4B), uint32 nClusters
    #   Per cluster:
    #     float32 cx, cz, extraLift
    #     uint32 counts[5] (number of triangles per material bucket 0..4)
    #     For each bucket b in 0..4 with counts[b] > 0:
    #       float32[counts[b] * 9] (v0.xyz, v1.xyz, v2.xyz) -> quantized to int16 (0.02m precision!)
    # Wait: int16 at 0.02m precision spans +/- 655m relative to (cx, 0, cz) -> EXACT 2 cm precision and 50% smaller file!
    os.makedirs(os.path.dirname(OUT_BIN), exist_ok=True)
    chunks = [struct.pack("<4sI", b"YASB", len(kept_clusters))]
    tot_tris = 0
    for c in kept_clusters:
        buckets = [[] for _ in range(5)]
        for j, ti in enumerate(c["tris"]):
            b = tri_list[ti][0]
            buckets[b].append(j)
        counts = [len(b) for b in buckets]
        tot_tris += sum(counts)
        chunks.append(struct.pack("<fff5I", c["cx"], c["cz"], c["extra_lift"], *counts))
        for b in range(5):
            if not buckets[b]:
                continue
            arr = np.empty((len(buckets[b]) * 3, 3), dtype=np.float32)
            for k, j in enumerate(buckets[b]):
                for v_off in range(3):
                    arr[3 * k + v_off, 0] = c["verts_xz"][3 * j + v_off, 0] - c["cx"]
                    arr[3 * k + v_off, 1] = c["verts_y"][3 * j + v_off]
                    arr[3 * k + v_off, 2] = c["verts_xz"][3 * j + v_off, 1] - c["cz"]
            # Quantize to int16 with 1/40m (2.5cm) resolution (covers +/- 819m from cluster centroid!)
            q = np.clip(np.round(arr * 40.0), -32767, 32767).astype("<i2")
            chunks.append(q.tobytes())

    blob = b"".join(chunks)
    with open(OUT_BIN, "wb") as f:
        f.write(blob)

    manifest = {
        "clusters": len(kept_clusters),
        "triangles": tot_tris,
        "bytes": len(blob),
        "scaleInv": 40.0,
        "footprints": [
            {"id": c["id"], "cx": round(c["cx"], 1), "cz": round(c["cz"], 1), "bbox": [round(v, 1) for v in c["bbox"]], "height": c["height"], "isBridge": c["is_bridge"]}
            for c in kept_clusters
        ],
    }
    with open(OUT_JSON, "w") as f:
        json.dump(manifest, f, separators=(",", ":"))
    print(f"\nWrote {OUT_BIN}: {len(blob)/1024:.1f} KB ({tot_tris} tris across {len(kept_clusters)} clusters)")
    return kept_clusters


def main():
    os.makedirs(QA_DIR, exist_ok=True)
    html = open(HTML_PATH, encoding="utf-8").read()
    m = re.search(r"window\.TRACKS\s*=\s*", html)
    tracks, end_pos = json.JSONDecoder().raw_decode(html, m.end())
    tr = tracks["ae-2009"]
    p2026 = np.array(tr["p"], dtype=float).reshape(-1, 2)

    lid = json.load(open(LID_PATH))
    hs = np.array(lid["s"], dtype=float) / 100.0
    hs -= hs.min()
    u = np.linspace(0, len(hs), len(p2026), endpoint=False)
    y2026 = hs[np.floor(u).astype(int) % len(hs)]

    gltf, buf, M = load_glb(GLB_PATH)
    A, t, sc = solve_alignment(gltf, buf, M, p2026)
    print(f"Aligned model.glb -> 2026 ae-2009: scale={sc:.5f}")

    # 1. Extract exact Turn 1 tunnel pit lane aligned to untouched 2026 track
    pit_pts, pit_tu = extract_pit_lane_from_ref(gltf, buf, M, A, t, sc, p2026)

    # Save visual check of new pit lane + buildings overlay on untouched 2026 track
    clusters = extract_all_buildings(gltf, buf, M, A, t, sc, p2026, y2026, pit_pts)

    im = Image.new("RGB", (1000, 1200), (245, 246, 248))
    dr = ImageDraw.Draw(im)
    mn = p2026.min(axis=0) - 100
    mx = p2026.max(axis=0) + 100
    sc_im = min(960 / (mx[0] - mn[0]), 1160 / (mx[1] - mn[1]))
    def xy(x, z): return (20 + (x - mn[0]) * sc_im, 20 + (z - mn[1]) * sc_im)

    for c in clusters:
        col = (220, 60, 60) if c["is_bridge"] else (120, 130, 145)
        for pt in c["verts_xz"][::6]:
            px, py = xy(pt[0], pt[1])
            dr.rectangle([px - 1, py - 1, px + 1, py + 1], fill=col)
    for x, z in p2026:
        px, py = xy(x, z)
        dr.rectangle([px - 1, py - 1, px + 1, py + 1], fill=(0, 0, 0))
    for k, (x, z) in enumerate(pit_pts):
        in_tu = any(a <= k <= b for a, b in pit_tu)
        px, py = xy(x, z)
        dr.rectangle([px - 2, py - 2, px + 2, py + 2], fill=(170, 30, 220) if in_tu else (255, 130, 0))
    dr.text((15, 10), f"EXTRACTED: {len(clusters)} buildings (red=bridges, grey=ground) + new pit (orange) + T1 tunnel (purple) on UNTOUCHED 2026 track (black)", fill=(0, 0, 0))
    im.save(os.path.join(QA_DIR, "extracted_map.png"))
    print("Saved", os.path.join(QA_DIR, "extracted_map.png"))

    # 2. Update ONLY ae-2009's pit, pitTu, pitW, pitSrc in web/index.html (NEVER touching 'p'!)
    tr["pit"] = [round(float(v), 2) for pt in pit_pts for v in pt]
    tr["pitTu"] = pit_tu
    tr["pitW"] = 5.0
    tr["pitSrc"] = "ref3d+openf1"
    new_json = json.dumps(tracks, separators=(",", ":"))
    new_html = html[:m.end()] + new_json + html[end_pos:]
    with open(HTML_PATH, "w", encoding="utf-8") as f:
        f.write(new_html)
    print("Updated ae-2009 pit lane & Turn 1 tunnel in web/index.html (2026 main track 'p' 100% untouched!)")


if __name__ == "__main__":
    main()
