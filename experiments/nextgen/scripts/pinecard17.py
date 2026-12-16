"""Needle-cluster cards for the stone pine (Step 17A), rendered from the CC0 Poly Haven pine_sapling_small twig geometry."""
import json
import numpy as np
import trimesh
from PIL import Image
from foliage_cards import render, SRC
from common_ng import NG
OUT = NG / "work/library/_cards"


def main():
    sc = trimesh.load(next((SRC / "pine_sapling_small").glob("*.gltf")), force="scene")
    parts = []
    for node in sc.graph.nodes_geometry:
        T, g = sc.graph[node]; m = sc.geometry[g]
        if "twig" in (m.visual.material.name or ""):
            m = m.copy(); m.apply_transform(T); parts.append((node, m))
    print([(n, len(m.faces), np.round(m.bounds, 2).tolist()) for n, m in parts])
    m = max(parts, key=lambda p: len(p[1].faces))[1]
    tex = m.visual.material.baseColorTexture
    c = m.triangles_center; h = c[:, 1]
    meta = {}
    for name, sel, axis in (("pine_tuft_top", h > np.percentile(h, 35), "y"), ("pine_tuft_side", h > np.percentile(h, 30), "z")):
        tris = m.triangles[sel]; uv = m.visual.uv[m.faces[sel]]
        img = render(tris, uv, tex, axis)
        Image.fromarray((img * 255).astype(np.uint8), "RGBA").save(OUT / f"{name}.png")
        meta[name] = {"source": "pine_sapling_small twig geometry (Poly Haven, CC0)", "triangles": int(sel.sum()), "view": axis, "coverage": float(img[..., 3].mean())}
        print(name, meta[name])
    cm = json.load(open(OUT / "cards.json")); cm.update(meta); json.dump(cm, open(OUT / "cards.json", "w"), indent=1)


if __name__ == "__main__":
    main()
