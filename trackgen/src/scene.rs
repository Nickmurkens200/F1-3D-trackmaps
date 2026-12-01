//! Builds the complete stylised track scene.
use crate::config::{any_color, hex, Config};
use crate::geo::*;
use crate::mesh::*;
use crate::osm::{Area, Osm, Way};
use std::collections::{HashMap, HashSet};

pub struct Ctx<'a> {
    pub cfg: &'a Config,
    pub proj: Proj,
    pub osm: &'a Osm,
    pub hf: Heightfield,
    pub img: &'a Mosaic<[u8; 3]>,
    pub ext: (f64, f64, f64, f64), // xmin, nmin, xmax, nmax
    pub base: f64,
    pub tracks: Vec<TrackLine>,
    pub hash: HashMap<(i64, i64), Vec<(P2, f64, f64)>>, // track sample -> half width, height
    pub buildings: Vec<Vec<P2>>,
    pub log: Vec<String>,
    /// track height profile measured from the reference model: (x, n) -> height
    pub ref_prof: Vec<(P2, f64)>,
    pub sea: Option<f64>,
    pub street: bool,
    pub lu: Vec<u8>,
}

#[derive(Clone)]
pub struct TrackLine { pub p: Vec<P2>, pub h: Vec<f64>, pub bridge: Vec<bool>, pub width: f64, pub pit: bool, pub closed: bool }

const HC: f64 = 16.0;

impl<'a> Ctx<'a> {
    pub fn ll(&self, x: f64, n: f64) -> (f64, f64) { self.proj.inv(x, n) }
    pub fn mpp(&self) -> f64 { 156543.03 * self.proj.lat0.to_radians().cos() / (1u64 << self.img.z) as f64 }
    /// real-life colour from imagery, averaged over radius `r` metres
    pub fn sat(&self, x: f64, n: f64, r: f64) -> [f32; 3] {
        let (la, lo) = self.ll(x, n);
        self.img.mean(la, lo, (r / self.mpp()).round().max(0.0) as i64)
    }
    pub fn h(&self, x: f64, n: f64) -> f64 { self.hf.sample(x, n) }
    pub fn inside(&self, p: P2) -> bool { p.0 >= self.ext.0 && p.0 <= self.ext.2 && p.1 >= self.ext.1 && p.1 <= self.ext.3 }
    /// distance to the nearest track edge (negative = on the track)
    pub fn track_dist(&self, p: P2) -> f64 {
        let (ci, cj) = ((p.0 / HC).floor() as i64, (p.1 / HC).floor() as i64);
        let mut best = f64::MAX;
        for di in -4..=4 { for dj in -4..=4 {
            if let Some(v) = self.hash.get(&(ci + di, cj + dj)) { for (q, hw, _) in v { best = best.min(dist(p, *q) - hw); } }
        } }
        best
    }
    /// height of the track surface under/near `p` (lowest of overlapping pieces), if p is within `margin` of a track edge
    pub fn track_height(&self, p: P2, margin: f64) -> Option<f64> {
        let (ci, cj) = ((p.0 / HC).floor() as i64, (p.1 / HC).floor() as i64);
        let mut best: Option<(f64, f64)> = None;
        for di in -2..=2 { for dj in -2..=2 {
            if let Some(v) = self.hash.get(&(ci + di, cj + dj)) { for (q, hw, h) in v {
                let d = dist(p, *q) - hw;
                if d < margin && best.map(|b| d < b.0).unwrap_or(true) { best = Some((d, *h)); }
            } }
        } }
        best.map(|b| b.1)
    }
    fn index_tracks(&mut self) {
        self.hash.clear();
        for t in &self.tracks { for (i, q) in t.p.iter().enumerate() {
            let h = t.h.get(i).copied().unwrap_or(0.0);
            if t.bridge.get(i).copied().unwrap_or(false) { continue; }
            self.hash.entry(((q.0 / HC).floor() as i64, (q.1 / HC).floor() as i64)).or_default().push((*q, t.width / 2.0, h));
        } }
    }
}

pub fn mix(a: [f32; 3], b: [f32; 3], t: f32) -> [f32; 3] { [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t] }
pub fn scale(a: [f32; 3], s: f32) -> [f32; 3] { [(a[0] * s).min(1.0), (a[1] * s).min(1.0), (a[2] * s).min(1.0)] }
/// Satellite colours are slightly hazy/dark; this gives the clean "real colour" look.
pub fn stylize(c: [f32; 3], sat: f32, bright: f32) -> [f32; 3] {
    let l = (c[0] + c[1] + c[2]) / 3.0;
    let s = [l + (c[0] - l) * sat, l + (c[1] - l) * sat, l + (c[2] - l) * sat];
    [ (s[0] * bright).clamp(0.0, 1.0), (s[1] * bright).clamp(0.0, 1.0), (s[2] * bright).clamp(0.0, 1.0) ]
}
fn desat(c: [f32; 3], k: f32) -> [f32; 3] { stylize(c, k, 1.0) }

// ---------------------------------------------------------------- ground classes
pub const GRASS: u8 = 0; pub const LGRASS: u8 = 1; pub const FOREST: u8 = 2; pub const GRAVEL: u8 = 3; pub const SAND: u8 = 4;
pub const PAVED: u8 = 5; pub const ASPHALT: u8 = 6; pub const CONCRETE: u8 = 7; pub const WATER: u8 = 8; pub const FIELD: u8 = 9;

/// Decide what a spot of ground *is* from its measured colour. Only the class is kept, never the photo colour.
pub fn classify(c: [f32; 3]) -> u8 {
    let (r, g, b) = (c[0], c[1], c[2]);
    let lum = (r + g + b) / 3.0;
    let sat = r.max(g).max(b) - r.min(g).min(b);
    if b > g + 0.02 && b > r + 0.05 && lum < 0.5 { return WATER; }
    if b >= g - 0.01 && b > r + 0.02 && lum < 0.33 { return WATER; } // dark lake / sea water
    if g >= r * 0.98 && g >= b + 0.02 && sat > 0.035 {
        return if lum < 0.2 { FOREST } else if lum > 0.42 { LGRASS } else { GRASS };
    }
    if r > g + 0.025 && r > b + 0.1 && sat > 0.1 { return if lum > 0.5 { SAND } else { GRAVEL }; }
    if g > b + 0.03 && r > b + 0.03 { return LGRASS; } // dry / yellowish grass
    if lum > 0.66 { CONCRETE } else if lum > 0.36 { PAVED } else if lum < 0.16 && g >= r { FOREST } else { ASPHALT }
}

/// The clean, realistic colour of each class (track-specific where researched).
pub fn class_palette(cfg: &Config) -> [[f32; 3]; 10] {
    let grass = hex(&cfg.colors.grass);
    [grass, mix(grass, [0.80, 0.84, 0.55], 0.28), scale(grass, 0.72), hex(&cfg.colors.gravel), hex("#dcc8a0"),
     hex("#b4b4ae"), scale(hex(&cfg.colors.asphalt), 1.25), hex("#d4d2cc"), hex(&cfg.colors.water), hex("#c7b98a")]
}

/// OSM land-use override raster on the heightfield grid: 0 none, 1 water, 2 forest, 3 sand, 4 farmland, 5 grass, 6 parking
pub fn landuse_raster(cx: &Ctx) -> Vec<u8> {
    let hf = &cx.hf;
    let mut r = vec![0u8; hf.h.len()];
    let mut list: Vec<(u8, &Area)> = vec![];
    for a in &cx.osm.areas {
        let code = match (a.tag("natural"), a.tag("landuse"), a.tag("leisure"), a.tag("amenity")) {
            (Some("water"), _, _, _) | (_, Some("reservoir") | Some("basin"), _, _) => 1,
            (Some("wood"), _, _, _) | (_, Some("forest"), _, _) => 2,
            (Some("sand") | Some("beach"), _, _, _) => 3,
            (_, Some("farmland") | Some("vineyard"), _, _) => 4,
            (Some("grassland") | Some("scrub") | Some("heath"), _, _, _) | (_, Some("grass") | Some("meadow") | Some("recreation_ground") | Some("village_green"), _, _) | (_, _, Some("park") | Some("golf_course") | Some("pitch"), _) => 5,
            (_, _, _, Some("parking")) => 6,
            _ => 0,
        };
        if code > 0 { list.push((code, a)); }
    }
    // big areas first, small ones override them
    list.sort_by(|a, b| { let s = |x: &Area| x.outer.iter().map(|r| signed_area(r).abs()).sum::<f64>(); s(b.1).partial_cmp(&s(a.1)).unwrap() });
    for (code, a) in list { for ring in &a.outer {
        let (mut x0, mut y0, mut x1, mut y1) = (f64::MAX, f64::MAX, f64::MIN, f64::MIN);
        for p in ring { x0 = x0.min(p.0); y0 = y0.min(p.1); x1 = x1.max(p.0); y1 = y1.max(p.1); }
        let i0 = ((x0 - hf.x0) / hf.res).floor().max(0.0) as usize; let i1 = (((x1 - hf.x0) / hf.res).ceil().max(0.0) as usize).min(hf.nx - 1);
        let j0 = ((y0 - hf.n0) / hf.res).floor().max(0.0) as usize; let j1 = (((y1 - hf.n0) / hf.res).ceil().max(0.0) as usize).min(hf.ny - 1);
        if i0 > i1 || j0 > j1 { continue; }
        for j in j0..=j1 { for i in i0..=i1 {
            let p = (hf.x0 + i as f64 * hf.res, hf.n0 + j as f64 * hf.res);
            if point_in_poly(p, ring) && !a.inner.iter().any(|h| point_in_poly(p, h)) { r[j * hf.nx + i] = code; }
        } }
    } }
    r
}

