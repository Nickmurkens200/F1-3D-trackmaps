use anyhow::{Context, Result};
use serde::Deserialize;
use std::path::Path;

/// A value that may be written either as a single string or as a list of strings.
#[derive(Deserialize, Clone, Debug)]
#[serde(untagged)]
pub enum OneOrMany {
    One(String),
    Many(Vec<String>),
}
impl OneOrMany {
    pub fn list(&self) -> Vec<String> {
        match self {
            OneOrMany::One(s) => vec![s.clone()],
            OneOrMany::Many(v) => v.clone(),
        }
    }
}

fn s(v: &str) -> String { v.to_string() }
fn many(v: &[&str]) -> OneOrMany { OneOrMany::Many(v.iter().map(|x| x.to_string()).collect()) }

#[derive(Deserialize, Clone, Debug)]
#[serde(default)]
pub struct Colors {
    pub asphalt: String,
    pub kerb: OneOrMany,
    pub kerb_alt: OneOrMany,
    pub runoff_paint: OneOrMany,
    pub gravel: String,
    pub grass: String,
    pub barrier_armco: String,
    pub barrier_tecpro: OneOrMany,
    pub wall_concrete: String,
    pub fence: String,
    pub grandstand_seat: String,
    pub grandstand_roof: String,
    pub pit_building: String,
    pub pit_roof: String,
    pub start_line: String,
    pub water: String,
}
impl Default for Colors {
    fn default() -> Self {
        Colors {
            asphalt: s("#3b3d42"),
            kerb: many(&["#d0202a", "#ffffff"]),
            kerb_alt: OneOrMany::Many(vec![]),
            runoff_paint: OneOrMany::Many(vec![]),
            gravel: s("#c9b48a"),
            grass: s("#4f7d32"),
            barrier_armco: s("#c8ccd0"),
            barrier_tecpro: many(&["#d0202a", "#ffffff", "#1f5fb4", "#111111"]),
            wall_concrete: s("#d9d6cf"),
            fence: s("#9aa0a6"),
            grandstand_seat: s("#1f4fa0"),
            grandstand_roof: s("#e8e8e8"),
            pit_building: s("#ffffff"),
            pit_roof: s("#d9d9d9"),
            start_line: s("#ffffff"),
            water: s("#3f6f8f"),
        }
    }
}

/// Extra hand-made polyline (for circuits that are not (fully) mapped in OSM).
#[derive(Deserialize, Clone, Debug)]
pub struct ExtraLine {
    #[serde(default)]
    pub name: String,
    pub points: Vec<[f64; 2]>,
    #[serde(default)]
    pub width: Option<f64>,
    #[serde(default)]
    pub pit: bool,
    #[serde(default)]
    pub bridge: bool,
}

/// A landmark built as a simple coloured block/tower/sphere.
#[derive(Deserialize, Clone, Debug)]
pub struct Landmark {
    #[serde(default)]
    pub name: String,
    pub at: [f64; 2],
    /// "box" | "tower" | "sphere" | "wheel" | "cylinder"
    #[serde(default = "default_shape")]
    pub shape: String,
    #[serde(default = "default_size")]
    pub size: [f64; 3],
    #[serde(default)]
    pub rotation_deg: f64,
    #[serde(default = "default_lm_color")]
    pub color: String,
    #[serde(default)]
    pub color2: Option<String>,
}
fn default_shape() -> String { s("box") }
fn default_size() -> [f64; 3] { [20.0, 20.0, 20.0] }
fn default_lm_color() -> String { s("#dddddd") }

