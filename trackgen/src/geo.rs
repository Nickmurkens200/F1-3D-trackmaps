use std::f64::consts::PI;

pub const M_PER_DEG_LAT: f64 = 110_574.0;

/// Local equirectangular projection in metres: x = east, n = north.
#[derive(Clone, Copy)]
pub struct Proj { pub lat0: f64, pub lon0: f64, kx: f64 }
impl Proj {
    pub fn new(lat0: f64, lon0: f64) -> Proj { Proj { lat0, lon0, kx: 111_320.0 * lat0.to_radians().cos() } }
    pub fn fwd(&self, lat: f64, lon: f64) -> (f64, f64) { ((lon - self.lon0) * self.kx, (lat - self.lat0) * M_PER_DEG_LAT) }
    pub fn inv(&self, x: f64, n: f64) -> (f64, f64) { (self.lat0 + n / M_PER_DEG_LAT, self.lon0 + x / self.kx) }
}

/// Fractional web-mercator tile coordinates.
pub fn tile_xy(lat: f64, lon: f64, z: u32) -> (f64, f64) {
    let n = (1u64 << z) as f64;
    let x = (lon + 180.0) / 360.0 * n;
    let lr = lat.to_radians();
    let y = (1.0 - (lr.tan() + 1.0 / lr.cos()).ln() / PI) / 2.0 * n;
    (x, y)
}

/// A pixel mosaic of web-mercator tiles.
pub struct Mosaic<T> { pub z: u32, pub px0: f64, pub py0: f64, pub w: usize, pub h: usize, pub data: Vec<T> }
impl<T: Copy> Mosaic<T> {
    pub fn pix(&self, lat: f64, lon: f64) -> (f64, f64) {
        let (tx, ty) = tile_xy(lat, lon, self.z);
        (tx * 256.0 - self.px0, ty * 256.0 - self.py0)
    }
    pub fn at(&self, x: i64, y: i64) -> T {
        let xi = x.clamp(0, self.w as i64 - 1) as usize;
        let yi = y.clamp(0, self.h as i64 - 1) as usize;
        self.data[yi * self.w + xi]
    }
}
impl Mosaic<f32> {
    pub fn bilinear(&self, lat: f64, lon: f64) -> f32 {
        let (x, y) = self.pix(lat, lon);
        let (x, y) = (x - 0.5, y - 0.5);
        let (x0, y0) = (x.floor(), y.floor());
        let (fx, fy) = ((x - x0) as f32, (y - y0) as f32);
        let (xi, yi) = (x0 as i64, y0 as i64);
        let a = self.at(xi, yi); let b = self.at(xi + 1, yi);
        let c = self.at(xi, yi + 1); let d = self.at(xi + 1, yi + 1);
        (a * (1.0 - fx) + b * fx) * (1.0 - fy) + (c * (1.0 - fx) + d * fx) * fy
    }
}
impl Mosaic<[u8; 3]> {
    /// Mean colour in a square footprint of `r` pixels around the location.
    pub fn mean(&self, lat: f64, lon: f64, r: i64) -> [f32; 3] {
        let (x, y) = self.pix(lat, lon);
        let (xi, yi) = (x as i64, y as i64);
        let step = (r / 3).max(1);
        let mut acc = [0f32; 3];
        let mut cnt = 0f32;
        let mut dy = -r;
        while dy <= r {
            let mut dx = -r;
            while dx <= r {
                let p = self.at(xi + dx, yi + dy);
                acc[0] += p[0] as f32; acc[1] += p[1] as f32; acc[2] += p[2] as f32;
                cnt += 1.0;
                dx += step;
            }
            dy += step;
        }
        [acc[0] / cnt / 255.0, acc[1] / cnt / 255.0, acc[2] / cnt / 255.0]
    }
}

/// Regular height grid in local metres.
pub struct Heightfield { pub x0: f64, pub n0: f64, pub res: f64, pub nx: usize, pub ny: usize, pub h: Vec<f32> }
impl Heightfield {
    pub fn idx(&self, i: usize, j: usize) -> usize { j * self.nx + i }
    pub fn sample(&self, x: f64, n: f64) -> f64 {
        let fx = ((x - self.x0) / self.res).clamp(0.0, (self.nx - 1) as f64 - 1e-6);
        let fy = ((n - self.n0) / self.res).clamp(0.0, (self.ny - 1) as f64 - 1e-6);
        let (i, j) = (fx.floor() as usize, fy.floor() as usize);
        let (tx, ty) = ((fx - i as f64) as f32, (fy - j as f64) as f32);
        let i1 = (i + 1).min(self.nx - 1);
        let j1 = (j + 1).min(self.ny - 1);
        let a = self.h[self.idx(i, j)]; let b = self.h[self.idx(i1, j)];
        let c = self.h[self.idx(i, j1)]; let d = self.h[self.idx(i1, j1)];
        ((a * (1.0 - tx) + b * tx) * (1.0 - ty) + (c * (1.0 - tx) + d * tx) * ty) as f64
    }
    pub fn grad(&self, x: f64, n: f64) -> (f64, f64) {
        let e = self.res;
        ((self.sample(x + e, n) - self.sample(x - e, n)) / (2.0 * e), (self.sample(x, n + e) - self.sample(x, n - e)) / (2.0 * e))
    }
}