pub fn ground_class(cx: &Ctx, lu: &[u8], x: f64, n: f64, radius: f64) -> u8 {
    let sc = classify(cx.sat(x, n, radius));
    let hf = &cx.hf;
    let i = (((x - hf.x0) / hf.res).round().max(0.0) as usize).min(hf.nx - 1); let j = (((n - hf.n0) / hf.res).round().max(0.0) as usize).min(hf.ny - 1);
    match lu[j * hf.nx + i] {
        1 => WATER, 2 => if matches!(sc, PAVED | ASPHALT | CONCRETE) { sc } else { FOREST }, 3 => SAND,
        4 => if matches!(sc, GRASS | LGRASS | FOREST) { if sc == FOREST { GRASS } else { sc } } else { FIELD },
        5 => if sc == WATER { GRASS } else { sc }, 6 => PAVED,
        _ => if sc == WATER { if cx.sea.map(|l| cx.hf.sample(x, n) <= l + 0.5).unwrap_or(false) { WATER } else { PAVED } } else { sc },
    }
}

// ---------------------------------------------------------------- tracks

fn way_is_bridge(w: &Way, cfg: &Config) -> bool {
    cfg.build.bridge_way_ids.contains(&w.id) || w.tag("bridge").map(|b| b != "no").unwrap_or(false)
}
fn way_is_pit(w: &Way, cfg: &Config) -> bool {
    if cfg.pit_lane_way_ids.contains(&w.id) || cfg.build.pit_way_ids.contains(&w.id) { return true; }
    if w.tag("raceway") == Some("pit_lane") || w.tag("service") == Some("pit_lane") || w.tag("raceway") == Some("pitlane") { return true; }
    w.tags.iter().any(|(k, v)| { let v = v.to_lowercase(); (k == "name" || k == "description") && (v.contains("pit lane") || v.contains("pitlane") || v.contains("pit-lane") || v.contains("boxengasse") || v.contains("voie des stands")) })
}

/// Greedily chain sampled pieces whose ends meet (within `tol` metres).
fn chain(mut pieces: Vec<(Vec<P2>, Vec<bool>)>, tol: f64) -> Vec<(Vec<P2>, Vec<bool>)> {
    let mut out = vec![];
    while !pieces.is_empty() {
        let (mut cp, mut cb) = pieces.remove(0);
        loop {
            let (s, e) = (cp[0], *cp.last().unwrap());
            let mut best: Option<(usize, u8, f64)> = None;
            for (i, (p, _)) in pieces.iter().enumerate() {
                let opts = [(0u8, dist(e, p[0])), (1, dist(e, *p.last().unwrap())), (2, dist(s, *p.last().unwrap())), (3, dist(s, p[0]))];
                for (k, d) in opts { if d < tol && best.map(|b| d < b.2).unwrap_or(true) { best = Some((i, k, d)); } }
            }
            let Some((i, k, _)) = best else { break };
            let (mut p, mut b) = pieces.remove(i);
            match k {
                0 => { cp.extend_from_slice(&p[1..]); cb.extend_from_slice(&b[1..]); }
                1 => { p.reverse(); b.reverse(); cp.extend_from_slice(&p[1..]); cb.extend_from_slice(&b[1..]); }
                2 => { p.extend_from_slice(&cp[1..]); b.extend_from_slice(&cb[1..]); cp = p; cb = b; }
                _ => { p.reverse(); b.reverse(); p.extend_from_slice(&cp[1..]); b.extend_from_slice(&cb[1..]); cp = p; cb = b; }
            }
        }
        out.push((cp, cb));
    }
    out
}

fn smooth(v: &[f64], closed: bool, r: usize, passes: usize) -> Vec<f64> {
    let n = v.len();
    let mut cur = v.to_vec();
    for _ in 0..passes {
        let mut nx = cur.clone();
        for i in 0..n {
            let mut s = 0.0; let mut c = 0.0;
            for d in -(r as i64)..=(r as i64) {
                let j = i as i64 + d;
                let j = if closed { j.rem_euclid(n as i64) } else { j.clamp(0, n as i64 - 1) } as usize;
                s += cur[j]; c += 1.0;
            }
            nx[i] = s / c;
        }
        cur = nx;
    }
    cur
}

pub fn build_tracks(cx: &mut Ctx, raw_h: &Heightfield) {
    let cfg = cx.cfg;
    let mut lap_ids: Vec<i64> = cfg.raceway_way_ids.clone();
    if lap_ids.is_empty() {
        lap_ids = cx.osm.ways.values().filter(|w| w.tag("highway") == Some("raceway") && !way_is_pit(w, cfg)
            && w.tag("sport").map(|s| !s.contains("kart")).unwrap_or(true)).map(|w| w.id).collect();
        cx.log.push(format!("auto-detected {} raceway ways", lap_ids.len()));
    }
    let lap_set: HashSet<i64> = lap_ids.iter().copied().collect();
    let mut lap = vec![]; let mut pit = vec![];
    let mut missing = vec![];
    for id in &lap_ids {
        let Some(w) = cx.osm.ways.get(id) else { missing.push(*id); continue };
        let p = resample(&w.pts, 2.0);
        let b = vec![way_is_bridge(w, cfg); p.len()];
        if way_is_pit(w, cfg) { pit.push((p, b)); } else { lap.push((p, b)); }
    }
    if !missing.is_empty() { cx.log.push(format!("WARNING: {} listed ways not found: {:?}", missing.len(), missing)); }
    // pit lanes: explicitly listed + raceway ways tagged as pit lane inside the area
    let mut pit_ids: Vec<i64> = cfg.pit_lane_way_ids.iter().chain(cfg.build.pit_way_ids.iter()).copied().collect();
    for w in cx.osm.ways.values() {
        if w.tag("highway") == Some("raceway") && way_is_pit(w, cfg) && !lap_set.contains(&w.id) { pit_ids.push(w.id); }
    }
    pit_ids.sort(); pit_ids.dedup();
    for id in pit_ids { if lap_set.contains(&id) { continue; } if let Some(w) = cx.osm.ways.get(&id) {
        let p = resample(&w.pts, 2.0); let b = vec![way_is_bridge(w, cfg); p.len()]; pit.push((p, b));
    } }
    let mut lines = vec![];
    let lap_chains = chain(lap, 30.0);
    for (p, b) in lap_chains {
        let closed = p.len() > 10 && dist(p[0], *p.last().unwrap()) < 30.0;
        lines.push(TrackLine { p, h: vec![], bridge: b, width: cfg.build.track_width, pit: false, closed });
    }
    // re-sample every chained line so joins between OSM ways (and the loop closure) have no gaps
    for l in lines.iter_mut() {
        let mut pts = l.p.clone(); let mut fl = l.bridge.clone();
        if l.closed { pts.push(pts[0]); fl.push(fl[0]); }
        let np = resample(&pts, 2.0);
        let mut j = 0usize;
        let nf: Vec<bool> = np.iter().map(|q| { while j + 1 < pts.len() && dist(*q, pts[j + 1]) <= dist(*q, pts[j]) { j += 1; } fl[j] }).collect();
        let (mut np, mut nf) = (np, nf);
        if l.closed { np.pop(); nf.pop(); }
        // smooth the geometry (±6 m) so joins between OSM ways never leave a jog; keep open ends fixed
        let xs = smooth(&np.iter().map(|p| p.0).collect::<Vec<_>>(), l.closed, 3, 2);
        let ys = smooth(&np.iter().map(|p| p.1).collect::<Vec<_>>(), l.closed, 3, 2);
        let last = np.len() - 1;
        let np: Vec<P2> = (0..np.len()).map(|i| if !l.closed && (i < 2 || i + 2 > last) { np[i] } else { (xs[i], ys[i]) }).collect();
        l.p = np; l.bridge = nf;
    }
    // open fragments next to a closed lap are pit lanes / access roads
    if lines.iter().any(|l| l.closed) { for l in lines.iter_mut() { if !l.closed { l.pit = true; l.width = cfg.build.pit_width; } } }
    for (p, b) in chain(pit, 8.0) { lines.push(TrackLine { p, h: vec![], bridge: b, width: cfg.build.pit_width, pit: true, closed: false }); }
    for e in &cfg.build.extra_raceways {
        let pts: Vec<P2> = e.points.iter().map(|q| cx.proj.fwd(q[0], q[1])).collect();
        let p = resample(&pts, 2.0);
        let closed = p.len() > 10 && dist(p[0], *p.last().unwrap()) < 30.0;
        let n = p.len();
        lines.push(TrackLine { p, h: vec![], bridge: vec![e.bridge; n], width: e.width.unwrap_or(if e.pit { cfg.build.pit_width } else { cfg.build.track_width }), pit: e.pit, closed });
    }
    let lap_len: f64 = lines.iter().filter(|l| !l.pit).map(|l| polyline_len(&l.p)).sum();
    cx.log.push(format!("lap pieces: {} (closed: {}), total {:.3} km; pit pieces: {}", lines.iter().filter(|l| !l.pit).count(),
        lines.iter().filter(|l| !l.pit && l.closed).count(), lap_len / 1000.0, lines.iter().filter(|l| l.pit).count()));
    // heights
    for l in lines.iter_mut() {
        let raw: Vec<f64> = l.p.iter().map(|q| raw_h.sample(q.0, q.1)).collect();
        // surface scans include stands, buildings and trees: take a running median, then smooth over ~±50 m
        let n0 = raw.len();
        let med: Vec<f64> = (0..n0).map(|i| {
            let mut v: Vec<f64> = (-30i64..=30).step_by(2).map(|d| { let j = i as i64 + d; raw[if l.closed { j.rem_euclid(n0 as i64) } else { j.clamp(0, n0 as i64 - 1) } as usize] }).collect();
            v.sort_by(|a, b| a.partial_cmp(b).unwrap()); v[v.len() / 3] }).collect();
        let mut h = smooth(&med, l.closed, 25, 3);
        // bridges: lift runs above the ground
        let n = h.len();
        let mut i = 0;
        while i < n {
            if !l.bridge[i] { i += 1; continue; }
            let s = i; while i < n && l.bridge[i] { i += 1; }
            let e = i; // [s, e)
            let h0 = if s > 0 { h[s - 1] } else { h[s] };
            let h1 = if e < n { h[e] } else { h[e - 1] };
            let len = (e - s).max(1) as f64;
            for k in s..e {
                let t = (k - s) as f64 / len;
                let base = h0 + (h1 - h0) * t;
                h[k] = base.max(raw[k] + 7.5 * (std::f64::consts::PI * t).sin().min(1.0) * 1.0);
            }
        }
        l.h = smooth(&h, l.closed, 3, 1);
    }
    // heights from the reference model (much more exact than the terrain scan)
    if !cx.ref_prof.is_empty() {
        let mut grid: HashMap<(i64, i64), Vec<(P2, f64)>> = HashMap::new();
        for (q, h) in &cx.ref_prof { grid.entry(((q.0 / 8.0).floor() as i64, (q.1 / 8.0).floor() as i64)).or_default().push((*q, *h)); }
        let mut used = 0; let mut total = 0;
        for l in lines.iter_mut().filter(|l| !l.pit) {
            let n = l.p.len();
            let mut nh = l.h.clone(); let mut have = vec![false; n];
            for i in 0..n {
                if l.bridge[i] { continue; }
                let q = l.p[i]; let (ci, cj) = ((q.0 / 8.0).floor() as i64, (q.1 / 8.0).floor() as i64);
                let mut best = (f64::MAX, 0.0);
                for di in -1..=1 { for dj in -1..=1 { if let Some(v) = grid.get(&(ci + di, cj + dj)) { for (r, h) in v { let d = dist(q, *r); if d < best.0 { best = (d, *h); } } } } }
                total += 1;
                if best.0 < 5.0 { nh[i] = best.1; have[i] = true; used += 1; }
            }
            // blend into scan heights where the model does not cover the current layout
            let blend: Vec<f64> = smooth(&have.iter().map(|b| if *b { 1.0 } else { 0.0 }).collect::<Vec<_>>(), l.closed, 10, 2);
            let mixed: Vec<f64> = (0..n).map(|i| l.h[i] * (1.0 - blend[i]) + nh[i] * blend[i]).collect();
            let mixed: Vec<f64> = (0..n).map(|i| if have[i] { nh[i] } else { mixed[i] }).collect();
            let n2 = mixed.len();
            let med: Vec<f64> = (0..n2).map(|i| {
                let mut v: Vec<f64> = (-15i64..=15).map(|d| { let j = i as i64 + d; mixed[if l.closed { j.rem_euclid(n2 as i64) } else { j.clamp(0, n2 as i64 - 1) } as usize] }).collect();
                v.sort_by(|a, b| a.partial_cmp(b).unwrap()); v[v.len() / 2] }).collect();
            l.h = smooth(&med, l.closed, 8, 3);
        }
        cx.log.push(format!("track heights from reference model: {used}/{total} points"));
    }
    // pit lanes sit at the height of the main track next to them
    let mains: Vec<(P2, f64)> = lines.iter().filter(|l| !l.pit).flat_map(|l| l.p.iter().copied().zip(l.h.iter().copied())).collect();
    for l in lines.iter_mut().filter(|l| l.pit) {
        let hs: Vec<f64> = l.p.iter().zip(l.h.iter()).map(|(q, h)| {
            let best = mains.iter().map(|(m, mh)| (dist(*q, *m), *mh)).fold((f64::MAX, *h), |a, b| if b.0 < a.0 { b } else { a });
            if best.0 < 45.0 { best.1 } else { *h } }).collect();
        l.h = smooth(&hs, false, 10, 2);
    }
    cx.tracks = lines;
    cx.index_tracks();
}