#[derive(Deserialize, Clone, Debug)]
#[serde(default)]
pub struct Build {
    /// "conifer" | "broadleaf" | "palm" | "mixed"
    pub tree_style: String,
    pub max_trees: usize,
    pub tree_spacing: f64,
    pub track_width: f64,
    pub pit_width: f64,
    /// metres of terrain detail around the track
    pub detail_buffer: f64,
    pub fine_res: f64,
    pub coarse_res: f64,
    pub kerb_radius: f64,
    pub max_cars: usize,
    /// generate TecPro barriers when OSM has too few barriers
    pub auto_barriers: bool,
    /// distance from the track edge to the wall (default: 4 m street circuits, 11 m permanent)
    pub barrier_offset: Option<f64>,
    /// force street (true) / permanent (false) circuit style
    pub street_circuit: Option<bool>,
    pub auto_barrier_offset: f64,
    /// imagery zoom level used for colour sampling
    pub imagery_zoom: u32,
    pub dem_zoom: u32,
    pub height_scale: f64,
    pub clusters: usize,
    /// way ids to ignore entirely (buildings, barriers, ...)
    pub skip_way_ids: Vec<i64>,
    /// raceway way ids that are bridges (raised over another part)
    pub bridge_way_ids: Vec<i64>,
    pub pit_way_ids: Vec<i64>,
    pub extra_raceways: Vec<ExtraLine>,
    pub landmarks: Vec<Landmark>,
    pub roads: bool,
    pub buildings: bool,
}
impl Default for Build {
    fn default() -> Self {
        Build {
            tree_style: s("mixed"),
            max_trees: 14000,
            tree_spacing: 8.0,
            track_width: 13.0,
            pit_width: 10.0,
            detail_buffer: 110.0,
            fine_res: 5.0,
            coarse_res: 12.0,
            kerb_radius: 160.0,
            max_cars: 1800,
            auto_barriers: true,
            barrier_offset: None,
            street_circuit: None,
            auto_barrier_offset: 14.0,
            imagery_zoom: 17,
            dem_zoom: 14,
            height_scale: 1.0,
            clusters: 9,
            skip_way_ids: vec![],
            bridge_way_ids: vec![],
            pit_way_ids: vec![],
            extra_raceways: vec![],
            landmarks: vec![],
            roads: true,
            buildings: true,
        }
    }
}

#[derive(Deserialize, Clone, Debug)]
pub struct Config {
    pub slug: String,
    pub name: String,
    #[serde(default)]
    pub grand_prix: String,
    #[serde(default)]
    pub round: u32,
    #[serde(default)]
    pub country: String,
    #[serde(default)]
    pub city: String,
    #[serde(default)]
    pub layout_year: u32,
    #[serde(default)]
    pub length_km: f64,
    #[serde(default)]
    pub turns: u32,
    pub center: [f64; 2],
    pub bbox: [f64; 4],
    #[serde(default)]
    pub raceway_way_ids: Vec<i64>,
    #[serde(default)]
    pub pit_lane_way_ids: Vec<i64>,
    #[serde(default)]
    pub start_finish: Option<[f64; 2]>,
    #[serde(default)]
    pub direction: String,
    #[serde(default)]
    pub colors: Colors,
    #[serde(default)]
    pub build: Build,
}

impl Config {
    pub fn load(path: &Path) -> Result<Config> {
        let txt = std::fs::read_to_string(path).with_context(|| format!("reading {}", path.display()))?;
        let cfg: Config = toml::from_str(&txt).with_context(|| format!("parsing {}", path.display()))?;
        Ok(cfg)
    }
}

/// Parse "#rrggbb" into linear-ish sRGB floats 0..1 (kept in sRGB, glTF vertex colours are linear
/// but we convert at write time).
pub fn hex(c: &str) -> [f32; 3] {
    let c = c.trim().trim_start_matches('#');
    if c.len() >= 6 {
        let p = |i: usize| u8::from_str_radix(&c[i..i + 2], 16).unwrap_or(128) as f32 / 255.0;
        return [p(0), p(2), p(4)];
    }
    named(c).unwrap_or([0.7, 0.7, 0.7])
}

/// A few CSS colour names that show up in OSM `building:colour` tags.
pub fn named(c: &str) -> Option<[f32; 3]> {
    let v: u32 = match c.to_lowercase().as_str() {
        "white" => 0xffffff, "black" => 0x1a1a1a, "grey" | "gray" => 0x8c8c8c, "silver" => 0xc0c0c0,
        "red" => 0xc0392b, "darkred" => 0x8b0000, "blue" => 0x2f5fb4, "navy" => 0x1f2f5f, "green" => 0x2f7d32,
        "yellow" => 0xf2c40f, "orange" => 0xe67e22, "brown" => 0x7b4a2a, "beige" => 0xe8dcc0,
        "tan" => 0xd2b48c, "seashell" => 0xfff5ee, "indianred" => 0xcd5c5c, "lightgrey" | "lightgray" => 0xd3d3d3,
        "darkgrey" | "darkgray" => 0x555555, "ivory" => 0xfffff0, "wheat" => 0xf5deb3, "pink" => 0xe8a0b0,
        "cream" => 0xf3ead3, "maroon" => 0x800000, "teal" => 0x008080, "gold" => 0xd4af37,
        _ => return None,
    };
    Some([((v >> 16) & 255) as f32 / 255.0, ((v >> 8) & 255) as f32 / 255.0, (v & 255) as f32 / 255.0])
}
pub fn any_color(c: &str) -> Option<[f32; 3]> {
    let t = c.trim();
    if t.starts_with('#') && t.len() >= 7 { Some(hex(t)) } else { named(t) }
}
