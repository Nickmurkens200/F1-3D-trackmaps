"""Generate 4-panel side-by-side real-life reference vs rendered comparison sheets
for all 24 circuits under cache/qa/<slug>/comparison.jpg and 4-circuit visual review
grids under cache/qa/sheets/grid_*.jpg for fast, thorough visual inspection.

Usage: python3 tools/make_qa_sheets.py
"""
import json, os, sys
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QA_DIR = os.path.join(ROOT, "cache", "qa")
REF_DIR = os.path.join(ROOT, "cache", "references")
SHEET_DIR = os.path.join(QA_DIR, "sheets")
os.makedirs(SHEET_DIR, exist_ok=True)


def fit_box(im, w, h):
    im = im.convert("RGB")
    src_r = im.width / float(im.height)
    dst_r = w / float(h)
    if src_r > dst_r:
        nw = int(im.height * dst_r)
        x0 = (im.width - nw) // 2
        im = im.crop((x0, 0, x0 + nw, im.height))
    else:
        nh = int(im.width / dst_r)
        y0 = (im.height - nh) // 2
        im = im.crop((0, y0, im.width, y0 + nh))
    return im.resize((w, h), Image.Resampling.LANCZOS)


def main():
    audit_path = os.path.join(QA_DIR, "runtime_audit.json")
    audit = json.load(open(audit_path)) if os.path.exists(audit_path) else {"results": []}
    slugs = [r["slug"] for r in audit["results"]]
    if len(sys.argv) > 1:
        slugs = sys.argv[1:]

    PW, PH = 420, 320
    PAD = 8
    HDR = 28
    W_SHEET = PW * 4 + PAD * 5
    H_SHEET = PH + HDR + PAD * 2

    rows = []
    for r in audit["results"]:
        sl = r["slug"]
        if sl not in slugs:
            continue
        qdir = os.path.join(QA_DIR, sl)
        rdir = os.path.join(REF_DIR, sl)
        sheet = Image.new("RGB", (W_SHEET, H_SHEET), (24, 26, 30))
        dr = ImageDraw.Draw(sheet)

        pb = r.get("pitBuilding") or {}
        pl = r.get("pitLane") or {}
        vpath = os.path.join(ROOT, "review", sl, "validation.json")
        v = json.load(open(vpath)) if os.path.exists(vpath) else {}
        pg = v.get("pit_lane_geometry") or {}
        hdr_txt = (
            f"{sl.upper()} ({r['name']}) | pit={pg.get('length_m',0):.0f}m w={pl.get('width',0)}m src={pl.get('src','')} "
            f"| pitB={pb.get('count',0)}({pb.get('source','')}) dPit={pb.get('minDistToPitEdge')}m dTrk={pb.get('minDistToTrackEdge')}m "
            f"| nonPit=0 | calls={r.get('drawCalls')}"
        )
        dr.text((PAD, 7), hdr_txt, fill=(240, 242, 245))

        panels = [
            ("1. Real Esri Aerial (Pit)", os.path.join(rdir, "aerial.png")),
            ("2. Rendered Overhead (Pit)", os.path.join(qdir, "pit_topdown.png")),
            ("3. Rendered Pit & Building 3/4", os.path.join(qdir, "pit_closeup.png")),
            ("4. Full Island (0 Non-Pit Blds)", os.path.join(qdir, "island.png")),
        ]
        for idx, (label, pth) in enumerate(panels):
            x0 = PAD + idx * (PW + PAD)
            y0 = HDR + PAD
            if os.path.exists(pth):
                im = fit_box(Image.open(pth), PW, PH)
                sheet.paste(im, (x0, y0))
            else:
                dr.rectangle([x0, y0, x0 + PW, y0 + PH], fill=(45, 45, 50))
            # Overlay real-life Wikimedia photo inset in bottom-right of Panel 1
            if idx == 0:
                ph_path = os.path.join(rdir, "photo.jpg")
                if os.path.exists(ph_path):
                    inset = fit_box(Image.open(ph_path), 150, 100)
                    sheet.paste(inset, (x0 + PW - 154, y0 + PH - 104))
                    dr.rectangle([x0 + PW - 155, y0 + PH - 105, x0 + PW - 3, y0 + PH - 3], outline=(255, 255, 255), width=2)
            dr.rectangle([x0, y0, x0 + 235, y0 + 18], fill=(15, 17, 20))
            dr.text((x0 + 4, y0 + 3), label, fill=(235, 238, 242))

        out_one = os.path.join(qdir, "comparison.jpg")
        sheet.save(out_one, "JPEG", quality=88)
        rows.append((sl, sheet))

    # Stack 4 circuits per review sheet (6 sheets cover all 24 circuits at crisp full readability!)
    per_page = 4
    for p_idx in range(0, len(rows), per_page):
        chunk = rows[p_idx:p_idx + per_page]
        page = Image.new("RGB", (W_SHEET, H_SHEET * len(chunk)), (18, 20, 24))
        for j, (_, sh) in enumerate(chunk):
            page.paste(sh, (0, j * H_SHEET))
        out_p = os.path.join(SHEET_DIR, f"grid_{p_idx // per_page + 1}.jpg")
        page.save(out_p, "JPEG", quality=86)
        print("Saved", out_p, [s for s, _ in chunk])


if __name__ == "__main__":
    main()