/// Flatten the terrain under the tracks so the asphalt sits cleanly on it.
pub fn stamp_tracks(cx: &mut Ctx) {
    let hf = &mut cx.hf;
    let mut acc = vec![0f32; hf.h.len()]; let mut wsum = vec![0f32; hf.h.len()]; let mut wmax = vec![0f32; hf.h.len()];
    for t in &cx.tracks {
        for (i, q) in t.p.iter().enumerate() {
            if t.bridge[i] { continue; }
            let inner = t.width / 2.0 + 5.0; let outer = inner + 18.0;
            let (i0, i1) = (((q.0 - outer - hf.x0) / hf.res).floor().max(0.0) as usize, (((q.0 + outer - hf.x0) / hf.res).ceil() as usize).min(hf.nx - 1));
            let (j0, j1) = (((q.1 - outer - hf.n0) / hf.res).floor().max(0.0) as usize, (((q.1 + outer - hf.n0) / hf.res).ceil() as usize).min(hf.ny - 1));
            for j in j0..=j1 { for ii in i0..=i1 {
                let p = (hf.x0 + ii as f64 * hf.res, hf.n0 + j as f64 * hf.res);
                let d = dist(p, *q);
                if d > outer { continue; }
                let wgt = if d <= inner { 1.0 } else { let s = 1.0 - (d - inner) / (outer - inner); s * s * (3.0 - 2.0 * s) } as f32;
                let k = j * hf.nx + ii;
                let ww = 1.0 / (1.0 + d as f32);
                acc[k] += t.h[i] as f32 * ww; wsum[k] += ww; wmax[k] = wmax[k].max(wgt);
            } }
        }
    }
    for k in 0..hf.h.len() { if wsum[k] > 0.0 { hf.h[k] = hf.h[k] * (1.0 - wmax[k]) + acc[k] / wsum[k] * wmax[k]; } }
}

fn tangent(p: &[P2], i: usize, closed: bool) -> P2 {
    let n = p.len();
    let (a, b) = if closed { (p[(i + n - 1) % n], p[(i + 1) % n]) } else { (p[i.saturating_sub(1)], p[(i + 1).min(n - 1)]) };
    let (dx, dy) = (b.0 - a.0, b.1 - a.1); let l = (dx * dx + dy * dy).sqrt().max(1e-9);
    (dx / l, dy / l)
}
fn curvature(p: &[P2], i: usize, closed: bool, k: usize) -> f64 {
    let n = p.len();
    let g = |j: i64| -> P2 { if closed { p[j.rem_euclid(n as i64) as usize] } else { p[j.clamp(0, n as i64 - 1) as usize] } };
    let (a, b, c) = (g(i as i64 - k as i64), g(i as i64), g(i as i64 + k as i64));
    let (u, v) = ((b.0 - a.0, b.1 - a.1), (c.0 - b.0, c.1 - b.1));
    let cr = u.0 * v.1 - u.1 * v.0; let dt = u.0 * v.0 + u.1 * v.1;
    let ang = cr.atan2(dt);
    let len = (dist(a, b) + dist(b, c)).max(1e-6);
    ang / len * 2.0 // signed (left turn positive), ~ 1/R
}

