mod config; mod fetch; mod geo; mod glb; mod mesh; mod osm; mod scene;
use anyhow::{Context, Result};
use config::Config;
use geo::*;
use glb::Layer;
use mesh::*;
use scene::*;
use std::path::{Path, PathBuf};

/// Terrain: 100 m chunks, fine near the track, coarse elsewhere. Colours = real ground colours,
/// quantised into a small palette measured from the imagery (k-means), so it looks clean and flat.
fn terrain(cx: &Ctx, lu: &[u8], pal: &[[f32; 3]; 10]) -> (Mesh, Mesh) {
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
        // classify, then a majority filter for clean shapes
        let cls: Vec<u8> = (0..=chh).flat_map(|j| (0..=cw).map(move |i| (i, j))).map(|(i, j)| {
            let x = cx0 + (cx1 - cx0) * i as f64 / cw as f64; let n = cn0 + (cn1 - cn0) * j as f64 / chh as f64;
            scene::ground_class(cx, lu, x, n, res * 0.9) }).collect();
        let at = |i: i64, j: i64| cls[(j.clamp(0, chh as i64) as usize) * (cw + 1) + i.clamp(0, cw as i64) as usize];
        for j in 0..=chh { for i in 0..=cw {
            let x = cx0 + (cx1 - cx0) * i as f64 / cw as f64; let n = cn0 + (cn1 - cn0) * j as f64 / chh as f64;
            let mut h = cx.h(x, n) - cx.base;
            // the ground never pokes through the asphalt
            if let Some(th) = cx.track_height((x, n), 1.5) { h = h.min(th - cx.base - 0.05); }
            let (gx, gn) = cx.hf.grad(x, n);
            let mut cnt = [0u8; 10];
            for dj in -1..=1 { for di in -1..=1 { cnt[at(i as i64 + di, j as i64 + dj) as usize] += 1; } }
            let me = at(i as i64, j as i64);
            let best = (0..10).max_by_key(|k| (cnt[*k], (*k as u8 == me) as u8)).unwrap();
            let col = pal[if cnt[best] >= 5 { best } else { me as usize }];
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
    let mut cx = Ctx { cfg: &cfg, proj, osm: &osm, hf, img: &img, ext: (xa, na, xb, nb), base: 0.0, tracks: vec![], hash: Default::default(), buildings: vec![], log: vec![], ref_prof: vec![], sea: None, lu: vec![], street: false };
    // street circuit = most of the lap runs on public roads
    let road_ways = cfg.raceway_way_ids.iter().filter(|id| osm.ways.get(id).map(|w| w.tag("highway") != Some("raceway")).unwrap_or(false)).count();
    cx.street = cfg.build.street_circuit.unwrap_or(road_ways * 2 > cfg.raceway_way_ids.len().max(1));
    if let Ok(t) = std::fs::read_to_string(dir.join("sketchfab-reference/track-profile.json")) {
        if let Ok(v) = serde_json::from_str::<Vec<[f64; 3]>>(&t) { cx.ref_prof = v.iter().map(|p| ((p[0], p[1]), p[2])).collect(); }
    }
    scene::build_tracks(&mut cx, &raw);
    // export the lap centre line (local metres + scan height) for aligning reference models
    let cl: Vec<[f64; 3]> = cx.tracks.iter().filter(|t| !t.pit).flat_map(|t| t.p.iter().zip(t.h.iter()).map(|(p, h)| [p.0, p.1, *h])).collect();
    std::fs::write(dir.join("centerline.json"), serde_json::to_string(&cl)?)?;
    let dbg: Vec<serde_json::Value> = cx.tracks.iter().map(|t| serde_json::json!({"pit": t.pit, "closed": t.closed, "width": t.width,
        "pts": t.p.iter().zip(t.h.iter()).map(|(p, h)| [(p.0 * 10.0).round() / 10.0, (p.1 * 10.0).round() / 10.0, (h * 100.0).round() / 100.0]).collect::<Vec<_>>()})).collect();
    std::fs::write(dir.join("tracklines.json"), serde_json::to_string(&dbg)?)?;
    scene::stamp_tracks(&mut cx);
    let levels = scene::carve_water(&mut cx);
    // sea: level measured along the coastline (Baku is ~28 m below sea level!), then carve only
    // ground that the scans show as water, and lift low land just above the water line
    let coast: Vec<f64> = osm.ways.values().filter(|w| w.tag("natural") == Some("coastline"))
        .flat_map(|w| resample(&w.pts, 10.0)).filter(|p| cx.inside(*p)).map(|p| raw.sample(p.0, p.1)).collect();
    if coast.len() > 5 {
        let mut c = coast.clone(); c.sort_by(|a, b| a.partial_cmp(b).unwrap());
        let lvl = c[c.len() / 4];
        cx.sea = Some(lvl);
        let (nx, ny, x0, n0, res) = (cx.hf.nx, cx.hf.ny, cx.hf.x0, cx.hf.n0, cx.hf.res);
        for j in 0..ny { for i in 0..nx {
            let (x, n) = (x0 + i as f64 * res, n0 + j as f64 * res);
            let k = j * nx + i; let h = cx.hf.h[k] as f64;
            let wet = scene::classify(cx.sat(x, n, 3.0)) == scene::WATER || scene::classify(cx.sat(x, n, 12.0)) == scene::WATER || (raw.h[k] as f64) < lvl - 0.5;
            if wet && h < lvl + 4.0 && cx.track_dist((x, n)) > 8.0 { cx.hf.h[k] = (lvl - 3.0) as f32; }
            else if h < lvl + 0.4 { cx.hf.h[k] = (lvl + 0.4) as f32; }
        } }
        cx.log.push(format!("sea level {:.1} m", lvl));
    }
    cx.base = cx.hf.h.iter().cloned().fold(f32::MAX, f32::min) as f64;
    // ground: classes measured from the scans + OSM land use, painted in clean real-life colours
    let lu = scene::landuse_raster(&cx);
    cx.lu = lu.clone();
    let pal = scene::class_palette(&cfg);
    let (ground, sides) = terrain(&cx, &lu, &pal);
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
