"""Turn the track height profiles measured from the Sketchfab reference models
(tracks/<dir>/sketchfab-reference/track-profile.json) into the web app's height files
(web/lid/<id>.json: flat ints [x*4, z*4, height*10] in the app's track frame)."""
import json, os, re
import numpy as np
from scipy import spatial

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDS = {"au-1953": "01-australia-albert-park", "cn-2004": "02-china-shanghai", "jp-1962": "03-japan-suzuka",
       "bh-2002": "04-bahrain-sakhir", "us-2022": "05-usa-miami", "ca-1978": "06-canada-montreal", "mc-1929": "07-monaco",
       "es-1991": "08-spain-barcelona-catalunya", "at-1969": "09-austria-red-bull-ring", "gb-1948": "10-britain-silverstone",
       "be-1925": "11-belgium-spa-francorchamps", "hu-1986": "12-hungary-hungaroring", "nl-1948": "13-netherlands-zandvoort",
       "it-1922": "14-italy-monza", "es-2026": "15-spain-madrid-madring", "az-2016": "16-azerbaijan-baku",
       "sg-2008": "18-singapore-marina-bay", "us-2012": "19-usa-austin-cota", "mx-1962": "20-mexico-city",
       "br-1940": "21-brazil-interlagos", "us-2023": "22-usa-las-vegas", "qa-2004": "23-qatar-lusail", "ae-2009": "24-abu-dhabi-yas-marina"}

html = open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
m = re.search(r"window\.TRACKS=(\{.*?\});?\s*</script>", html, re.S)
TRACKS = json.loads(m.group(1))
os.makedirs(os.path.join(ROOT, "web", "lid"), exist_ok=True)

for tid, d in IDS.items():
    pf = os.path.join(ROOT, "tracks", d, "sketchfab-reference", "track-profile.json")
    if not os.path.exists(pf) or tid not in TRACKS: continue
    prof = np.array(json.load(open(pf)))                       # our frame: x east, n north
    app = np.array(TRACKS[tid]["p"], dtype=float).reshape(-1, 2)  # app frame: x east, z south
    # densify the app's outline for matching
    dense = []
    for i in range(len(app)):
        a, b = app[i], app[(i + 1) % len(app)]
        k = max(1, int(np.hypot(*(b - a)) / 2))
        for t in range(k): dense.append(a + (b - a) * t / k)
    dense = np.array(dense)
    pts = np.c_[prof[:, 0], -prof[:, 1]]
    tree = spatial.cKDTree(dense)
    off = dense.mean(0) - pts.mean(0)
    for it in range(30):  # translation-only ICP (both frames are north-aligned metres)
        dd, ii = tree.query(pts + off)
        keep = dd < np.percentile(dd, 80)
        off += np.median(dense[ii[keep]] - (pts + off)[keep], axis=0)
    dd, _ = tree.query(pts + off)
    fit = float(np.median(dd))
    if fit > 6:
        print(tid, f"skipped: profile does not match the app's track line (median {fit:.1f} m)"); continue
    q = pts + off
    flat = np.c_[np.round(q[:, 0] * 4), np.round(q[:, 1] * 4), np.round(prof[:, 2] * 10)].astype(int).ravel().tolist()
    json.dump(flat, open(os.path.join(ROOT, "web", "lid", tid + ".json"), "w"), separators=(",", ":"))
    print(tid, f"ok: {len(q)} points, median fit {fit:.1f} m, height range {prof[:, 2].max() - prof[:, 2].min():.1f} m")