pub fn track_meshes(cx: &mut Ctx) -> (Mesh, Mesh, Mesh) {
    let cfg = cx.cfg; let c = &cfg.colors;
    let asphalt = hex(&c.asphalt);
    let pit_asphalt = scale(asphalt, 1.12);
    let white = hex(&c.start_line);
    let kerb: Vec<[f32; 3]> = c.kerb.list().iter().map(|s| hex(s)).collect();
    let kerb = if kerb.is_empty() { vec![[0.82, 0.12, 0.16], [1.0, 1.0, 1.0]] } else { kerb };
    let concrete = hex(&c.wall_concrete);
    let mut road = Mesh::default(); let mut paint = Mesh::default(); let mut walls = Mesh::default();
    let b = cx.base;
    for t in &cx.tracks {
        let n = t.p.len(); if n < 2 { continue; }
        let hw = t.width / 2.0;
        let perps: Vec<P2> = (0..n).map(|i| { let d = tangent(&t.p, i, t.closed); (-d.1, d.0) }).collect();
        let at = |i: usize, off: f64, dh: f64| -> V3 { let q = t.p[i]; let pp = perps[i]; w(q.0 + pp.0 * off, q.1 + pp.1 * off, t.h[i] - b + dh) };
        let segs = if t.closed { n } else { n - 1 };
        let curv: Vec<f64> = smooth(&(0..n).map(|i| curvature(&t.p, i, t.closed, 5)).collect::<Vec<_>>(), t.closed, 3, 2);
        // kerb zones: corners found with hysteresis, short gaps filled, tiny zones dropped
        let thr = 1.0 / cfg.build.kerb_radius;
        let mut zone = vec![false; n];
        { let mut on = false; for i in 0..n { let a = curv[i].abs(); if !on && a > thr { on = true; } else if on && a < thr * 0.6 { on = false; } zone[i] = on; } }
        let fill = |z: &mut Vec<bool>, val: bool, maxlen: usize| { let mut i = 0; while i < n { if z[i] == val { i += 1; continue; } let s0 = i; while i < n && z[i] != val { i += 1; }
            if s0 > 0 && i < n && i - s0 <= maxlen { for k in s0..i { z[k] = val; } } } };
        fill(&mut zone, true, 6);   // close gaps of <= 12 m
        fill(&mut zone, false, 5);  // drop zones of <= 10 m
        // which side is the inside of each zone (sign of the mean curvature in the zone)
        let mut inside = vec![0.0f64; n];
        { let mut i = 0; while i < n { if !zone[i] { i += 1; continue; } let s0 = i; while i < n && zone[i] { i += 1; }
            let m: f64 = curv[s0..i].iter().sum::<f64>(); for k in s0..i { inside[k] = m.signum(); } } }
        let on_pit = |q: P2| cx.tracks.iter().filter(|o| o.pit).any(|o| o.p.iter().any(|m| dist(*m, q) < o.width / 2.0 + 0.5));
        for s in 0..segs {
            let (i, j) = (s, (s + 1) % n);
            if dist(t.p[i], t.p[j]) > 12.0 { continue; }
            let col = if t.pit { pit_asphalt } else { asphalt };
            let lift = if t.pit { 0.18 } else { 0.22 };
            // where a pit lane runs onto the race track, the race track's surface and lines win
            let on_lap = |q: P2| cx.tracks.iter().filter(|o| !o.pit).any(|o| o.p.iter().any(|m| dist(*m, q) < o.width / 2.0 + 0.6));
            if t.pit && on_lap(t.p[i]) && on_lap(t.p[j]) { continue; }
            road.up_quad(at(i, -hw, lift), at(j, -hw, lift), at(j, hw, lift), at(i, hw, lift), col);
            // white edge lines
            for sgn in [-1.0, 1.0] {
                if t.pit && (on_lap((t.p[i].0 + perps[i].0 * sgn * (hw - 0.3), t.p[i].1 + perps[i].1 * sgn * (hw - 0.3))) || on_lap((t.p[j].0 + perps[j].0 * sgn * (hw - 0.3), t.p[j].1 + perps[j].1 * sgn * (hw - 0.3)))) { continue; }
                paint.up_quad(at(i, sgn * (hw - 0.45), 0.25), at(j, sgn * (hw - 0.45), 0.25), at(j, sgn * (hw - 0.2), 0.25), at(i, sgn * (hw - 0.2), 0.25), white);
            }
            // bridge sides
            if t.bridge[i] {
                for sgn in [-1.0, 1.0] {
                    let gi = cx.h(t.p[i].0 + perps[i].0 * sgn * hw, t.p[i].1 + perps[i].1 * sgn * hw) - b;
                    let gj = cx.h(t.p[j].0 + perps[j].0 * sgn * hw, t.p[j].1 + perps[j].1 * sgn * hw) - b;
                    let (ti, tj) = (at(i, sgn * hw, 0.15), at(j, sgn * hw, 0.15));
                    let out = w(perps[i].0 * sgn, perps[i].1 * sgn, 0.0);
                    walls.quad([ti[0], gi - 1.0, ti[2]], [tj[0], gj - 1.0, tj[2]], add(tj, [0.0, 1.0, 0.0]), add(ti, [0.0, 1.0, 0.0]), out, concrete);
                    walls.quad([ti[0], gi - 1.0, ti[2]], [tj[0], gj - 1.0, tj[2]], add(tj, [0.0, 1.0, 0.0]), add(ti, [0.0, 1.0, 0.0]), mul(out, -1.0), concrete);
                }
            }
            // kerbs on corners
            if !t.pit && zone[i] && zone[j] {
                let col = kerb[s % kerb.len()];
                for sgn in [-1.0, 1.0] {
                    let kq = (t.p[i].0 + perps[i].0 * sgn * (hw + 0.5), t.p[i].1 + perps[i].1 * sgn * (hw + 0.5));
                    if on_pit(kq) { continue; }
                    let wide = if sgn == inside[i] { 1.5 } else { 2.0 };
                    paint.up_quad(at(i, sgn * (hw - 0.15), 0.27), at(j, sgn * (hw - 0.15), 0.27), at(j, sgn * (hw + wide), 0.27), at(i, sgn * (hw + wide), 0.27), col);
                }
            }
        }
        // pit wall between pit lane and main straight
        if t.pit {
            let mut prev: Option<V3> = None;
            for i in (0..n).step_by(2) {
                let q = t.p[i];
                // which side is the main track on?
                let mut side = 0.0;
                for o in &cx.tracks { if o.pit { continue; } for m in o.p.iter().step_by(3) {
                    let d = dist(q, *m);
                    if d < t.width / 2.0 + o.width / 2.0 + 14.0 { side = (m.0 - q.0) * perps[i].0 + (m.1 - q.1) * perps[i].1; break; }
                } if side != 0.0 { break; } }
                if side == 0.0 { prev = None; continue; }
                let sgn = side.signum();
                let wq = (q.0 + perps[i].0 * sgn * (hw + 0.6), q.1 + perps[i].1 * sgn * (hw + 0.6));
                // only where pit lane and race track are really side by side with a gap between them
                if cx.tracks.iter().filter(|o| !o.pit).any(|o| o.p.iter().any(|m| dist(*m, q) < o.width / 2.0 + hw + 1.2)) { prev = None; continue; }
                if cx.tracks.iter().filter(|o| !o.pit).any(|o| o.p.iter().any(|m| dist(*m, wq) < o.width / 2.0 + 1.5)) { prev = None; continue; }
                let p3 = at(i, sgn * (hw + 0.6), 0.0);
                if let Some(pv) = prev { walls.wall(pv, p3, 0.5, 1.3, concrete, concrete); }
                prev = Some(p3);
            }
        }
    }
    (road, paint, walls)
}

pub fn start_line(cx: &Ctx, m: &mut Mesh) {
    let Some(sf) = cx.cfg.start_finish else { return };
    let q = cx.proj.fwd(sf[0], sf[1]);
    let mut best = (f64::MAX, 0usize, 0usize);
    for (ti, t) in cx.tracks.iter().enumerate() { if t.pit { continue; } for (i, p) in t.p.iter().enumerate() { let d = dist(q, *p); if d < best.0 { best = (d, ti, i); } } }
    if best.0 > 80.0 { return; }
    let t = &cx.tracks[best.1]; let i = best.2;
    let d = tangent(&t.p, i, t.closed); let pp = (-d.1, d.0);
    let hw = t.width / 2.0; let h = t.h[i] - cx.base + 0.2;
    let c = t.p[i];
    let sq = t.width / 12.0;
    for a in 0..12 { for r in 0..2 {
        let col = if (a + r) % 2 == 0 { [0.97, 0.97, 0.97] } else { [0.05, 0.05, 0.05] };
        let o0 = -hw + a as f64 * sq; let o1 = o0 + sq; let s0 = r as f64 * sq - sq; let s1 = s0 + sq;
        let p = |o: f64, s: f64| w(c.0 + pp.0 * o + d.0 * s, c.1 + pp.1 * o + d.1 * s, h);
        m.up_quad(p(o0, s0), p(o1, s0), p(o1, s1), p(o0, s1), col);
    } }
    // start gantry
    let dark = [0.08, 0.08, 0.1];
    for sgn in [-1.0, 1.0] {
        let p = (c.0 + pp.0 * sgn * (hw + 1.5), c.1 + pp.1 * sgn * (hw + 1.5));
        m.block(w(p.0, p.1, cx.h(p.0, p.1) - cx.base), (d.1).atan2(d.0), 0.8, 0.8, 7.5, [0.85, 0.85, 0.87], [0.85, 0.85, 0.87]);
    }
    let yaw = pp.1.atan2(pp.0);
    m.block(w(c.0, c.1, h + 6.3), yaw, t.width + 4.0, 0.9, 1.4, dark, dark);
    for k in 0..5 { let o = -2.0 + k as f64; m.block(w(c.0 + pp.0 * o - d.0 * 0.5, c.1 + pp.1 * o - d.1 * 0.5, h + 6.5), yaw, 0.5, 0.3, 0.9, [0.9, 0.08, 0.08], [0.9, 0.08, 0.08]); }
}

// ---------------------------------------------------------------- barriers

pub fn barriers(cx: &mut Ctx, m: &mut Mesh) {
    let c = &cx.cfg.colors;
    let tec: Vec<[f32; 3]> = c.barrier_tecpro.list().iter().map(|s| hex(s)).collect();
    let tec = if tec.is_empty() { vec![hex("#d0202a"), hex("#ffffff")] } else { tec };
    let armco = hex(&c.barrier_armco); let conc = hex(&c.wall_concrete); let fence = hex(&c.fence);
    let b = cx.base;
    let mut total = 0.0;
    let skip: HashSet<i64> = cx.cfg.build.skip_way_ids.iter().copied().collect();
    let mut ways: Vec<&Way> = cx.osm.ways.values().filter(|w| w.tag("barrier").is_some() && !skip.contains(&w.id)).collect();
    ways.sort_by_key(|w| w.id);
    for wy in ways {
        let kind = wy.tag("barrier").unwrap();
        if !["guard_rail", "wall", "fence", "jersey_barrier", "retaining_wall", "tyres", "kerb_barrier"].contains(&kind) { continue; }
        let pts = resample(&wy.pts, 3.0);
        let near = pts.iter().any(|p| cx.track_dist(*p) < 60.0);
        if !near || pts.iter().any(|p| cx.track_dist(*p) < 35.0) { continue; }
        for (k, s) in pts.windows(2).enumerate() {
            let (a, e) = (s[0], s[1]);
            if !cx.inside(a) { continue; }
            if cx.track_dist(a) < 0.8 || cx.track_dist(e) < 0.8 || cx.track_dist(((a.0 + e.0) / 2.0, (a.1 + e.1) / 2.0)) < 0.8 { continue; }
            let (ha, he) = (cx.h(a.0, a.1) - b, cx.h(e.0, e.1) - b);
            let (pa, pe) = (w(a.0, a.1, ha), w(e.0, e.1, he));
            match kind {
                "guard_rail" | "tyres" => { m.wall(pa, pe, 0.6, 1.0, tec[k % tec.len()], armco); total += 3.0; }
                "wall" | "jersey_barrier" | "retaining_wall" | "kerb_barrier" => { m.wall(pa, pe, 0.45, 1.15, conc, conc); total += 3.0; }
                _ => {
                    if k % 2 == 0 { m.wall(pa, add(pa, mul(norm(sub(pe, pa)), 0.12)), 0.12, 3.2, fence, fence); }
                    m.wall(add(pa, [0.0, 3.1, 0.0]), add(pe, [0.0, 3.1, 0.0]), 0.06, 0.08, fence, fence);
                }
            }
        }
    }
    cx.log.push(format!("OSM barriers kept (away from the circuit): {:.0} m", total));
    race_barriers(cx, m, &tec, conc, fence);
}

