"""Download the Sketchfab reference model of every track into tracks/<dir>/sketchfab-reference/.
The API token is injected by the session proxy (or set SKETCHFAB_TOKEN when running elsewhere)."""
import json, os, subprocess, sys, time, tomllib, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMIT = 95e6  # stay under GitHub's 100 MB file limit
ALTERNATIVES = {  # fallbacks when the chosen model has no download
    "19-usa-austin-cota": ["5fb6c4716f3c4ff2bd056bf72cd1a102"],
    "21-brazil-interlagos": ["9d4cd9c5959c42df94d744c576282b47"],
    "24-abu-dhabi-yas-marina": ["4e4f5c4f902b4fe2b28314400fa59521"],
}

def api(path):
    hdr = {"User-Agent": "f1-trackmaps"}
    if os.environ.get("SKETCHFAB_TOKEN"): hdr["Authorization"] = "Token " + os.environ["SKETCHFAB_TOKEN"]
    for attempt in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://api.sketchfab.com/v3/" + path, headers=hdr), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(30 * (attempt + 1)); continue
            print("   HTTP", e.code, path); return None
    return None

for d in sorted(os.listdir(os.path.join(ROOT, "tracks"))):
    if len(sys.argv) > 1 and d not in sys.argv[1:]: continue
    cfg = tomllib.load(open(os.path.join(ROOT, "tracks", d, "track.toml"), "rb"))
    uid = (cfg.get("sketchfab") or {}).get("uid", "")
    uids = ([uid] if uid else []) + ALTERNATIVES.get(d, [])
    out = os.path.join(ROOT, "tracks", d, "sketchfab-reference")
    if os.path.isdir(out) and any(f.endswith((".glb", ".zip")) for f in os.listdir(out)): print(d, "already done"); continue
    if not uids: print(d, "no Sketchfab model"); continue
    for u in uids:
        info = api(f"models/{u}"); time.sleep(8)
        dl = api(f"models/{u}/download"); time.sleep(8)
        if not info or not dl: continue
        opts = [(k, v) for k, v in dl.items() if k in ("glb", "gltf") and isinstance(v, dict) and v.get("url")]
        opts.sort(key=lambda kv: (kv[1].get("size", 0) > LIMIT, kv[0] != "glb", kv[1].get("size", 0)))
        if not opts: print(d, u, "no downloadable glb/gltf"); continue
        fmt, v = opts[0]
        os.makedirs(out, exist_ok=True)
        name = os.path.join(out, "model.glb" if fmt == "glb" else "model-gltf.zip")
        subprocess.run(["curl", "-s", "-f", "-L", "--retry", "4", "-o", name, v["url"]], check=True)
        size = os.path.getsize(name)
        if size > LIMIT:  # split so every piece fits on GitHub
            subprocess.run(["split", "-b", "90M", "-d", name, name + ".part"], check=True); os.remove(name)
        lic = (info.get("license") or {})
        open(os.path.join(out, "README.md"), "w").write(
            f"# Sketchfab reference model\n\n- Title: {info.get('name')}\n- Author: {info['user']['username']} ({info['user'].get('profileUrl','')})\n"
            f"- Licence: {lic.get('label')} {lic.get('url','')}\n- URL: {info.get('viewerUrl')}\n- File: {os.path.basename(name)} ({size/1e6:.0f} MB)"
            + ("\n\nSplit in parts for GitHub; join with: `cat " + os.path.basename(name) + ".part* > " + os.path.basename(name) + "`" if size > LIMIT else "")
            + "\n\nUsed only as a visual template/reference for the stylised map; not part of track.glb.\n")
        print(d, "downloaded", info.get("name"), fmt, f"{size/1e6:.0f} MB", flush=True)
        break
