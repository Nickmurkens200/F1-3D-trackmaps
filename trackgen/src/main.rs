mod config; mod fetch; mod geo; mod glb; mod mesh; mod osm; mod scene;
use anyhow::{Context, Result};
use config::Config;
use geo::*;
use glb::Layer;
use mesh::*;
use scene::*;
use std::path::{Path, PathBuf};

fn kmeans(samples: &[[f32; 3]], k: usize) -> Vec<[f32; 3]> {
    let mut rng = Rng::new(3);
    let mut cent: Vec<[f32; 3]> = vec![samples[(rng.f() * samples.len() as f64) as usize]];
    let d2 = |a: &[f32; 3], b: &[f32; 3]| (a[0] - b[0]).powi(2) + (a[1] - b[1]).powi(2) + (a[2] - b[2]).powi(2);
    while cent.len() < k {
        let ds: Vec<f32> = samples.iter().map(|s| cent.iter().map(|c| d2(s, c)).fold(f32::MAX, f32::min)).collect();
        let tot: f32 = ds.iter().sum();
        let mut r = rng.f() as f32 * tot; let mut pick = 0;
        for (i, d) in ds.iter().enumerate() { if r < *d { pick = i; break; } r -= d; }
        cent.push(samples[pick]);
    }
    for _ in 0..20 {
        let mut acc = vec![[0f32; 4]; k];
        for s in samples { let (bi, _) = cent.iter().enumerate().map(|(i, c)| (i, d2(s, c))).fold((0, f32::MAX), |a, b| if b.1 < a.1 { b } else { a });
            acc[bi][0] += s[0]; acc[bi][1] += s[1]; acc[bi][2] += s[2]; acc[bi][3] += 1.0; }
        for i in 0..k { if acc[i][3] > 0.0 { cent[i] = [acc[i][0] / acc[i][3], acc[i][1] / acc[i][3], acc[i][2] / acc[i][3]]; } }
    }
    cent
}
fn nearest(c: [f32; 3], cent: &[[f32; 3]]) -> usize {
    cent.iter().enumerate().map(|(i, k)| (i, (c[0] - k[0]).powi(2) + (c[1] - k[1]).powi(2) + (c[2] - k[2]).powi(2))).fold((0, f32::MAX), |a, b| if b.1 < a.1 { b } else { a }).0
}

/// Terrain: 100 m chunks, fine near the track, coarse elsewhere. Colours = real ground colours,
/// quantised into a small palette measured from the imagery (k-means), so it looks clean and flat.
fn terrain(cx: &Ctx, cent: &[[f32; 3]], pal: &[[f32; 3]]) -> (Mesh, Mesh) {
    let mut m = Mesh::default(); let mut sides = Mesh::default();
    let (x0, n0, x1, n1) = cx.ext;
    let ch = 100.0;
    let (nx, ny) = (((x1 - x0) / ch).ceil() as usize, ((n1 - n0) / ch).ceil() as usize);
    let buf = cx.cfg.build.detail_buffer;
    let soil = config::hex("#6b5440");
    for cj in 0..ny { for ci in 0..nx {
        let (cx0, cn0) = (x0 + ci as f64 * ch, n0 + cj as f64 * ch);
        let (cx1, cn1) = ((cx0 + ch).min(x1), (cn0 + ch).min(n1));
        let mid = ((cx0 + cx1) / 2.0, (cn0 + cn1) / 2.0);
        let fine = cx.track_dist(mid) < buf + ch * 0.7;
        let res = if fine { cx.cfg.build.fine_res } else { cx.cfg.build.coarse_res };
        let (cw, chh) = (((cx1 - cx0) / res).ceil().max(1.0) as usize, ((cn1 - cn0) / res).ceil().max(1.0) as usize);
        let base = m.pos.len() as u32;
        let mut edge: Vec<(V3, usize, usize)> = vec![];
        for j in 0..=chh { for i in 0..=cw {
            let x = cx0 + (cx1 - cx0) * i as f64 / cw as f64; let n = cn0 + (cn1 - cn0) * j as f64 / chh as f64;
            let h = cx.h(x, n) - cx.base;
            let (gx, gn) = cx.hf.grad(x, n);
            let col = pal[nearest(cx.sat(x, n, res * 1.2), cent)];
            let p = w(x, n, h);
            m.vert(p, norm([-gx, 1.0, gn]), lin(col));
            if i == 0 || j == 0 || i == cw || j == chh { edge.push((p, i, j)); }
        } }
        let row = (cw + 1) as u32;
        for j in 0..chh as u32 { for i in 0..cw as u32 {
            let a = base + j * row + i; let b = a + 1; let c = a + row; let d = c + 1;
            // n grows with j => world z decreases; (a, b, d) is counter-clockwise seen from above
            m.idx.extend_from_slice(&[a, b, d, a, d, c]);
        } }
        // skirts hide cracks between chunks of different resolution; on the model border they form the diorama sides
        let border = |p: &V3| (p[0] - x0).abs() < 1e-6 || (p[0] - x1).abs() < 1e-6 || (-p[2] - n0).abs() < 1e-6 || (-p[2] - n1).abs() < 1e-6;
        let mut ring: Vec<V3> = vec![];
        for i in 0..=cw { ring.push(edge.iter().find(|e| e.1 == i && e.2 == 0).unwrap().0); }
        for j in 1..=chh { ring.push(edge.iter().find(|e| e.1 == cw && e.2 == j).unwrap().0); }
        for i in (0..cw).rev() { ring.push(edge.iter().find(|e| e.1 == i && e.2 == chh).unwrap().0); }
        for j in (1..chh).rev() { ring.push(edge.iter().find(|e| e.1 == 0 && e.2 == j).unwrap().0); }
        for k in 0..ring.len() {
            let (a, b) = (ring[k], ring[(k + 1) % ring.len()]);
            if border(&a) && border(&b) && ((a[0] - b[0]).abs() < 1e-6 || (a[2] - b[2]).abs() < 1e-6) {
                let floor = -6.0;
                let out = norm(sub(mul(add(a, b), 0.5), w(mid.0, mid.1, a[1])));
                sides.quad(a, b, [b[0], floor, b[2]], [a[0], floor, a[2]], [out[0], 0.0, out[2]], soil);
            } else {
                let col = [0.3, 0.4, 0.25];
                sides.quad(a, b, add(b, [0.0, -2.0, 0.0]), add(a, [0.0, -2.0, 0.0]), [1.0, 0.0, 0.0], col);
                sides.quad(a, b, add(b, [0.0, -2.0, 0.0]), add(a, [0.0, -2.0, 0.0]), [-1.0, 0.0, 0.0], col);
            }
        }
    } }
    (m, sides)
}