/// Race-weekend barriers: a continuous wall line along both sides of the lap. Street circuits get
/// concrete walls with sponsor banners close to the asphalt; permanent circuits get the same behind
/// run-off. Outside of tight corners get TecPro blocks. Every wall carries a debris fence.
fn race_barriers(cx: &mut Ctx, m: &mut Mesh, tec: &[[f32; 3]], conc: [f32; 3], fence: [f32; 3]) {
    let street = cx.street;
    let base_off = cx.cfg.build.barrier_offset.unwrap_or(if street { 4.0 } else { 11.0 });
    let runoff_max = if street { 14.0 } else { 40.0 };
    let tracks = cx.tracks.clone();
    let pits: Vec<&TrackLine> = tracks.iter().filter(|t| t.pit).collect();
    let near_pit = |q: P2| pits.iter().any(|t| t.p.iter().any(|m| dist(*m, q) < t.width / 2.0 + 2.5));
    let b = cx.base;
    let mut total = 0.0;
    for t in tracks.iter().filter(|t| !t.pit) {
        let n = t.p.len(); if n < 10 { continue; }
        let hw = t.width / 2.0;
        let k: Vec<f64> = (0..n).map(|i| curvature(&t.p, i, t.closed, 10)).collect();
        let k = smooth(&k, t.closed, 6, 2);
        for sgn in [-1.0f64, 1.0] {
            let raw: Vec<f64> = (0..n).map(|i| { let out = k[i] * sgn < 0.0; hw + base_off + if out { (k[i].abs() * if street { 900.0 } else { 3000.0 }).min(runoff_max) } else { 0.0 } }).collect();
            let off = smooth(&raw, t.closed, 20, 3);
            let pts: Vec<P2> = (0..n).map(|i| { let d = tangent(&t.p, i, t.closed); (t.p[i].0 - d.1 * sgn * off[i], t.p[i].1 + d.0 * sgn * off[i]) }).collect();
            // keep only points that stay clear of all asphalt and the pit lane
            let keep: Vec<bool> = (0..n).map(|i| { let q = pts[i];
                cx.inside(q) && cx.track_dist(q) > base_off * 0.6 && !near_pit(q) && !cx.buildings.iter().any(|r| point_in_poly(q, r)) }).collect();
            // smooth the wall line itself and build it in runs
            let mut run: Vec<(P2, f64)> = vec![];
            let flush = |run: &mut Vec<(P2, f64)>, m: &mut Mesh, total: &mut f64| {
                if run.len() >= 4 {
                    let xs: Vec<f64> = smooth(&run.iter().map(|r| r.0 .0).collect::<Vec<_>>(), false, 2, 2);
                    let ys: Vec<f64> = smooth(&run.iter().map(|r| r.0 .1).collect::<Vec<_>>(), false, 2, 2);
                    let mut acc = 0.0f64;
                    for s in 0..run.len() - 1 {
                        let (a, e) = ((xs[s], ys[s]), (xs[s + 1], ys[s + 1]));
                        let l = dist(a, e); if l > 6.0 { continue; }
                        let (ha, he) = (cx.h(a.0, a.1) - b, cx.h(e.0, e.1) - b);
                        let (pa, pe) = (w(a.0, a.1, ha), w(e.0, e.1, he));
                        let curvy = run[s].1.abs() > 1.0 / 110.0;
                        if curvy {
                            // TecPro blocks: chunky, alternating colours
                            let c = tec[((acc / 2.0) as usize) % tec.len()];
                            m.wall(pa, pe, 1.0, 1.0, c, scale(c, 0.85));
                        } else {
                            // concrete wall dressed with sponsor banners (12 m panels)
                            let c = tec[((acc / 12.0) as usize) % tec.len()];
                            m.wall(pa, pe, 0.55, 1.05, c, conc);
                        }
                        // debris fence: posts every ~4 m and two rails
                        if (acc / 4.0).floor() != ((acc + l) / 4.0).floor() { m.wall(pa, add(pa, mul(norm(sub(pe, pa)), 0.12)), 0.12, 4.2, fence, fence); }
                        m.wall(add(pa, [0.0, 4.1, 0.0]), add(pe, [0.0, 4.1, 0.0]), 0.06, 0.08, fence, fence);
                        m.wall(add(pa, [0.0, 2.6, 0.0]), add(pe, [0.0, 2.6, 0.0]), 0.04, 0.05, fence, fence);
                        acc += l; *total += l;
                    }
                }
                run.clear();
            };
            let start = if t.closed { (0..n).find(|i| !keep[*i]).unwrap_or(0) } else { 0 };
            for kk in 0..n { let i = (start + kk) % n; if keep[i] { run.push((pts[i], k[i])); } else { flush(&mut run, m, &mut total); } }
            flush(&mut run, m, &mut total);
        }
    }
    cx.log.push(format!("race barriers: {:.1} km ({})", total / 1000.0, if street { "street circuit walls" } else { "permanent circuit" }));
}

// ---------------------------------------------------------------- buildings

fn parse_h(s: &str) -> Option<f64> { s.trim().trim_end_matches('m').trim().replace(',', ".").parse().ok() }

fn ccw(r: &[P2]) -> Vec<P2> {
    let mut v: Vec<P2> = r.to_vec();
    if v.len() > 1 && v.first() == v.last() { v.pop(); }
    if signed_area(&v) < 0.0 { v.reverse(); }
    v
}

fn triangulate(outer: &[P2], holes: &[Vec<P2>]) -> (Vec<P2>, Vec<usize>) {
    let mut pts: Vec<P2> = outer.to_vec();
    let mut flat: Vec<f64> = outer.iter().flat_map(|p| [p.0, p.1]).collect();
    let mut hi = vec![];
    for h in holes { hi.push(pts.len()); for p in h { pts.push(*p); flat.push(p.0); flat.push(p.1); } }
    let idx = earcutr::earcut(&flat, &hi, 2).unwrap_or_default();
    (pts, idx)
}

fn sample_in(r: &[P2], max: usize) -> Vec<P2> {
    let (mut x0, mut y0, mut x1, mut y1) = (f64::MAX, f64::MAX, f64::MIN, f64::MIN);
    for p in r { x0 = x0.min(p.0); y0 = y0.min(p.1); x1 = x1.max(p.0); y1 = y1.max(p.1); }
    let area = (x1 - x0) * (y1 - y0);
    let step = (area / max as f64).sqrt().max(1.5);
    let mut out = vec![];
    let mut y = y0 + step / 2.0;
    while y < y1 { let mut x = x0 + step / 2.0; while x < x1 { if point_in_poly((x, y), r) { out.push((x, y)); } x += step; } y += step; }
    if out.is_empty() { out.push(centroid(r)); }
    out
}

pub fn area_color(cx: &Ctx, r: &[P2]) -> [f32; 3] {
    let pts = sample_in(r, 80);
    let mut acc = [0f32; 3];
    for p in &pts { let c = cx.sat(p.0, p.1, 1.0); for k in 0..3 { acc[k] += c[k]; } }
    let n = pts.len() as f32;
    [acc[0] / n, acc[1] / n, acc[2] / n]
}

/// Real roofs come in a handful of colours: snap the measured colour to the nearest real roof colour.
pub fn snap_roof(c: [f32; 3]) -> [f32; 3] {
    const R: [&str; 11] = ["#f0efea", "#c8cacc", "#9a9ea2", "#62666b", "#3e4246", "#b9603f", "#8e5a3e", "#d9c9a3", "#5f8a5c", "#4c6f99", "#a8433a"];
    let c = stylize(c, 1.15, 1.08);
    let mut best = (f32::MAX, [0.8f32, 0.8, 0.8]);
    for h in R { let k = hex(h); let d = (k[0] - c[0]).powi(2) + (k[1] - c[1]).powi(2) + (k[2] - c[2]).powi(2); if d < best.0 { best = (d, k); } }
    best.1
}

fn is_grandstand(a: &Area) -> bool {
    if a.tag("building") == Some("grandstand") || a.tag("amenity") == Some("grandstand") || a.tag("leisure") == Some("grandstand") { return true; }
    let n = a.tag("name").unwrap_or("").to_lowercase();
    n.contains("grandstand") || n.contains("tribun") || n.contains("tribün") || n.contains("stand ") || n.ends_with(" stand") || n.contains("gradinata") || n.contains("graderia") || n.contains("arquibancada")
}

