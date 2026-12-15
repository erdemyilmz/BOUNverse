"""Collect close-range, frontal, rectified photo patches of a building's own masonry (for photo-derived tileable
materials). For each large planar face of PART (stone/trim) and each frame within MAXD m and >= MINCOS frontal,
the wall plane is resampled orthographically at PPM px/m (homography through the calibrated undistorted camera),
keeping only pixels inside the model's PART polygons (no windows, no trim), inside the image, unmasked (sky/people),
non-green, and not darker than 0.45 x the patch median (cast shadows, openings). Writes the best patches to
work/tiles/<B>_<PART>/patch_XX.png (+ .json with source frame, plane, scale) ranked by clean-area x resolution."""
import json
import sys

import cv2
import numpy as np
import trimesh

import project as P2
from common_ng import NG, asset, load_local, local_to_colmap, g

PPM = 220.0


def planes(m, min_area=12.0):
    """Group coplanar faces (normal + offset) of a part into planes; return (n, d, faces)."""
    n = m.face_normals; c = m.triangles_center
    key = np.round(np.column_stack([n * 20, (n * c).sum(1) / 0.15]))
    _, inv = np.unique(key, axis=0, return_inverse=True)
    out = []
    for k in np.unique(inv):
        f = np.where(inv == k)[0]
        a = m.area_faces[f].sum()
        if a >= min_area and abs(n[f[0], 1]) < 0.3:          # vertical walls only
            out.append((n[f].mean(0) / np.linalg.norm(n[f].mean(0)), f, a))
    return out