pub type P2 = (f64, f64);

pub fn dist(a: P2, b: P2) -> f64 { ((a.0 - b.0).powi(2) + (a.1 - b.1).powi(2)).sqrt() }

pub fn polyline_len(p: &[P2]) -> f64 { p.windows(2).map(|w| dist(w[0], w[1])).sum() }

/// Resample a polyline at (approximately) constant spacing, keeping both ends.
pub fn resample(p: &[P2], step: f64) -> Vec<P2> {
    if p.len() < 2 { return p.to_vec(); }
    let total = polyline_len(p);
    let n = ((total / step).round() as usize).max(1);
    let st = total / n as f64;
    let mut out = vec![p[0]];
    let mut seg = 0usize;
    let mut seg_start = 0.0;
    for k in 1..n {
        let d = k as f64 * st;
        while seg < p.len() - 2 && seg_start + dist(p[seg], p[seg + 1]) < d {
            seg_start += dist(p[seg], p[seg + 1]);
            seg += 1;
        }
        let l = dist(p[seg], p[seg + 1]).max(1e-9);
        let t = ((d - seg_start) / l).clamp(0.0, 1.0);
        out.push((p[seg].0 + (p[seg + 1].0 - p[seg].0) * t, p[seg].1 + (p[seg + 1].1 - p[seg].1) * t));
    }
    out.push(*p.last().unwrap());
    out
}

/// Signed area (positive = counter-clockwise in x/north plane).
pub fn signed_area(r: &[P2]) -> f64 {
    let mut a = 0.0;
    for i in 0..r.len() {
        let (p, q) = (r[i], r[(i + 1) % r.len()]);
        a += p.0 * q.1 - q.0 * p.1;
    }
    a / 2.0
}

pub fn point_in_poly(p: P2, r: &[P2]) -> bool {
    let mut inside = false;
    let mut j = r.len() - 1;
    for i in 0..r.len() {
        let (a, b) = (r[i], r[j]);
        if (a.1 > p.1) != (b.1 > p.1) && p.0 < (b.0 - a.0) * (p.1 - a.1) / (b.1 - a.1 + 1e-12) + a.0 { inside = !inside; }
        j = i;
    }
    inside
}

pub fn centroid(r: &[P2]) -> P2 {
    let n = r.len() as f64;
    (r.iter().map(|p| p.0).sum::<f64>() / n, r.iter().map(|p| p.1).sum::<f64>() / n)
}

/// Distance from point to segment.
pub fn dist_seg(p: P2, a: P2, b: P2) -> f64 {
    let (dx, dy) = (b.0 - a.0, b.1 - a.1);
    let l2 = dx * dx + dy * dy;
    let t = if l2 > 0.0 { (((p.0 - a.0) * dx + (p.1 - a.1) * dy) / l2).clamp(0.0, 1.0) } else { 0.0 };
    dist(p, (a.0 + dx * t, a.1 + dy * t))
}

/// Tiny deterministic RNG (xorshift).
pub struct Rng(u64);
impl Rng {
    pub fn new(seed: u64) -> Rng { Rng(seed.wrapping_mul(0x9E3779B97F4A7C15) | 1) }
    pub fn next(&mut self) -> u64 { let mut x = self.0; x ^= x << 13; x ^= x >> 7; x ^= x << 17; self.0 = x; x }
    pub fn f(&mut self) -> f64 { (self.next() >> 11) as f64 / (1u64 << 53) as f64 }
    pub fn range(&mut self, a: f64, b: f64) -> f64 { a + (b - a) * self.f() }
}

/// Clip a polygon ring to an axis-aligned rectangle (Sutherland–Hodgman).
pub fn clip_rect(r: &[P2], x0: f64, y0: f64, x1: f64, y1: f64) -> Vec<P2> {
    let mut out: Vec<P2> = r.to_vec();
    let edges: [(u8, f64); 4] = [(0, x0), (1, x1), (2, y0), (3, y1)];
    for (k, v) in edges {
        let inside = |p: &P2| match k { 0 => p.0 >= v, 1 => p.0 <= v, 2 => p.1 >= v, _ => p.1 <= v };
        let cut = |a: &P2, b: &P2| -> P2 { if k < 2 { let t = (v - a.0) / (b.0 - a.0); (v, a.1 + (b.1 - a.1) * t) } else { let t = (v - a.1) / (b.1 - a.1); (a.0 + (b.0 - a.0) * t, v) } };
        let inp = std::mem::take(&mut out);
        if inp.is_empty() { break; }
        for i in 0..inp.len() {
            let (a, b) = (inp[(i + inp.len() - 1) % inp.len()], inp[i]);
            match (inside(&a), inside(&b)) { (true, true) => out.push(b), (true, false) => out.push(cut(&a, &b)), (false, true) => { out.push(cut(&a, &b)); out.push(b); } _ => {} }
        }
    }
    out
}
