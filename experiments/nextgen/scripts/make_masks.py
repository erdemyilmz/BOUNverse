"""Fusion/texturing masks for the undistorted multi-video workspace (work/mv_dense): 0 = ignore, 255 = keep.
Ignored: sky (atlas_refined.masks.sky_mask on the undistorted image) and people/vehicles (existing Mask R-CNN masks from
Step 12/13A, warped from the original distorted frames through each camera's OPENCV model). Written as
work/mv_dense/masks/<image name>.png (COLMAP convention) and, for OpenMVS, <image stem>.mask.png next to nothing else."""
import numpy as np
import cv2

from common_ng import NG, ROOT
from atlas_refined import masks as Msk

WS = NG / "work/mv_dense"
LR = ROOT / "data/local_reconstruction"
ORIG = ROOT / "data/local_reconstruction/extra/colmap/km_hw/sparse_txt/cameras.txt"


def cams(path):
    out = {}
    for l in path.read_text().splitlines():
        if l and not l.startswith("#"):
            p = l.split(); out[int(p[0])] = (p[1], int(p[2]), int(p[3]), np.array(list(map(float, p[4:]))))
    return out


def image_cams(images_txt):
    L = [l for l in images_txt.read_text().splitlines() if l and not l.startswith("#")]
    return {l.split()[9]: int(l.split()[8]) for l in L[0::2]}


def undistort_map(orig, und):
    _, w0, h0, p = orig; fx, fy, cx, cy, k1, k2, p1, p2 = p
    _, w, h, q = und; ufx, ufy, ucx, ucy = q
    xs, ys = np.meshgrid(np.arange(w), np.arange(h))
    x = (xs - ucx) / ufx; y = (ys - ucy) / ufy
    r2 = x * x + y * y; rad = 1 + k1 * r2 + k2 * r2 * r2
    xd = x * rad + 2 * p1 * x * y + p2 * (r2 + 2 * x * x); yd = y * rad + p1 * (r2 + 2 * y * y) + 2 * p2 * x * y
    return (xd * fx + cx).astype(np.float32), (yd * fy + cy).astype(np.float32)


def transient_src(name):
    if "/" in name:
        d, f = name.split("/")
        return LR / "extra/masks_transient" / d / (f.rsplit(".", 1)[0] + ".png")
    return LR / "masks_transient" / (name.rsplit(".", 1)[0] + ".png")


def main():
    import subprocess
    C = ROOT / "pipeline/tools/colmap"
    txt = NG / "work/mv_dense/sparse_txt"; txt.mkdir(exist_ok=True)
    import os
    env = dict(os.environ, PATH=f"{C/'bin'};{C/'lib'};" + os.environ["PATH"], QT_PLUGIN_PATH=str(C / "plugins"))
    subprocess.run([str(C / "bin/colmap.exe"), "model_converter", "--input_path", str(WS / "sparse"), "--output_path", str(txt), "--output_type", "TXT"], check=True, env=env, capture_output=True)
    oc, uc, ic = cams(ORIG), cams(txt / "cameras.txt"), image_cams(txt / "images.txt")
    maps = {k: undistort_map(oc[k], uc[k]) for k in uc}
    stats = {"sky": [], "transient": [], "missing_transient": 0}
    for name, cid in ic.items():
        im = cv2.imread(str(WS / "images" / name))
        keep = np.full(im.shape[:2], 255, np.uint8)
        sky = Msk.sky_mask(im) == 0          # sky_mask: 0 = sky, 255 = not sky
        keep[sky] = 0
        src = transient_src(name)
        if src.exists():
            t = cv2.imread(str(src), 0)
            mx, my = maps[cid]
            tw = cv2.remap((t == 0).astype(np.uint8), mx, my, cv2.INTER_NEAREST, borderValue=0) > 0   # source: 255 keep, 0 ignore
            keep[tw] = 0; stats["transient"].append(float(tw.mean()))
        else:
            stats["missing_transient"] += 1
        stats["sky"].append(float(sky.mean()))
        out = WS / "masks" / (name + ".png"); out.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out), keep)
    print({"images": len(ic), "sky_mean": round(float(np.mean(stats["sky"])), 3),
           "transient_mean": round(float(np.mean(stats["transient"])), 4) if stats["transient"] else None, "missing_transient": stats["missing_transient"]})


if __name__ == "__main__":
    main()