pub fn buildings(cx: &mut Ctx, m: &mut Mesh, gs: &mut Mesh) {
    let c = &cx.cfg.colors;
    let seat = hex(&c.grandstand_seat); let sroof = hex(&c.grandstand_roof);
    let pitc = hex(&c.pit_building); let pitr = hex(&c.pit_roof);
    let b = cx.base;
    let skip: HashSet<i64> = cx.cfg.build.skip_way_ids.iter().copied().collect();
    let mut areas: Vec<&Area> = cx.osm.areas.iter().filter(|a| a.tags.contains_key("building") && !skip.contains(&a.id)).collect();
    areas.sort_by_key(|a| a.id);
    let mut count = 0; let mut stands = 0;
    for a in areas {
        let kind = a.tag("building").unwrap_or("yes");
        for (ri, ring) in a.outer.iter().enumerate() {
            let r = ccw(ring);
            if r.len() < 3 { continue; }
            let cen = centroid(&r);
            if !cx.inside(cen) { continue; }
            let area = signed_area(&r);
            if area < 6.0 { continue; }
            let levels = a.tag("building:levels").and_then(parse_h);
            let mut h = a.tag("height").and_then(parse_h).or(levels.map(|l| l * 3.3 + 1.0)).unwrap_or(match kind {
                "grandstand" => 12.0, "garage" | "garages" | "shed" | "hut" | "kiosk" | "toilets" => 3.2, "roof" | "carport" => 5.0,
                "house" | "detached" | "residential" | "semidetached_house" | "terrace" | "bungalow" => 7.0,
                "industrial" | "warehouse" | "commercial" | "retail" | "hangar" => 10.0, "apartments" | "hotel" | "office" => 16.0,
                _ => 7.5,
            });
            h = h.clamp(2.5, 400.0);
            let min_h = a.tag("min_height").and_then(parse_h).unwrap_or(0.0);
            let near_pit = cx.tracks.iter().filter(|t| t.pit).any(|t| t.p.iter().step_by(5).any(|q| dist(*q, cen) < 60.0 + (area.sqrt() / 2.0)));
            let roof_sat = snap_roof(area_color(cx, &r));
            let roof = a.tag("roof:colour").or(a.tag("building:roof:colour")).and_then(any_color).unwrap_or(if near_pit { mix(pitr, roof_sat, 0.3) } else { roof_sat });
            let wall = a.tag("building:colour").and_then(any_color).unwrap_or(if near_pit { pitc } else { hex("#e4e0d6") });
            let ground = r.iter().map(|p| cx.h(p.0, p.1)).fold(f64::MAX, f64::min) - b;
            let holes: Vec<Vec<P2>> = if ri == 0 { a.inner.iter().map(|h| ccw(h)).collect() } else { vec![] };
            if is_grandstand(a) {
                stands += 1;
                grandstand(cx, gs, &r, ground, h, seat, sroof, wall);
                continue;
            }
            count += 1;
            let roof_only = kind == "roof" || kind == "carport" || a.tag("layer").map(|l| l.starts_with('-')).unwrap_or(false) && false;
            let bot = ground + min_h; let top = ground + h;
            let bot = if roof_only { top - 0.6 } else { bot };
            for i in 0..r.len() {
                let (p, q) = (r[i], r[(i + 1) % r.len()]);
                let out = w(q.1 - p.1, -(q.0 - p.0), 0.0);
                m.quad(w(p.0, p.1, bot), w(q.0, q.1, bot), w(q.0, q.1, top), w(p.0, p.1, top), out, wall);
            }
            let (pts, idx) = triangulate(&r, &holes);
            for t in idx.chunks(3) { if t.len() == 3 {
                let (a1, b1, c1) = (pts[t[0]], pts[t[1]], pts[t[2]]);
                m.tri(w(a1.0, a1.1, top), w(b1.0, b1.1, top), w(c1.0, c1.1, top), [0.0, 1.0, 0.0], roof);
            } }
            if roof_only {
                // support posts
                for p in r.iter().step_by((r.len() / 4).max(1)) { m.block(w(p.0, p.1, ground), 0.0, 0.3, 0.3, top - ground, wall, wall); }
            }
            cx.buildings.push(r.clone());
        }
    }
    cx.log.push(format!("buildings: {count}, grandstands: {stands}"));
}

/// A grandstand: seating deck that rises away from the track, plus a light roof canopy.
fn grandstand(cx: &Ctx, m: &mut Mesh, r: &[P2], ground: f64, h: f64, seat: [f32; 3], roofc: [f32; 3], wall: [f32; 3]) {
    // front edge = edge closest to the track
    let n = r.len();
    let mut best = (f64::MAX, 0);
    for i in 0..n { let mid = ((r[i].0 + r[(i + 1) % n].0) / 2.0, (r[i].1 + r[(i + 1) % n].1) / 2.0); let d = cx.track_dist(mid); if d < best.0 { best = (d, i); } }
    let (fa, fb) = (r[best.1], r[(best.1 + 1) % n]);
    let (dx, dy) = (fb.0 - fa.0, fb.1 - fa.1); let l = (dx * dx + dy * dy).sqrt().max(1e-6);
    let inward = (-dy / l, dx / l); // CCW ring: interior is to the left
    let depth = r.iter().map(|p| (p.0 - fa.0) * inward.0 + (p.1 - fa.1) * inward.1).fold(0.0, f64::max).max(1.0);
    let lo = 1.5; let hi = h.max(5.0);
    let top_h = |p: P2| ground + lo + (hi - lo) * (((p.0 - fa.0) * inward.0 + (p.1 - fa.1) * inward.1) / depth).clamp(0.0, 1.0);
    for i in 0..n {
        let (p, q) = (r[i], r[(i + 1) % n]);
        let out = w(q.1 - p.1, -(q.0 - p.0), 0.0);
        m.quad(w(p.0, p.1, ground), w(q.0, q.1, ground), w(q.0, q.1, top_h(q)), w(p.0, p.1, top_h(p)), out, wall);
    }
    // stepped seating: rows parallel to the front edge, alternating shades
    let rows = ((depth / 1.0).round() as usize).clamp(2, 60);
    let (pts, idx) = triangulate(r, &[]);
    let dark = scale(seat, 0.8);
    for t in idx.chunks(3) { if t.len() == 3 {
        let (a, b, c) = (pts[t[0]], pts[t[1]], pts[t[2]]);
        let cen = ((a.0 + b.0 + c.0) / 3.0, (a.1 + b.1 + c.1) / 3.0);
        let row = (((cen.0 - fa.0) * inward.0 + (cen.1 - fa.1) * inward.1) / depth * rows as f64) as usize;
        let col = if row % 2 == 0 { seat } else { dark };
        m.tri(w(a.0, a.1, top_h(a)), w(b.0, b.1, top_h(b)), w(c.0, c.1, top_h(c)), [0.0, 1.0, 0.0], col);
    } }
    // roof canopy over the back 75 %
    if signed_area(r) > 200.0 {
        let rh = ground + hi + 4.0;
        let roof_pts: Vec<P2> = r.iter().map(|p| { let d = (p.0 - fa.0) * inward.0 + (p.1 - fa.1) * inward.1; if d < depth * 0.25 { (p.0 + inward.0 * (depth * 0.25 - d), p.1 + inward.1 * (depth * 0.25 - d)) } else { *p } }).collect();
        let (pts, idx) = triangulate(&roof_pts, &[]);
        for t in idx.chunks(3) { if t.len() == 3 {
            let (a, b, c) = (pts[t[0]], pts[t[1]], pts[t[2]]);
            m.tri(w(a.0, a.1, rh), w(b.0, b.1, rh), w(c.0, c.1, rh), [0.0, 1.0, 0.0], roofc);
            m.tri(w(a.0, a.1, rh - 0.05), w(b.0, b.1, rh - 0.05), w(c.0, c.1, rh - 0.05), [0.0, -1.0, 0.0], scale(roofc, 0.7));
        } }
        // columns along the back
        for p in r.iter() { let d = (p.0 - fa.0) * inward.0 + (p.1 - fa.1) * inward.1; if d > depth * 0.8 { m.block(w(p.0, p.1, top_h(*p) - 0.2), 0.0, 0.35, 0.35, rh - top_h(*p) + 0.2, wall, wall); } }
    }
}

// ---------------------------------------------------------------- vegetation

pub fn trees(cx: &mut Ctx, m: &mut Mesh) {
    let cfg = cx.cfg;
    let lat = cx.proj.lat0.abs();
    let style = cfg.build.tree_style.as_str();
    let mut rng = Rng::new(42);
    let mut spots: Vec<(P2, f64)> = vec![]; // position, size factor
    let mut forest_area = 0.0;
    let forests: Vec<&Area> = cx.osm.areas.iter().filter(|a| matches!(a.tag("natural"), Some("wood") | Some("scrub") | Some("tree_row")) || matches!(a.tag("landuse"), Some("forest") | Some("orchard"))).collect();
    for f in &forests { for r in &f.outer { forest_area += signed_area(r).abs(); } }
    let spacing = cfg.build.tree_spacing.max((forest_area / cfg.build.max_trees as f64).sqrt());
    for f in &forests {
        let scrub = f.tag("natural") == Some("scrub");
        let sp = if scrub { spacing * 1.6 } else if f.tag("landuse") == Some("orchard") { spacing * 1.3 } else { spacing };
        for r in &f.outer {
            let (mut x0, mut y0, mut x1, mut y1) = (f64::MAX, f64::MAX, f64::MIN, f64::MIN);
            for p in r { x0 = x0.min(p.0); y0 = y0.min(p.1); x1 = x1.max(p.0); y1 = y1.max(p.1); }
            x0 = x0.max(cx.ext.0); y0 = y0.max(cx.ext.1); x1 = x1.min(cx.ext.2); y1 = y1.min(cx.ext.3);
            let mut y = y0; while y < y1 { let mut x = x0; while x < x1 {
                let q = (x + rng.range(-0.4, 0.4) * sp, y + rng.range(-0.4, 0.4) * sp);
                if point_in_poly(q, r) && !f.inner.iter().any(|h| point_in_poly(q, h)) { spots.push((q, if scrub { 0.4 } else { 1.0 })); }
                x += sp; } y += sp; }
        }
    }
    for n in &cx.osm.nodes { if n.tags.get("natural").map(|s| s == "tree").unwrap_or(false) { spots.push((n.p, 0.9)); } }
    // fill woodland that OSM does not map, using the ground classes measured from the scans
    let fill = (spacing * 1.15).max(9.0);
    let (x0, n0, x1, n1) = cx.ext;
    let mut y = n0; while y < n1 { let mut x = x0; while x < x1 {
        let q = (x + rng.range(-0.45, 0.45) * fill, y + rng.range(-0.45, 0.45) * fill);
        if classify(cx.sat(q.0, q.1, 2.5)) == FOREST && cx.h(q.0, q.1) > cx.base - 50.0 { spots.push((q, 1.0)); }
        x += fill; } y += fill; }
    // thin out evenly when there are more spots than the tree budget
    if spots.len() > cfg.build.max_trees { let keep = cfg.build.max_trees as f64 / spots.len() as f64; spots.retain(|_| rng.f() < keep); }
    for wy in cx.osm.ways.values() { if wy.tag("natural") == Some("tree_row") { for q in resample(&wy.pts, 7.0) { spots.push((q, 0.9)); } } }
    let trunk = hex("#6e4a33");
    let mut n = 0;
    let forest_col = { // mean canopy colour from imagery
        let mut acc = [0f32; 3]; let mut k = 0.0;
        for (q, _) in spots.iter().step_by(7).take(400) { let c = cx.sat(q.0, q.1, 2.0); for i in 0..3 { acc[i] += c[i]; } k += 1.0; }
        if k > 0.0 { [acc[0] / k, acc[1] / k, acc[2] / k] } else { [0.2, 0.35, 0.18] }
    };
    let forest_col = stylize(forest_col, 1.25, 1.15);
    for (q, sz) in spots {
        if n >= cfg.build.max_trees { break; }
        if !cx.inside(q) || cx.track_dist(q) < 6.0 { continue; }
        if cx.buildings.iter().any(|r| point_in_poly(q, r)) { continue; }
        let _ = forest_col;
        { let hf = &cx.hf; let i = (((q.0 - hf.x0) / hf.res).round().max(0.0) as usize).min(hf.nx - 1); let j = (((q.1 - hf.n0) / hf.res).round().max(0.0) as usize).min(hf.ny - 1);
          if !cx.lu.is_empty() && cx.lu[j * hf.nx + i] == 1 { continue; } }
        if cx.sea.map(|l| cx.h(q.0, q.1) <= l + 0.6).unwrap_or(false) { continue; }
        if classify(cx.sat(q.0, q.1, 2.0)) == WATER { continue; }
        let hgt = rng.range(9.0, 17.0) * sz;
        let roll = rng.f();
        let kind = match style {
            "conifer" => 0, "broadleaf" => 1, "palm" => 2,
            _ => if lat < 27.0 { if roll < 0.5 { 2 } else { 1 } } else if lat < 42.0 { if roll < 0.2 { 0 } else { 1 } } else if roll < 0.6 { 0 } else { 1 },
        };
        let g = cx.h(q.0, q.1) - cx.base;
        let base_col = match kind { 0 => hex("#2f6343"), 1 => hex("#4b7d36"), _ => hex("#5b8c3a") };
        let col = scale(base_col, rng.range(0.85, 1.12) as f32);
        tree(m, w(q.0, q.1, g), hgt, kind, col, trunk, rng.f() * 6.28);
        n += 1;
    }
    cx.log.push(format!("trees: {n} (spacing {:.1} m)", spacing));
}

