//! Parse OSM API JSON into simple local-coordinate features.
use crate::geo::{Proj, P2};
use anyhow::Result;
use serde_json::Value;
use std::collections::HashMap;
use std::path::PathBuf;

pub type Tags = HashMap<String, String>;

#[derive(Clone)]
pub struct Way { pub id: i64, pub tags: Tags, pub nodes: Vec<i64>, pub pts: Vec<P2> }
impl Way {
    pub fn tag(&self, k: &str) -> Option<&str> { self.tags.get(k).map(|s| s.as_str()) }
    pub fn closed(&self) -> bool { self.nodes.len() > 3 && self.nodes.first() == self.nodes.last() }
}

#[derive(Clone)]
pub struct Area { pub id: i64, pub tags: Tags, pub outer: Vec<Vec<P2>>, pub inner: Vec<Vec<P2>> }
impl Area {
    pub fn tag(&self, k: &str) -> Option<&str> { self.tags.get(k).map(|s| s.as_str()) }
}

pub struct Node { pub id: i64, pub tags: Tags, pub p: P2 }

pub struct Osm { pub ways: HashMap<i64, Way>, pub areas: Vec<Area>, pub nodes: Vec<Node> }

fn tags_of(v: &Value) -> Tags {
    v.get("tags").and_then(|t| t.as_object()).map(|o| o.iter().map(|(k, v)| (k.clone(), v.as_str().unwrap_or("").to_string())).collect()).unwrap_or_default()
}

fn is_area_way(t: &Tags) -> bool {
    if t.get("area").map(|s| s == "yes").unwrap_or(false) { return true; }
    if t.contains_key("highway") || t.contains_key("barrier") || t.contains_key("railway") { return false; }
    ["building", "landuse", "natural", "amenity", "leisure", "water", "waterway", "man_made", "landcover", "surface", "area:highway", "place", "tourism", "parking"]
        .iter().any(|k| t.contains_key(*k))
}

/// Join member ways into closed rings (by node ids).
fn join_rings(mut segs: Vec<Vec<i64>>) -> Vec<Vec<i64>> {
    let mut rings = vec![];
    while let Some(mut cur) = segs.pop() {
        loop {
            if cur.len() > 2 && cur.first() == cur.last() { break; }
            let last = *cur.last().unwrap();
            let first = cur[0];
            let mut found = false;
            for i in 0..segs.len() {
                let s = &segs[i];
                if s[0] == last { let s = segs.remove(i); cur.extend_from_slice(&s[1..]); found = true; break; }
                if *s.last().unwrap() == last { let mut s = segs.remove(i); s.reverse(); cur.extend_from_slice(&s[1..]); found = true; break; }
                if *s.last().unwrap() == first { let mut s = segs.remove(i); s.extend_from_slice(&cur[1..]); cur = s; found = true; break; }
                if s[0] == first { let mut s = segs.remove(i); s.reverse(); s.extend_from_slice(&cur[1..]); cur = s; found = true; break; }
            }
            if !found { break; }
        }
        if cur.len() > 3 && cur.first() == cur.last() { rings.push(cur); }
    }
    rings
}

pub fn load(files: &[PathBuf], proj: &Proj) -> Result<Osm> {
    let mut node_pos: HashMap<i64, P2> = HashMap::new();
    let mut nodes = vec![];
    let mut raw_ways: HashMap<i64, (Tags, Vec<i64>)> = HashMap::new();
    let mut rels: HashMap<i64, (Tags, Vec<(String, i64, String)>)> = HashMap::new();
    for f in files {
        let v: Value = serde_json::from_slice(&std::fs::read(f)?)?;
        let Some(els) = v.get("elements").and_then(|e| e.as_array()) else { continue };
        for e in els {
            let id = e["id"].as_i64().unwrap_or(0);
            match e["type"].as_str().unwrap_or("") {
                "node" => {
                    let (lat, lon) = (e["lat"].as_f64().unwrap_or(0.0), e["lon"].as_f64().unwrap_or(0.0));
                    let p = proj.fwd(lat, lon);
                    if !node_pos.contains_key(&id) {
                        let t = tags_of(e);
                        if !t.is_empty() { nodes.push(Node { id, tags: t, p }); }
                    }
                    node_pos.insert(id, p);
                }
                "way" => {
                    let nd: Vec<i64> = e["nodes"].as_array().map(|a| a.iter().filter_map(|x| x.as_i64()).collect()).unwrap_or_default();
                    raw_ways.insert(id, (tags_of(e), nd));
                }
                "relation" => {
                    let m = e["members"].as_array().map(|a| a.iter().map(|m| (m["type"].as_str().unwrap_or("").to_string(), m["ref"].as_i64().unwrap_or(0), m["role"].as_str().unwrap_or("").to_string())).collect()).unwrap_or_default();
                    rels.insert(id, (tags_of(e), m));
                }
                _ => {}
            }
        }
    }
    let mut ways = HashMap::new();
    for (id, (tags, nd)) in &raw_ways {
        let pts: Vec<P2> = nd.iter().filter_map(|n| node_pos.get(n).copied()).collect();
        if pts.len() < 2 || pts.len() != nd.len() { continue; }
        ways.insert(*id, Way { id: *id, tags: tags.clone(), nodes: nd.clone(), pts });
    }
    let mut areas = vec![];
    for w in ways.values() {
        if w.closed() && is_area_way(&w.tags) {
            areas.push(Area { id: w.id, tags: w.tags.clone(), outer: vec![w.pts.clone()], inner: vec![] });
        }
    }
    for (id, (tags, mem)) in &rels {
        if tags.get("type").map(|s| s != "multipolygon").unwrap_or(true) { continue; }
        let mut outer = vec![]; let mut inner = vec![];
        for (t, r, role) in mem {
            if t != "way" { continue; }
            if let Some((_, nd)) = raw_ways.get(r) { if role == "inner" { inner.push(nd.clone()) } else { outer.push(nd.clone()) } }
        }
        let conv = |rings: Vec<Vec<i64>>| -> Vec<Vec<P2>> {
            rings.into_iter().filter_map(|r| { let p: Vec<P2> = r.iter().filter_map(|n| node_pos.get(n).copied()).collect(); if p.len() == r.len() { Some(p) } else { None } }).collect()
        };
        let o = conv(join_rings(outer));
        if o.is_empty() { continue; }
        // a multipolygon's own tags may be empty when they live on the outer way (old style)
        areas.push(Area { id: -*id, tags: tags.clone(), outer: o, inner: conv(join_rings(inner)) });
    }
    Ok(Osm { ways, areas, nodes })
}
