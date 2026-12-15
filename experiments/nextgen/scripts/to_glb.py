"""OpenMVS textured OBJ (COLMAP frame) -> campus-local GLB (metres, X east, Y up, Z south), optional zone crop.
usage: to_glb.py IN.obj OUT.glb [--crop] [--jpeg-quality 90] [--max-tex 8192]"""
import sys
import io

import numpy as np
import trimesh
from PIL import Image

from common_ng import ZONE, colmap_to_local


def read_obj(src):
    """Minimal OBJ reader for OpenMVS output (triangles 'f v/vt ...', one material): one vertex per (v, vt) pair."""
    from pathlib import Path
    src = Path(src)
    V, T, F = [], [], []
    with open(src, "r") as fh:
        for l in fh:
            if l.startswith("v "):
                V.append(l[2:].split())
            elif l.startswith("vt "):
                T.append(l[3:].split()[:2])
            elif l.startswith("f "):
                F.append([int(x) for c in l[2:].split() for x in c.split("/")[:2]])
    V = np.array(V, float); T = np.array(T, float); F = np.array(F, np.int64).reshape(-1, 3, 2) - 1
    pairs, inv = np.unique(F.reshape(-1, 2), axis=0, return_inverse=True)
    m = trimesh.Trimesh(V[pairs[:, 0]], inv.reshape(-1, 3), process=False)
    m.visual = trimesh.visual.TextureVisuals(uv=T[pairs[:, 1]])
    mtl = (src.parent / src.with_suffix(".mtl").name).read_text().split("map_Kd ")[-1].strip().splitlines()[0]
    return m, Image.open(src.parent / mtl)


def pad_atlas(img):
    """Edge padding: fill the gaps between texture patches with the nearest patch colour so mipmaps and bilinear
    filtering do not pull in the background (OpenMVS leaves black/empty-colour gaps between 20k+ small patches)."""
    from scipy import ndimage
    A = np.asarray(img.convert("RGB"))
    gap = (A.astype(np.int16).sum(2) < 12) | (np.abs(A.astype(np.int16) - [255, 127, 39]).sum(2) < 40)
    idx = ndimage.distance_transform_edt(gap, return_distances=False, return_indices=True)
    return Image.fromarray(A[idx[0], idx[1]])


def convert(src, dst, crop=False, q=90, max_tex=8192):
    m, img = read_obj(src)
    m.vertices = colmap_to_local(m.vertices)
    if crop:
        c = m.triangles_center
        k = (c[:, 0] > ZONE["x"][0]) & (c[:, 0] < ZONE["x"][1]) & (c[:, 2] > ZONE["z"][0]) & (c[:, 2] < ZONE["z"][1])
        m.update_faces(k); m.remove_unreferenced_vertices()
    uv = m.visual.uv.copy()
    # drop faces OpenMVS could not texture (painted with its empty colour 0xFF7F27): unobserved, not invented
    A = np.asarray(img.convert("RGB")); H, W = A.shape[:2]
    cu = uv[m.faces].mean(1)
    px = A[np.clip(((1 - cu[:, 1]) * H).astype(int), 0, H - 1), np.clip((cu[:, 0] * W).astype(int), 0, W - 1)].astype(int)
    empty = (np.abs(px - [255, 127, 39]).sum(1) < 40)
    m.visual = trimesh.visual.TextureVisuals(uv=uv)
    m.update_faces(~empty); m.remove_unreferenced_vertices()
    uv = m.visual.uv
    print("untextured faces dropped:", int(empty.sum()), "of", len(empty))
    img = pad_atlas(img)
    if max(img.size) > max_tex:
        img = img.resize((max_tex, max_tex), Image.LANCZOS)
    b = io.BytesIO(); img.convert("RGB").save(b, "JPEG", quality=q); img2 = Image.open(io.BytesIO(b.getvalue()))
    mat = trimesh.visual.material.PBRMaterial(baseColorTexture=img2, metallicFactor=0.0, roughnessFactor=0.9, doubleSided=True)
    m.visual = trimesh.visual.TextureVisuals(uv=uv, material=mat)
    m.export(dst)
    print(dst, len(m.faces), "faces", np.round(m.bounds, 1).tolist())


if __name__ == "__main__":
    a = sys.argv
    convert(a[1], a[2], "--crop" in a)
