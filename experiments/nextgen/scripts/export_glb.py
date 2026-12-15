"""work/proj/<group>/ -> GLB with the photographic texture (and optional PBR maps), vertices relative to the
group's campus.json asset position (so it can replace that asset in place), plus a campus-local copy for QA.
usage: export_glb.py GROUP OUT.glb [--tex albedo_photo.png] [--max 4096] [--quality 88] [--pbr]"""
import io
import sys
import json

import numpy as np
import trimesh
from PIL import Image

from common_ng import NG, asset

Image.MAX_IMAGE_PIXELS = None


def anchor(group):
    try:
        return np.array(asset(f"arch-{group}")["position"], float)
    except StopIteration:
        return np.array([168.0, -13.0, 75.0])          # ground group: W origin


def load_img(path, mx, q, mode="RGB"):
    im = Image.open(path).convert(mode)
    if max(im.size) > mx:
        im = im.resize((mx, mx), Image.LANCZOS)
    b = io.BytesIO()
    if mode == "RGB":
        im.save(b, "JPEG", quality=q, subsampling=0)
    else:
        im.save(b, "PNG", optimize=True)
    return Image.open(io.BytesIO(b.getvalue()))


def export(group, out, tex="albedo_photo.png", mx=4096, q=88, pbr=False, drop_inferred=False):
    d = NG / "work/proj" / group
    z = np.load(d / "mesh.npz")
    a = anchor(group)
    v = z["pos"].astype(np.float64) - a
    F, UV = z["faces"], z["uv"]
    if drop_inferred:
        cov = np.asarray(Image.open(d / "coverage.png").convert("RGB"))[::-1]   # stored flipped: row 0 = v 0
        H, W = cov.shape[:2]
        tri = UV[F]                                                              # sample 3 interior points per face
        obs = np.zeros(len(F))
        for bc in ((0.6, 0.2, 0.2), (0.2, 0.6, 0.2), (0.2, 0.2, 0.6)):
            p = (tri * np.array(bc)[None, :, None]).sum(1)
            px = cov[np.clip((p[:, 1] * H).astype(int), 0, H - 1), np.clip((p[:, 0] * W).astype(int), 0, W - 1)]
            obs += (px[:, 2] == 0) & ((px[:, 0] > 0) | (px[:, 1] > 0))     # file: R weight, G views, B inferred
        keep = obs >= 2
        print("drop-inferred: kept", int(keep.sum()), "of", len(F), "faces")
        F = F[keep]
    m = trimesh.Trimesh(v, F, process=False)
    kw = {}
    if pbr and (d / "normal.png").exists():
        kw["normalTexture"] = load_img(d / "normal.png", mx, q, "RGB")
        kw["metallicRoughnessTexture"] = load_img(d / "orm.png", mx, q, "RGB")
        kw["occlusionTexture"] = kw["metallicRoughnessTexture"]
    mat = trimesh.visual.material.PBRMaterial(baseColorTexture=load_img(d / tex, mx, q), metallicFactor=0.0,
                                              roughnessFactor=1.0, doubleSided=False, **kw)
    m.visual = trimesh.visual.TextureVisuals(uv=UV, material=mat)
    m.remove_unreferenced_vertices()
    m.export(out)
    meta = {"group": group, "position": a.tolist(), "faces": int(len(m.faces)), "texture_max": mx}
    print(json.dumps(meta))
    return meta


if __name__ == "__main__":
    A = sys.argv
    gv = lambda k, dflt: A[A.index(k) + 1] if k in A else dflt
    export(A[1], A[2], gv("--tex", "albedo_photo.png"), int(gv("--max", 4096)), int(gv("--quality", 88)), "--pbr" in A, "--drop-inferred" in A)