def run(b, part="stone", maxd=7.0, mincos=0.75, top=14, min_area=12.0, min_side=0.9):
    a = asset(f"arch-{b}")
    m = [mm for nn, mm in load_local(a["url"], a["position"]) if nn.endswith("_" + part)][0]
    T = np.array(json.load(open(NG / f"work/align/{b}.json"))["T_photo_to_model"]); Ti = np.linalg.inv(T)
    cams = P2.read_cams()
    s = g.world()["scale"]
    out = NG / f"work/tiles/{b}_{part}"; out.mkdir(parents=True, exist_ok=True)
    cand = []
    for n, f, area in planes(m, min_area):
        tri = m.triangles[f]                                  # model frame
        up = np.array([0, 1.0, 0]); u = np.cross(up, n); u /= np.linalg.norm(u); v = np.cross(n, u)
        o = tri.reshape(-1, 3).mean(0)
        uv = np.stack([(tri - o) @ u, (tri - o) @ v], -1)     # plane coords (m)
        lo, hi = uv.reshape(-1, 2).min(0), uv.reshape(-1, 2).max(0)
        Wp, Hp = int((hi[0] - lo[0]) * PPM) + 1, int((hi[1] - lo[1]) * PPM) + 1
        if Wp * Hp > 6e7:
            continue
        poly = np.zeros((Hp, Wp), np.uint8)
        for t in uv:
            pts = np.int32(np.column_stack([(t[:, 0] - lo[0]) * PPM, (hi[1] - t[:, 1]) * PPM]))
            cv2.fillConvexPoly(poly, pts, 1)
        poly = cv2.erode(poly, np.ones((9, 9), np.uint8))   # stay ~2 cm inside the part outline
        ctr_model = o
        for c in cams:
            Cl = g._colmap_to_local(c["C"][None])[0] if hasattr(g, "_colmap_to_local") else None
            Cm = Cl @ T[:3, :3].T + T[:3, 3]                  # camera in model frame
            dvec = Cm - ctr_model
            dist = abs(dvec @ n)
            if dvec @ n <= 0.5 or dist > maxd:
                continue
            # image footprint on the plane: sample a coarse grid, keep pixels whose plane point projects in-frame
            cand.append((b, part, n, u, v, o, lo, hi, Wp, Hp, poly, c, dist, area))
    print(len(cand), "plane/camera candidates")
    scored = []
    for (b_, part_, n, u, v, o, lo, hi, Wp, Hp, poly, c, dist, area) in cand:
        # pixel grid -> model 3D -> photo frame -> colmap -> image
        step = 4
        ys, xs = np.mgrid[0:Hp:step, 0:Wp:step]
        X = o + np.outer(lo[0] + xs.ravel() / PPM, u) + np.outer(hi[1] - ys.ravel() / PPM, v)
        Xp = X @ Ti[:3, :3].T + Ti[:3, 3]
        Xc = local_to_colmap(Xp)
        pc = Xc @ c["R"].T + c["t"]
        z = pc[:, 2]
        K = c["K"]
        px = K[0] * pc[:, 0] / z + K[2]; py = K[1] * pc[:, 1] / z + K[3]
        ok = (z > 0) & (px > 4) & (py > 4) & (px < c["w"] - 5) & (py < c["h"] - 5) & (poly[ys.ravel(), xs.ravel()] > 0)
        if ok.sum() < 400:
            continue
        cosang = abs(n @ (np.mean(X[ok], 0) - (g._colmap_to_local(c["C"][None])[0] @ T[:3, :3].T + T[:3, 3]))) / np.linalg.norm(np.mean(X[ok], 0) - (g._colmap_to_local(c["C"][None])[0] @ T[:3, :3].T + T[:3, 3]))
        if cosang < mincos:
            continue
        res_ppm = K[0] / (np.median(z[ok]) * s) * cosang      # image px per metre of wall
        if res_ppm < 120:
            continue
        scored.append((ok.sum() * step * step / PPM**2 * min(res_ppm, PPM) , res_ppm, (n, u, v, o, lo, hi, Wp, Hp, poly, c)))
    scored.sort(key=lambda x: -x[0])
    print(len(scored), "frontal close candidates; best px/m", [round(x[1]) for x in scored[:top]])
    gpu = P2.GPU(); gpu.near, gpu.far = 0.3 / s, 500.0 / s
    occ = P2.occluder_soup(); occ = occ @ Ti[:3, :3].T + Ti[:3, 3]
    gpu.set_occluders(local_to_colmap(occ))
    done = 0
    used_frames = set()
    for sc, rp, (n, u, v, o, lo, hi, Wp, Hp, poly, c) in scored:
        if done >= top:
            break
        if c["name"] in used_frames:
            continue
        ys, xs = np.mgrid[0:Hp, 0:Wp]
        X = o + np.outer(lo[0] + xs.ravel() / PPM, u) + np.outer(hi[1] - ys.ravel() / PPM, v)
        Xc = local_to_colmap(X @ Ti[:3, :3].T + Ti[:3, 3])
        pc = Xc @ c["R"].T + c["t"]; z = pc[:, 2]; K = c["K"]
        mx = (K[0] * pc[:, 0] / z + K[2]).reshape(Hp, Wp).astype(np.float32)
        my = (K[1] * pc[:, 1] / z + K[3]).reshape(Hp, Wp).astype(np.float32)
        im = cv2.imread(str(P2.WS / "images" / c["name"]))
        mk = cv2.imread(str(P2.WS / "masks" / (c["name"] + ".png")), 0)
        ortho = cv2.remap(im, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
        okm = cv2.remap(mk, mx, my, cv2.INTER_NEAREST, borderValue=0) > 127
        dt = gpu.depth(c)
        D = np.frombuffer(dt.read(), "f4").reshape(c["h"], c["w"])
        dz = cv2.remap(D, mx, my, cv2.INTER_NEAREST, borderValue=0)
        zz = z.reshape(Hp, Wp)
        okm &= (dz > 0) & (np.abs(dz - zz) < 0.02 * zz + 0.15 / s)
        okm &= (z.reshape(Hp, Wp) > 0) & (mx > 3) & (my > 3) & (mx < c["w"] - 4) & (my < c["h"] - 4) & (poly > 0)
        f = ortho.astype(np.float32)
        b_, g_, r_ = f[..., 0], f[..., 1], f[..., 2]
        green = (g_ > 1.06 * r_) & (g_ > 1.12 * b_)
        L = 0.07 * b_ + 0.72 * g_ + 0.21 * r_
        if okm.sum() < 1000:
            continue
        med = np.median(L[okm])
        okm &= ~green & (L > 0.45 * med) & (L < 2.2 * med)
        okm = cv2.morphologyEx(okm.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)) > 0
        # largest clean axis-aligned rectangle
        rect = max_rect(okm)
        if rect is None:
            continue
        y0, x0, h, w = rect
        if min(h, w) < min_side * PPM:
            continue
        crop = ortho[y0:y0 + h, x0:x0 + w]
        cv2.imwrite(str(out / f"patch_{done:02d}.png"), crop)
        json.dump({"frame": c["name"], "season": c["season"], "image_px_per_m": round(rp, 1), "size_m": [round(w / PPM, 2), round(h / PPM, 2)],
                   "ortho_px_per_m": PPM, "plane_normal": n.round(3).tolist()}, open(out / f"patch_{done:02d}.json", "w"))
        used_frames.add(c["name"]); done += 1
        print("patch", done - 1, c["name"], f"{w / PPM:.2f}x{h / PPM:.2f} m", f"{rp:.0f} px/m")


def max_rect(mask):
    """Largest all-true axis-aligned rectangle (histogram method)."""
    H, W = mask.shape
    h = np.zeros(W, int); best = (0, None)
    for y in range(H):
        h = np.where(mask[y], h + 1, 0)
        st = []
        for x in range(W + 1):
            cur = h[x] if x < W else 0
            start = x
            while st and st[-1][1] >= cur:
                sx, sh = st.pop()
                a = sh * (x - sx)
                if a > best[0] and min(sh, x - sx) > 30:
                    best = (a, (y - sh + 1, sx, sh, x - sx))
                start = sx
            st.append((start, cur))
    return best[1]


if __name__ == "__main__":
    part = sys.argv[2] if len(sys.argv) > 2 else "stone"
    if part == "stone":
        run(sys.argv[1], part)
    else:
        run(sys.argv[1], part, maxd=8.0, mincos=0.7, min_area=2.0, min_side=0.35)
