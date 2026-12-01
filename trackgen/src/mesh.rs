//! Simple vertex-coloured triangle mesh builder. World axes follow glTF: X east, Y up, Z south.
pub type V3 = [f64; 3];

#[derive(Default)]
pub struct Mesh { pub pos: Vec<[f32; 3]>, pub nrm: Vec<[f32; 3]>, pub col: Vec<[u8; 4]>, pub idx: Vec<u32> }

pub fn sub(a: V3, b: V3) -> V3 { [a[0] - b[0], a[1] - b[1], a[2] - b[2]] }
pub fn add(a: V3, b: V3) -> V3 { [a[0] + b[0], a[1] + b[1], a[2] + b[2]] }
pub fn mul(a: V3, s: f64) -> V3 { [a[0] * s, a[1] * s, a[2] * s] }
pub fn cross(a: V3, b: V3) -> V3 { [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]] }
pub fn dot(a: V3, b: V3) -> f64 { a[0] * b[0] + a[1] * b[1] + a[2] * b[2] }
pub fn norm(a: V3) -> V3 { let l = dot(a, a).sqrt().max(1e-12); mul(a, 1.0 / l) }

/// local (x east, n north, height) -> world
pub fn w(x: f64, n: f64, h: f64) -> V3 { [x, h, -n] }

/// sRGB 0..1 -> linear u8 RGBA (glTF COLOR_0 is linear)
pub fn lin(c: [f32; 3]) -> [u8; 4] {
    let f = |v: f32| { let v = v.clamp(0.0, 1.0); let l = if v <= 0.04045 { v / 12.92 } else { ((v + 0.055) / 1.055).powf(2.4) }; (l * 255.0 + 0.5) as u8 };
    [f(c[0]), f(c[1]), f(c[2]), 255]
}

impl Mesh {
    pub fn tris(&self) -> usize { self.idx.len() / 3 }
    pub fn vert(&mut self, p: V3, n: V3, c: [u8; 4]) -> u32 {
        self.pos.push([p[0] as f32, p[1] as f32, p[2] as f32]);
        self.nrm.push([n[0] as f32, n[1] as f32, n[2] as f32]);
        self.col.push(c);
        (self.pos.len() - 1) as u32
    }
    /// Flat triangle; winding is chosen so the face normal points along `want`.
    pub fn tri(&mut self, a: V3, b: V3, c: V3, want: V3, col: [f32; 3]) {
        let mut n = cross(sub(b, a), sub(c, a));
        if dot(n, n) < 1e-14 { return; }
        let (b, c) = if dot(n, want) < 0.0 { n = mul(n, -1.0); (c, b) } else { (b, c) };
        let n = norm(n);
        let cc = lin(col);
        let i = self.vert(a, n, cc); let j = self.vert(b, n, cc); let k = self.vert(c, n, cc);
        self.idx.extend_from_slice(&[i, j, k]);
    }
    /// Flat quad a-b-c-d (in order around the edge).
    pub fn quad(&mut self, a: V3, b: V3, c: V3, d: V3, want: V3, col: [f32; 3]) {
        let mut n = cross(sub(c, a), sub(d, b));
        if dot(n, n) < 1e-14 { n = cross(sub(b, a), sub(c, a)); }
        if dot(n, n) < 1e-14 { return; }
        let flip = dot(n, want) < 0.0;
        let n = norm(if flip { mul(n, -1.0) } else { n });
        let cc = lin(col);
        let i = self.vert(a, n, cc); let j = self.vert(b, n, cc); let k = self.vert(c, n, cc); let l = self.vert(d, n, cc);
        if flip { self.idx.extend_from_slice(&[i, k, j, i, l, k]); } else { self.idx.extend_from_slice(&[i, j, k, i, k, l]); }
    }
    pub fn up_quad(&mut self, a: V3, b: V3, c: V3, d: V3, col: [f32; 3]) { self.quad(a, b, c, d, [0.0, 1.0, 0.0], col) }

    /// Box along a base segment a->b (heights at a/b are the bottom), `t` thick, `h` tall.
    pub fn wall(&mut self, a: V3, b: V3, t: f64, h: f64, col: [f32; 3], top: [f32; 3]) {
        let d = sub(b, a);
        let side = norm([-d[2], 0.0, d[0]]);
        let o = mul(side, t / 2.0);
        let up = [0.0, h, 0.0];
        let (a0, a1, b0, b1) = (sub(a, o), add(a, o), sub(b, o), add(b, o));
        let (a0t, a1t, b0t, b1t) = (add(a0, up), add(a1, up), add(b0, up), add(b1, up));
        self.quad(a0, b0, b0t, a0t, mul(side, -1.0), col);
        self.quad(a1, b1, b1t, a1t, side, col);
        self.quad(a0t, b0t, b1t, a1t, [0.0, 1.0, 0.0], top);
        let dn = norm(d);
        self.quad(a0, a1, a1t, a0t, mul(dn, -1.0), col);
        self.quad(b0, b1, b1t, b0t, dn, col);
    }
    /// Axis-aligned-in-plan box rotated by `yaw` (radians), base centre `c`, size (len, wid, height).
    pub fn block(&mut self, c: V3, yaw: f64, len: f64, wid: f64, h: f64, col: [f32; 3], roof: [f32; 3]) {
        let (s, co) = yaw.sin_cos();
        let ax = [co * len / 2.0, 0.0, -s * len / 2.0];
        let ay = [s * wid / 2.0, 0.0, co * wid / 2.0];
        let p = |i: f64, j: f64, y: f64| add(add(add(c, mul(ax, i)), mul(ay, j)), [0.0, y, 0.0]);
        let cs = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)];
        for k in 0..4 {
            let (i0, j0) = cs[k]; let (i1, j1) = cs[(k + 1) % 4];
            let out = norm(add(mul(ax, i0 + i1), mul(ay, j0 + j1)));
            self.quad(p(i0, j0, 0.0), p(i1, j1, 0.0), p(i1, j1, h), p(i0, j0, h), out, col);
        }
        self.quad(p(-1.0, -1.0, h), p(1.0, -1.0, h), p(1.0, 1.0, h), p(-1.0, 1.0, h), [0.0, 1.0, 0.0], roof);
    }
    pub fn append(&mut self, o: &Mesh) {
        let base = self.pos.len() as u32;
        self.pos.extend_from_slice(&o.pos); self.nrm.extend_from_slice(&o.nrm); self.col.extend_from_slice(&o.col);
        self.idx.extend(o.idx.iter().map(|i| i + base));
    }
}