pub fn tree(m: &mut Mesh, p: V3, h: f64, kind: u8, col: [f32; 3], trunk: [f32; 3], rot: f64) {
    let sides = 6;
    match kind {
        0 => { // conifer: one tall cone
            m.block(p, rot, 0.45, 0.45, h * 0.3, trunk, trunk);
            let r = h * 0.24; let base = add(p, [0.0, h * 0.18, 0.0]); let apex = add(p, [0.0, h, 0.0]);
            let ring: Vec<V3> = (0..sides).map(|i| { let a = rot + i as f64 / sides as f64 * 6.283; add(base, [a.cos() * r, 0.0, a.sin() * r]) }).collect();
            for i in 0..sides { let (a, b) = (ring[i], ring[(i + 1) % sides]); let mid = mul(add(a, b), 0.5); m.tri(a, b, apex, norm(sub(mid, add(base, [0.0, -h * 0.3, 0.0]))), col); m.tri(a, b, base, [0.0, -1.0, 0.0], scale(col, 0.7)); }
        }
        1 => { // broadleaf: faceted blob
            m.block(p, rot, 0.5, 0.5, h * 0.45, trunk, trunk);
            let r = h * 0.3; let c = add(p, [0.0, h * 0.62, 0.0]);
            let top = add(c, [0.0, r * 1.05, 0.0]); let bot = add(c, [0.0, -r * 0.75, 0.0]);
            let ring: Vec<V3> = (0..sides).map(|i| { let a = rot + i as f64 / sides as f64 * 6.283; add(c, [a.cos() * r, 0.0, a.sin() * r]) }).collect();
            for i in 0..sides { let (a, b) = (ring[i], ring[(i + 1) % sides]); let mid = mul(add(a, b), 0.5);
                m.tri(a, b, top, norm(add(sub(mid, c), [0.0, r * 0.6, 0.0])), col); m.tri(a, b, bot, norm(add(sub(mid, c), [0.0, -r * 0.6, 0.0])), scale(col, 0.8)); }
        }
        _ => { // palm
            m.block(p, rot, 0.4, 0.4, h * 0.85, trunk, trunk);
            let top = add(p, [0.0, h * 0.85, 0.0]);
            for i in 0..6 {
                let a = rot + i as f64 / 6.0 * 6.283; let d = [a.cos(), 0.0, a.sin()];
                let tip = add(add(top, mul(d, h * 0.38)), [0.0, -h * 0.18, 0.0]);
                let side = mul([-d[2], 0.0, d[0]], h * 0.08);
                let mid = add(add(top, mul(d, h * 0.18)), [0.0, h * 0.04, 0.0]);
                m.tri(top, add(mid, side), tip, [0.0, 1.0, 0.0], col); m.tri(top, sub(mid, side), tip, [0.0, 1.0, 0.0], col);
                m.tri(top, add(mid, side), tip, [0.0, -1.0, 0.0], scale(col, 0.7)); m.tri(top, sub(mid, side), tip, [0.0, -1.0, 0.0], scale(col, 0.7));
            }
        }
    }
}

// ---------------------------------------------------------------- water, roads, parking

pub fn water_areas(cx: &Ctx) -> Vec<(Vec<P2>, Vec<Vec<P2>>)> {
    cx.osm.areas.iter().filter(|a| a.tag("natural") == Some("water") || a.tags.contains_key("water") || matches!(a.tag("landuse"), Some("reservoir") | Some("basin"))
        || matches!(a.tag("waterway"), Some("riverbank") | Some("dock")) || a.tag("leisure") == Some("swimming_pool"))
        .flat_map(|a| a.outer.iter().enumerate().map(|(i, r)| (ccw(&clip_rect(&ccw(r), cx.ext.0, cx.ext.1, cx.ext.2, cx.ext.3)), if i == 0 { a.inner.iter().map(|h| ccw(h)).collect() } else { vec![] })).collect::<Vec<_>>())
        .filter(|(r, _)| r.len() >= 3).collect()
}

/// Lower terrain under lakes so the water surface stays visible; returns water levels.
pub fn carve_water(cx: &mut Ctx) -> Vec<f64> {
    let ws = water_areas(cx);
    let mut levels = vec![];
    for (r, holes) in &ws {
        let mut hs: Vec<f64> = resample(r, 6.0).iter().map(|p| cx.hf.sample(p.0, p.1)).collect();
        hs.sort_by(|a, b| a.partial_cmp(b).unwrap());
        let lvl = hs.get(hs.len() / 8).copied().unwrap_or(0.0);
        levels.push(lvl);
        let (mut x0, mut y0, mut x1, mut y1) = (f64::MAX, f64::MAX, f64::MIN, f64::MIN);
        for p in r { x0 = x0.min(p.0); y0 = y0.min(p.1); x1 = x1.max(p.0); y1 = y1.max(p.1); }
        let hf = &mut cx.hf;
        let i0 = ((x0 - hf.x0) / hf.res).floor().max(0.0) as usize; let i1 = (((x1 - hf.x0) / hf.res).ceil().max(0.0) as usize).min(hf.nx - 1);
        let j0 = ((y0 - hf.n0) / hf.res).floor().max(0.0) as usize; let j1 = (((y1 - hf.n0) / hf.res).ceil().max(0.0) as usize).min(hf.ny - 1);
        for j in j0..=j1 { for i in i0..=i1 {
            let p = (hf.x0 + i as f64 * hf.res, hf.n0 + j as f64 * hf.res);
            if point_in_poly(p, r) && !holes.iter().any(|h| point_in_poly(p, h)) { let k = j * hf.nx + i; hf.h[k] = hf.h[k].min((lvl - 1.2) as f32); }
        } }
    }
    levels
}

pub fn water(cx: &Ctx, m: &mut Mesh, levels: &[f64]) {
    let ws = water_areas(cx);
    for ((r, holes), lvl) in ws.iter().zip(levels) {
        let col = hex(&cx.cfg.colors.water);
        let (pts, idx) = triangulate(r, holes);
        let y = lvl - cx.base - 0.3;
        for t in idx.chunks(3) { if t.len() == 3 { let (a, b, c) = (pts[t[0]], pts[t[1]], pts[t[2]]); m.tri(w(a.0, a.1, y), w(b.0, b.1, y), w(c.0, c.1, y), [0.0, 1.0, 0.0], col); } }
    }
    // sea
    if let Some(lvl) = cx.sea {
        let y = lvl - cx.base + 0.25;
        let (x0, n0, x1, n1) = cx.ext;
        let mut acc = [0f32; 3]; let mut k = 0.0;
        let mut yy = n0; while yy < n1 { let mut xx = x0; while xx < x1 { if cx.hf.sample(xx, yy) < -1.0 { let c = cx.sat(xx, yy, 3.0); for i in 0..3 { acc[i] += c[i]; } k += 1.0; } xx += 40.0; } yy += 40.0; }
        let _ = k; let col = hex(&cx.cfg.colors.water);
        m.up_quad(w(x0, n0, y), w(x1, n0, y), w(x1, n1, y), w(x0, n1, y), col);
    }
}

