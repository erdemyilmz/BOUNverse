"""Foliage card textures (RGBA) rendered from CC0 Poly Haven foliage geometry, for card-based procedural plants.
conifer card: a 1.2 m patch of fir_tree_01 twig sprays (side view)   leafy card: shrub_01 whole (side view)."""
import json
import sys

import cv2
import moderngl
import numpy as np
import trimesh
from PIL import Image

from common_ng import NG

SRC = NG / "library/src"; OUT = NG / "work/library/_cards"


def render(tris, uvs, tex, view_axis, res=2048):
    ctx = moderngl.create_standalone_context()
    t = ctx.texture(tex.size, 3, np.asarray(tex.convert("RGB")).tobytes()); t.build_mipmaps(); t.use(0)
    a, b = {"z": (0, 1), "x": (2, 1), "y": (0, 2)}[view_axis]
    P = tris.reshape(-1, 3); lo = P.min(0); hi = P.max(0); c = (lo + hi) / 2; s = (hi - lo)[[a, b]].max() / 2 * 1.02
    q = np.column_stack([(P[:, a] - c[a]) / s, (P[:, b] - c[b]) / s, (P[:, 3 - a - b] - c[3 - a - b]) / (np.abs(P[:, 3 - a - b] - c[3 - a - b]).max() + 1e-6)])
    prog = ctx.program(vertex_shader="""#version 330
in vec3 p; in vec2 uv; out vec2 v; void main(){ v=uv; gl_Position=vec4(p.xy, p.z*0.5, 1.0); }""", fragment_shader="""#version 330
uniform sampler2D T; in vec2 v; out vec4 o; void main(){ o=vec4(texture(T, vec2(v.x, 1.0-v.y)).rgb, 1.0); }""")
    vbo = ctx.buffer(np.hstack([q, uvs.reshape(-1, 2)]).astype("f4").tobytes())
    vao = ctx.vertex_array(prog, [(vbo, "3f 2f", "p", "uv")])
    col = ctx.texture((res, res), 4); dep = ctx.depth_renderbuffer((res, res)); fb = ctx.framebuffer([col], dep)
    fb.use(); fb.clear(0, 0, 0, 0, depth=1.0); ctx.enable(moderngl.DEPTH_TEST); ctx.disable(moderngl.CULL_FACE)
    vao.render(moderngl.TRIANGLES)
    img = np.frombuffer(col.read(), np.uint8).reshape(res, res, 4)[::-1].astype(np.float32) / 255
    # premultiplied downsample to 512 with soft alpha; bleed colour into transparent texels (no dark fringes)
    rgb = img[..., :3] * img[..., 3:]; al = img[..., 3]
    rgb = cv2.resize(rgb, (512, 512), interpolation=cv2.INTER_AREA); al = cv2.resize(al, (512, 512), interpolation=cv2.INTER_AREA)
    rgb = rgb / np.maximum(al[..., None], 1e-4)
    from scipy import ndimage
    idx = ndimage.distance_transform_edt(al < 0.05, return_distances=False, return_indices=True)
    rgb = rgb[idx[0], idx[1]]
    return np.dstack([np.clip(rgb, 0, 1), al])


def load_part(aid, match, node_filter=None):
    sc = trimesh.load(next((SRC / aid).glob("*.gltf")), force="scene")
    for node in sc.graph.nodes_geometry:
        T, g = sc.graph[node]
        if node_filter and node_filter not in node:
            continue
        m = sc.geometry[g]
        if match in (m.visual.material.name or ""):
            m = m.copy(); m.apply_transform(T); return m
    raise KeyError(match)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {}
    # conifer sprays: a 1.2 m cube patch of the fir's twigs at mid height on its outer crown
    fir = load_part("fir_tree_01", "twig", "_a_")
    c = fir.triangles_center; h = c[:, 1]
    y0 = np.percentile(h, 45); r = np.linalg.norm(c[:, [0, 2]], axis=1)
    sel = (np.abs(h - y0) < 0.6) & (c[:, 0] > np.percentile(c[:, 0], 75)) & (np.abs(c[:, 2] - np.median(c[:, 2][np.abs(h - y0) < 0.6])) < 0.6)
    tri = fir.triangles[sel]; uv = fir.visual.uv[fir.faces[sel]]
    card = render(tri, uv, fir.visual.material.baseColorTexture, "x")
    # cypress tint: darker, bluer green (Cupressus sempervirens) — luminance kept, hue shifted
    lin = card[..., :3] ** 2.2; L = lin @ [0.2126, 0.7152, 0.0722]
    tgt = np.array([0.045, 0.075, 0.040]); lin = 0.6 * (L / (L.mean() + 1e-6))[..., None] * tgt + 0.4 * lin * 0.6
    card[..., :3] = np.clip(lin, 0, 1) ** (1 / 2.2)
    Image.fromarray((card * 255 + 0.5).astype(np.uint8), "RGBA").save(OUT / "conifer_card.png")
    meta["conifer_card"] = {"source": "fir_tree_01 twig geometry (Poly Haven, CC0)", "triangles": int(sel.sum()), "coverage": float(card[..., 3].mean())}
    lv = load_part("tree_small_02", "leaves")
    c = lv.triangles_center; ym = np.median(c[:, 1])
    side = c[:, 0] > np.percentile(c[:, 0], 60)
    sel = side & (np.abs(c[:, 1] - ym) < 0.5) & (np.abs(c[:, 2] - np.median(c[side, 2])) < 0.5)
    card = render(lv.triangles[sel], lv.visual.uv[lv.faces[sel]], lv.visual.material.baseColorTexture, "x")
    # clipped box/privet hedge: deeper, slightly darker green
    lin = card[..., :3] ** 2.2; card[..., :3] = np.clip(lin * np.array([0.75, 0.9, 0.7]), 0, 1) ** (1 / 2.2)
    Image.fromarray((card * 255 + 0.5).astype(np.uint8), "RGBA").save(OUT / "leafy_card.png")
    meta["leafy_card"] = {"source": "tree_small_02 leaf geometry (Poly Haven, CC0)", "coverage": float(card[..., 3].mean())}
    json.dump(meta, open(OUT / "cards.json", "w"), indent=1)
    print(meta)


if __name__ == "__main__":
    main()
