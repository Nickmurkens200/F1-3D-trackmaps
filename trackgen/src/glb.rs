//! Minimal glTF 2.0 binary writer: one node + mesh per layer, vertex colours, one material per layer kind.
use crate::mesh::Mesh;
use anyhow::Result;
use serde_json::{json, Value};
use std::path::Path;

pub struct Layer { pub name: String, pub mesh: Mesh, pub material: usize }

pub fn write(path: &Path, layers: &[Layer], extras: Value) -> Result<()> {
    let mut bin: Vec<u8> = vec![];
    let mut views = vec![]; let mut accs = vec![]; let mut meshes = vec![]; let mut nodes = vec![];
    let pad = |b: &mut Vec<u8>| while b.len() % 4 != 0 { b.push(0) };
    for (li, l) in layers.iter().enumerate() {
        let m = &l.mesh;
        if m.idx.is_empty() { continue; }
        let mut mn = [f32::MAX; 3]; let mut mx = [f32::MIN; 3];
        for p in &m.pos { for k in 0..3 { mn[k] = mn[k].min(p[k]); mx[k] = mx[k].max(p[k]); } }
        let mut push_view = |bytes: &[u8], target: u32, bin: &mut Vec<u8>| -> usize {
            pad(bin);
            let off = bin.len();
            bin.extend_from_slice(bytes);
            views.push(json!({"buffer":0,"byteOffset":off,"byteLength":bytes.len(),"target":target}));
            views.len() - 1
        };
        let f32s = |v: &Vec<[f32; 3]>| -> Vec<u8> { v.iter().flat_map(|p| p.iter().flat_map(|x| x.to_le_bytes())).collect() };
        let vp = push_view(&f32s(&m.pos), 34962, &mut bin);
        let vn = push_view(&f32s(&m.nrm), 34962, &mut bin);
        let cb: Vec<u8> = m.col.iter().flat_map(|c| c.iter().copied()).collect();
        let vc = push_view(&cb, 34962, &mut bin);
        let ib: Vec<u8> = m.idx.iter().flat_map(|i| i.to_le_bytes()).collect();
        let vi = push_view(&ib, 34963, &mut bin);
        let n = m.pos.len();
        let a0 = accs.len();
        accs.push(json!({"bufferView":vp,"componentType":5126,"count":n,"type":"VEC3","min":mn,"max":mx}));
        accs.push(json!({"bufferView":vn,"componentType":5126,"count":n,"type":"VEC3"}));
        accs.push(json!({"bufferView":vc,"componentType":5121,"normalized":true,"count":n,"type":"VEC4"}));
        accs.push(json!({"bufferView":vi,"componentType":5125,"count":m.idx.len(),"type":"SCALAR"}));
        meshes.push(json!({"name":l.name,"primitives":[{"attributes":{"POSITION":a0,"NORMAL":a0+1,"COLOR_0":a0+2},"indices":a0+3,"material":l.material,"mode":4}]}));
        nodes.push(json!({"name":l.name,"mesh":meshes.len()-1}));
        let _ = li;
    }
    pad(&mut bin);
    let materials = json!([
        {"name":"Matte","pbrMetallicRoughness":{"baseColorFactor":[1,1,1,1],"metallicFactor":0.0,"roughnessFactor":0.95}},
        {"name":"Water","pbrMetallicRoughness":{"baseColorFactor":[1,1,1,1],"metallicFactor":0.0,"roughnessFactor":0.25}},
        {"name":"Glass","pbrMetallicRoughness":{"baseColorFactor":[1,1,1,1],"metallicFactor":0.3,"roughnessFactor":0.3}}
    ]);
    let root: Vec<usize> = (0..nodes.len()).collect();
    let doc = json!({
        "asset":{"version":"2.0","generator":"trackgen (F1-3D-trackmaps)","copyright":"Map data © OpenStreetMap contributors (ODbL); elevation: AWS Terrain Tiles; colours measured from Esri World Imagery","extras":extras},
        "scene":0,
        "scenes":[{"name":"Track","nodes":[root.len()]}],
        "nodes": nodes.into_iter().chain(std::iter::once(json!({"name":"Track","children":root}))).collect::<Vec<Value>>(),
        "meshes":meshes,"materials":materials,"accessors":accs,"bufferViews":views,
        "buffers":[{"byteLength":bin.len()}]
    });
    let mut js = serde_json::to_vec(&doc)?;
    while js.len() % 4 != 0 { js.push(b' '); }
    let total = 12 + 8 + js.len() + 8 + bin.len();
    let mut out = Vec::with_capacity(total);
    out.extend_from_slice(b"glTF"); out.extend_from_slice(&2u32.to_le_bytes()); out.extend_from_slice(&(total as u32).to_le_bytes());
    out.extend_from_slice(&(js.len() as u32).to_le_bytes()); out.extend_from_slice(b"JSON"); out.extend_from_slice(&js);
    out.extend_from_slice(&(bin.len() as u32).to_le_bytes()); out.extend_from_slice(b"BIN\0"); out.extend_from_slice(&bin);
    std::fs::write(path, out)?;
    Ok(())
}