pub fn roads(cx: &Ctx, m: &mut Mesh) {
    let lap: HashSet<i64> = cx.cfg.raceway_way_ids.iter().chain(cx.cfg.pit_lane_way_ids.iter()).copied().collect();
    let mut ways: Vec<&Way> = cx.osm.ways.values().filter(|w| w.tags.contains_key("highway") && !lap.contains(&w.id)).collect();
    ways.sort_by_key(|w| w.id);
    for wy in ways {
        let hw = wy.tag("highway").unwrap();
        if hw == "raceway" { continue; }
        if wy.tag("tunnel").map(|t| t != "no").unwrap_or(false) || wy.tag("area") == Some("yes") { continue; }
        let width = match hw {
            "motorway" => 14.0, "trunk" => 12.0, "primary" => 10.0, "secondary" => 9.0, "tertiary" => 8.0,
            "residential" | "unclassified" => 6.5, "living_street" => 5.0, "service" => 4.5, "pedestrian" => 5.0,
            h if h.ends_with("_link") => 6.0, "track" => 3.0, "footway" | "path" | "cycleway" | "bridleway" | "steps" => 2.0,
            _ => continue,
        } * wy.tag("lanes").and_then(|l| l.parse::<f64>().ok()).map(|l| (l / 2.0).clamp(1.0, 2.5)).unwrap_or(1.0);
        let pts = resample(&wy.pts, 4.0);
        if pts.iter().all(|p| !cx.inside(*p)) { continue; }
        let mut acc = [0f32; 3]; let mut k = 0.0f32;
        for p in pts.iter().step_by(3) { if cx.inside(*p) { let c = cx.sat(p.0, p.1, 1.0); for i in 0..3 { acc[i] += c[i]; } k += 1.0; } }
        let _ = acc; let col = if width < 3.0 { hex("#c4c0b5") } else { hex("#8d8f93") };
        let bridge = wy.tag("bridge").map(|b| b != "no").unwrap_or(false);
        let n = pts.len();
        let (h0, h1) = (cx.h(pts[0].0, pts[0].1), cx.h(pts[n - 1].0, pts[n - 1].1));
        let lift = if width < 3.0 { 0.06 } else { 0.1 };
        for i in 0..n - 1 {
            let (a, b) = (pts[i], pts[i + 1]);
            if !cx.inside(a) || !cx.inside(b) { continue; }
            if cx.track_dist(a) < -1.0 && cx.track_dist(b) < -1.0 && !bridge { continue; }
            let d = (b.0 - a.0, b.1 - a.1); let l = (d.0 * d.0 + d.1 * d.1).sqrt().max(1e-9); let pp = (-d.1 / l * width / 2.0, d.0 / l * width / 2.0);
            let ha = if bridge { (h0 + (h1 - h0) * i as f64 / n as f64).max(cx.h(a.0, a.1)) } else { cx.h(a.0, a.1) } - cx.base + lift;
            let hb = if bridge { (h0 + (h1 - h0) * (i + 1) as f64 / n as f64).max(cx.h(b.0, b.1)) } else { cx.h(b.0, b.1) } - cx.base + lift;
            m.up_quad(w(a.0 - pp.0, a.1 - pp.1, ha), w(b.0 - pp.0, b.1 - pp.1, hb), w(b.0 + pp.0, b.1 + pp.1, hb), w(a.0 + pp.0, a.1 + pp.1, ha), col);
        }
    }
}

pub fn parking(cx: &mut Ctx, m: &mut Mesh, cars: &mut Mesh) {
    let mut rng = Rng::new(7);
    let palette = [("#f2f2f2", 26), ("#1c1c1e", 20), ("#7d8186", 17), ("#c0c3c7", 14), ("#1f4e9c", 9), ("#b3191f", 8), ("#3d5a3a", 2), ("#8a6d4b", 2), ("#e3b505", 2)];
    let tot: i32 = palette.iter().map(|p| p.1).sum();
    let mut ncars = 0;
    let parks: Vec<Area> = cx.osm.areas.iter().filter(|a| a.tag("amenity") == Some("parking") && !matches!(a.tag("parking"), Some("multi-storey") | Some("underground"))).cloned().collect();
    for a in parks {
        for r in &a.outer {
            let r = ccw(&clip_rect(&ccw(r), cx.ext.0, cx.ext.1, cx.ext.2, cx.ext.3));
            if r.len() < 3 || !cx.inside(centroid(&r)) { continue; }
            let col = hex("#9d9e9c");
            let _ = (&col, &m); // surface comes from the ground classes (paved), so it can never cover the track
            // cars, aligned with the longest edge
            let area = signed_area(&r);
            if area > 60000.0 || ncars >= cx.cfg.build.max_cars { continue; }
            let mut best = (0.0, 0.0);
            for i in 0..r.len() { let (p, q) = (r[i], r[(i + 1) % r.len()]); let l = dist(p, q); if l > best.0 { best = (l, (q.1 - p.1).atan2(q.0 - p.0)); } }
            let ang = best.1; let (s, c) = ang.sin_cos();
            let cen = centroid(&r);
            let ext = r.iter().map(|p| dist(*p, cen)).fold(0.0, f64::max);
            let mut v = -ext; let mut row = 0;
            while v < ext {
                let mut u = -ext;
                while u < ext {
                    let q = (cen.0 + u * c - v * s, cen.1 + u * s + v * c);
                    if point_in_poly(q, &r) && rng.f() < 0.6 && cx.track_dist(q) > cx.cfg.build.barrier_offset.unwrap_or(if cx.street { 4.0 } else { 11.0 }) + 5.0 && ncars < cx.cfg.build.max_cars {
                        let mut pick = (rng.f() * tot as f64) as i32; let mut cc = palette[0].0;
                        for (h, wgt) in palette { if pick < wgt { cc = h; break; } pick -= wgt; }
                        let col = hex(cc);
                        let g = cx.h(q.0, q.1) - cx.base + 0.08;
                        cars.block(w(q.0, q.1, g), ang + std::f64::consts::FRAC_PI_2, 4.4, 1.8, 0.8, col, col);
                        cars.block(w(q.0, q.1, g + 0.8), ang + std::f64::consts::FRAC_PI_2, 2.4, 1.6, 0.55, scale(col, 0.75), col);
                        ncars += 1;
                    }
                    u += 2.6;
                }
                row += 1; v += if row % 2 == 0 { 7.0 } else { 5.2 };
            }
        }
    }
    cx.log.push(format!("parked cars: {ncars}"));
}

// ---------------------------------------------------------------- landmarks

pub fn landmarks(cx: &Ctx, m: &mut Mesh) {
    for l in &cx.cfg.build.landmarks {
        let q = cx.proj.fwd(l.at[0], l.at[1]);
        let g = cx.h(q.0, q.1) - cx.base;
        let col = hex(&l.color); let col2 = l.color2.as_deref().map(hex).unwrap_or(scale(col, 0.85));
        let [a, b, h] = l.size; let yaw = l.rotation_deg.to_radians();
        let c = w(q.0, q.1, g);
        match l.shape.as_str() {
            "tower" => { m.block(c, yaw, a, b, h, col, col2); m.block(add(c, [0.0, h, 0.0]), yaw, a * 1.6, b * 1.6, h * 0.08, col2, col2); }
            "cylinder" | "sphere" => {
                let segs = 16; let rx = a / 2.0; let rz = b / 2.0;
                if l.shape == "cylinder" {
                    for i in 0..segs { let (t0, t1) = (i as f64 / segs as f64 * 6.283, (i + 1) as f64 / segs as f64 * 6.283);
                        let p0 = add(c, [t0.cos() * rx, 0.0, t0.sin() * rz]); let p1 = add(c, [t1.cos() * rx, 0.0, t1.sin() * rz]);
                        m.quad(p0, p1, add(p1, [0.0, h, 0.0]), add(p0, [0.0, h, 0.0]), [((t0 + t1) / 2.0).cos(), 0.0, ((t0 + t1) / 2.0).sin()], col);
                        m.tri(add(c, [0.0, h, 0.0]), add(p0, [0.0, h, 0.0]), add(p1, [0.0, h, 0.0]), [0.0, 1.0, 0.0], col2); }
                } else {
                    let cen = add(c, [0.0, h / 2.0, 0.0]); let ry = h / 2.0; let st = 8;
                    let pt = |i: usize, j: usize| { let th = i as f64 / segs as f64 * 6.283; let ph = j as f64 / st as f64 * 3.1416; add(cen, [ph.sin() * th.cos() * rx, -ph.cos() * ry, ph.sin() * th.sin() * rz]) };
                    for i in 0..segs { for j in 0..st { let (p0, p1, p2, p3) = (pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)); let mid = mul(add(p0, p2), 0.5);
                        m.quad(p0, p1, p2, p3, sub(mid, cen), if j % 2 == 0 { col } else { col2 }); } }
                }
            }
            "wheel" => {
                let r = h / 2.0; let hub = add(c, [0.0, r + 2.0, 0.0]); let (s, co) = yaw.sin_cos(); let segs = 32;
                for k in 0..2 { m.block(add(c, [co * (k as f64 - 0.5) * r * 0.9, 0.0, -s * (k as f64 - 0.5) * r * 0.9]), yaw, 1.0, 1.0, r + 2.0, col2, col2); }
                for i in 0..segs { let t0 = i as f64 / segs as f64 * 6.283; let t1 = (i + 1) as f64 / segs as f64 * 6.283;
                    let p0 = add(hub, [co * t0.cos() * r, t0.sin() * r, -s * t0.cos() * r]); let p1 = add(hub, [co * t1.cos() * r, t1.sin() * r, -s * t1.cos() * r]);
                    m.wall(p0, p1, 0.8, 0.8, col, col);
                    if i % 4 == 0 { m.wall(hub, p0, 0.25, 0.25, col2, col2); m.block(p0, yaw, 1.6, 2.2, 2.0, col2, col2); } }
            }
            _ => m.block(c, yaw, a, b, h, col, col2),
        }
    }
}