fn build(dir: &Path, root: &Path) -> Result<()> {
    let cfg = Config::load(&dir.join("track.toml"))?;
    eprintln!("== {} ({})", cfg.name, dir.display());
    let cache = root.join("cache");
    let proj = Proj::new(cfg.center[0], cfg.center[1]);
    let [s, wst, n, e] = cfg.bbox;
    // OSM
    let mut files = vec![];
    fetch::osm_bbox(&cache, cfg.bbox, 0, &mut files)?;
    let mut osm = osm::load(&files, &proj)?;
    let missing: Vec<i64> = cfg.raceway_way_ids.iter().chain(cfg.pit_lane_way_ids.iter()).filter(|id| !osm.ways.contains_key(id)).copied().collect();
    if !missing.is_empty() {
        for id in &missing { if let Ok(f) = fetch::osm_way_full(&cache, *id) { files.push(f); } }
        osm = osm::load(&files, &proj)?;
    }
    eprintln!("  osm: {} ways, {} areas", osm.ways.len(), osm.areas.len());
    let dem = fetch::dem(&cache, cfg.bbox, cfg.build.dem_zoom)?;
    let img = fetch::imagery(&cache, cfg.bbox, cfg.build.imagery_zoom)?;
    let (xa, na) = proj.fwd(s, wst); let (xb, nb) = proj.fwd(n, e);
    // heightfield (3 m), smoothed
    let res = (((xb - xa) * (nb - na) / 2_500_000.0).sqrt()).max(3.0);
    let (hx, hy) = (((xb - xa) / res).ceil() as usize + 1, ((nb - na) / res).ceil() as usize + 1);
    let mut hf = Heightfield { x0: xa, n0: na, res, nx: hx, ny: hy, h: vec![0.0; hx * hy] };
    for j in 0..hy { for i in 0..hx { let (la, lo) = proj.inv(xa + i as f64 * res, na + j as f64 * res); hf.h[j * hx + i] = dem.bilinear(la, lo) * cfg.build.height_scale as f32; } }
    let r = (12.0 / res).round() as i64;
    for _ in 0..2 { // box blur
        let src = hf.h.clone();
        for j in 0..hy as i64 { for i in 0..hx as i64 {
            let mut s = 0.0; let mut c = 0.0;
            for dj in (-r..=r).step_by(((r / 3).max(1)) as usize) { for di in (-r..=r).step_by(((r / 3).max(1)) as usize) {
                let (ii, jj) = ((i + di).clamp(0, hx as i64 - 1) as usize, (j + dj).clamp(0, hy as i64 - 1) as usize); s += src[jj * hx + ii]; c += 1.0; } }
            hf.h[j as usize * hx + i as usize] = s / c;
        } }
    }
    let raw = Heightfield { x0: hf.x0, n0: hf.n0, res: hf.res, nx: hf.nx, ny: hf.ny, h: hf.h.clone() };
    let mut cx = Ctx { cfg: &cfg, proj, osm: &osm, hf, img: &img, ext: (xa, na, xb, nb), base: 0.0, tracks: vec![], hash: Default::default(), buildings: vec![], log: vec![] };
    scene::build_tracks(&mut cx, &raw);
    scene::stamp_tracks(&mut cx);
    let levels = scene::carve_water(&mut cx);
    if osm.ways.values().any(|w| w.tag("natural") == Some("coastline")) {
        // sea: push the sea floor under the water surface so it never pokes through
        for v in cx.hf.h.iter_mut() { if *v < 1.5 { *v = -3.0; } }
    }
    cx.base = cx.hf.h.iter().cloned().fold(f32::MAX, f32::min) as f64;
    // ground palette from imagery
    let mut rng = Rng::new(11);
    let samples: Vec<[f32; 3]> = (0..20000).map(|_| { let (x, n) = (rng.range(xa, xb), rng.range(na, nb)); cx.sat(x, n, 1.0) }).collect();
    let cent = kmeans(&samples, cfg.build.clusters);
    let pal: Vec<[f32; 3]> = cent.iter().map(|c| { let l = (c[0] + c[1] + c[2]) / 3.0; stylize(*c, 1.2, if l > 0.5 { 0.9 } else if l > 0.4 { 1.0 } else { 1.12 }) }).collect();
    let (ground, sides) = terrain(&cx, &cent, &pal);
    let (road, mut paint, walls) = scene::track_meshes(&mut cx);
    scene::start_line(&cx, &mut paint);
    let mut barriers = Mesh::default(); let mut bld = Mesh::default(); let mut stands = Mesh::default();
    if cfg.build.buildings { scene::buildings(&mut cx, &mut bld, &mut stands); }
    scene::barriers(&mut cx, &mut barriers);
    let mut trees = Mesh::default(); scene::trees(&mut cx, &mut trees);
    let mut water = Mesh::default(); scene::water(&cx, &mut water, &levels);
    let mut roads = Mesh::default(); if cfg.build.roads { scene::roads(&cx, &mut roads); }
    let mut park = Mesh::default(); let mut cars = Mesh::default(); scene::parking(&mut cx, &mut park, &mut cars);
    let mut lm = Mesh::default(); scene::landmarks(&cx, &mut lm);
    let mut barr = barriers; barr.append(&walls);
    let layers = vec![
        Layer { name: "Terrain".into(), mesh: ground, material: 0 }, Layer { name: "TerrainSides".into(), mesh: sides, material: 0 },
        Layer { name: "Water".into(), mesh: water, material: 1 }, Layer { name: "Roads".into(), mesh: roads, material: 0 },
        Layer { name: "Parking".into(), mesh: park, material: 0 }, Layer { name: "Track".into(), mesh: road, material: 0 },
        Layer { name: "TrackMarkings".into(), mesh: paint, material: 0 }, Layer { name: "Barriers".into(), mesh: barr, material: 0 },
        Layer { name: "Buildings".into(), mesh: bld, material: 0 }, Layer { name: "Grandstands".into(), mesh: stands, material: 0 },
        Layer { name: "Trees".into(), mesh: trees, material: 0 }, Layer { name: "Cars".into(), mesh: cars, material: 2 },
        Layer { name: "Landmarks".into(), mesh: lm, material: 0 },
    ];
    let tris: usize = layers.iter().map(|l| l.mesh.tris()).sum();
    let extras = serde_json::json!({"name": cfg.name, "grand_prix": cfg.grand_prix, "units": "metres", "up": "Y", "north": "-Z",
        "center_lat_lon": cfg.center, "bbox": cfg.bbox, "length_km": cfg.length_km, "turns": cfg.turns});
    glb::write(&dir.join("track.glb"), &layers, extras)?;
    for l in &cx.log { eprintln!("  {l}"); }
    let size = std::fs::metadata(dir.join("track.glb"))?.len();
    eprintln!("  wrote track.glb: {} triangles, {:.1} MB", tris, size as f64 / 1e6);
    let mut log = cx.log.join("\n"); log.push_str(&format!("\ntriangles: {tris}\nsize_mb: {:.1}\n", size as f64 / 1e6));
    std::fs::write(dir.join("build-log.txt"), log)?;
    // VR / desktop viewer
    let tpl = std::fs::read_to_string(root.join("viewer/template.html")).context("viewer/template.html")?;
    std::fs::write(dir.join("index.html"), tpl.replace("{{TITLE}}", &format!("{} – {}", cfg.name, cfg.grand_prix)))?;
    Ok(())
}

fn main() -> Result<()> {
    let root = PathBuf::from(std::env::var("TRACKMAPS_ROOT").unwrap_or_else(|_| ".".into()));
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut dirs: Vec<PathBuf> = vec![];
    if args.is_empty() || args[0] == "all" {
        let mut v: Vec<PathBuf> = std::fs::read_dir(root.join("tracks"))?.filter_map(|e| e.ok()).map(|e| e.path()).filter(|p| p.join("track.toml").exists()).collect();
        v.sort(); dirs = v;
    } else { for a in &args { let p = root.join("tracks").join(a); dirs.push(if p.exists() { p } else { PathBuf::from(a) }); } }
    let mut failed = vec![];
    for d in dirs { if let Err(e) = build(&d, &root) { eprintln!("FAILED {}: {e:#}", d.display()); failed.push(d); } }
    if !failed.is_empty() { anyhow::bail!("{} track(s) failed", failed.len()); }
    Ok(())
}
