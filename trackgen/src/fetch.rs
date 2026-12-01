//! Downloading (via curl, which already knows the proxy) with an on-disk cache.
use crate::geo::{tile_xy, Mosaic};
use anyhow::{bail, Context, Result};
use std::path::{Path, PathBuf};
use std::process::Command;

pub fn curl(url: &str, out: &Path) -> Result<()> {
    if out.exists() && std::fs::metadata(out)?.len() > 0 { return Ok(()); }
    if let Some(p) = out.parent() { std::fs::create_dir_all(p)?; }
    let tmp = out.with_extension("part");
    let mut last = String::new();
    for attempt in 0..5 {
        let st = Command::new("curl")
            .args(["-s", "-f", "-L", "--http1.1", "--max-time", "180", "-A", "f1-trackmap-builder/0.1", "-o"])
            .arg(&tmp).arg(url).status().context("running curl")?;
        if st.success() {
            std::fs::rename(&tmp, out)?;
            return Ok(());
        }
        last = format!("curl exit {:?}", st.code());
        // 400 from OSM API "too many nodes" is not retryable – signalled by exit 22 (HTTP error)
        if st.code() == Some(22) && url.contains("api.openstreetmap.org/api/0.6/map") { break; }
        std::thread::sleep(std::time::Duration::from_secs(2u64 << attempt));
    }
    let _ = std::fs::remove_file(&tmp);
    bail!("download failed: {url} ({last})")
}

/// OSM data for a bbox via the main OSM API, recursively splitting the box when it is too big.
pub fn osm_bbox(cache: &Path, bbox: [f64; 4], depth: u32, out: &mut Vec<PathBuf>) -> Result<()> {
    let [s, w, n, e] = bbox;
    let file = cache.join(format!("osm/map_{:.5}_{:.5}_{:.5}_{:.5}.json", s, w, n, e));
    let url = format!("https://api.openstreetmap.org/api/0.6/map.json?bbox={w},{s},{e},{n}");
    let area = (n - s) * (e - w);
    let ok = area <= 0.2 && curl(&url, &file).is_ok();
    if ok { out.push(file); return Ok(()); }
    if depth > 6 { bail!("OSM bbox too dense even after splitting: {bbox:?}"); }
    let (mn, me) = ((s + n) / 2.0, (w + e) / 2.0);
    eprintln!("  splitting OSM request {:?}", bbox);
    for b in [[s, w, mn, me], [s, me, mn, e], [mn, w, n, me], [mn, me, n, e]] { osm_bbox(cache, b, depth + 1, out)?; }
    Ok(())
}

pub fn osm_way_full(cache: &Path, id: i64) -> Result<PathBuf> {
    let file = cache.join(format!("osm/way_{id}.json"));
    curl(&format!("https://api.openstreetmap.org/api/0.6/way/{id}/full.json"), &file)?;
    Ok(file)
}

fn tile_range(bbox: [f64; 4], z: u32) -> (u32, u32, u32, u32) {
    let [s, w, n, e] = bbox;
    let (x0, y0) = tile_xy(n, w, z);
    let (x1, y1) = tile_xy(s, e, z);
    (x0 as u32, y0 as u32, x1 as u32, y1 as u32)
}

/// Terrarium elevation tiles -> metres.
pub fn dem(cache: &Path, bbox: [f64; 4], z: u32) -> Result<Mosaic<f32>> {
    let (x0, y0, x1, y1) = tile_range(bbox, z);
    let (tw, th) = ((x1 - x0 + 1) as usize, (y1 - y0 + 1) as usize);
    let (w, h) = (tw * 256, th * 256);
    let mut data = vec![0f32; w * h];
    for ty in y0..=y1 {
        for tx in x0..=x1 {
            let f = cache.join(format!("dem/{z}/{tx}/{ty}.png"));
            curl(&format!("https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{tx}/{ty}.png"), &f)?;
            let img = image::open(&f)?.to_rgb8();
            for py in 0..256usize {
                for px in 0..256usize {
                    let p = img.get_pixel(px as u32, py as u32);
                    let v = p[0] as f32 * 256.0 + p[1] as f32 + p[2] as f32 / 256.0 - 32768.0;
                    data[((ty - y0) as usize * 256 + py) * w + (tx - x0) as usize * 256 + px] = v;
                }
            }
        }
    }
    Ok(Mosaic { z, px0: x0 as f64 * 256.0, py0: y0 as f64 * 256.0, w, h, data })
}

/// Satellite imagery tiles, used ONLY to measure real-life colours (never as textures).
pub fn imagery(cache: &Path, bbox: [f64; 4], z: u32) -> Result<Mosaic<[u8; 3]>> {
    let (x0, y0, x1, y1) = tile_range(bbox, z);
    let (tw, th) = ((x1 - x0 + 1) as usize, (y1 - y0 + 1) as usize);
    let (w, h) = (tw * 256, th * 256);
    let mut data = vec![[90u8, 110, 70]; w * h];
    let total = tw * th;
    let mut done = 0;
    for ty in y0..=y1 {
        for tx in x0..=x1 {
            let f = cache.join(format!("img/{z}/{tx}/{ty}.jpg"));
            done += 1;
            if done % 50 == 0 { eprintln!("  imagery {done}/{total}"); }
            if curl(&format!("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{ty}/{tx}"), &f).is_err() { continue; }
            let Ok(img) = image::open(&f) else { continue };
            let img = img.to_rgb8();
            if img.width() != 256 { continue; }
            for py in 0..256usize {
                for px in 0..256usize {
                    let p = img.get_pixel(px as u32, py as u32);
                    data[((ty - y0) as usize * 256 + py) * w + (tx - x0) as usize * 256 + px] = [p[0], p[1], p[2]];
                }
            }
        }
    }
    Ok(Mosaic { z, px0: x0 as f64 * 256.0, py0: y0 as f64 * 256.0, w, h, data })
}
