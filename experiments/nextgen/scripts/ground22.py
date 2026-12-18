"""Step 22A: v22 paving = v21 paving with shared corners split at support seams (Codex 21B SUPPORT advice).

Codex's runtime verifier (production-ground-v18.ts verifyConformedGround) probes every upward ground_* vertex 0.1 %
toward its own triangle's centre against infrastructure.supportHeight + 0.015 m.  v21 shared vertices between
triangles that belong to different support floors, so one side of every seam failed (647 / 95,490 probes, max 0.61 m).
Here every upward triangle of ground_* (not curbs, not _detail) is unwelded and each of its corners takes the live
support height at exactly the verifier's probe point (queried from the running app with support_query.mjs, read-only).
Where two triangles sharing an edge now disagree by more than 5 mm, a vertical skirt quad closes the gap (normal.y = 0,
so the verifier skips it, as it does for curbs).  Steep faces and the other meshes are copied unchanged.
usage:  python ground22.py points  -> work/v22/ground/probe_in_lod{0,1}.json
        node support_query.mjs work/v22/ground/probe_in_lodN.json work/v22/ground/probe_out_lodN.json   (app on :5173)
        python ground22.py build   -> work/v22/ground/guney_ground_lod{0,1}.glb + report22.json"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import trimesh

NG = Path(__file__).resolve().parents[1]
SRC = NG / "work/v21/ground"
OUT = NG / "work/v22/ground"


def load(l):
    return trimesh.load(SRC / f"guney_ground_lod{l}.glb", process=False)


def targets(s):
    for name, g in s.geometry.items():
        if name.startswith("ground_") and "curb" not in name and not name.endswith("_detail"):
            yield name, g


def probes(g):
    V = np.asarray(g.vertices, np.float32).astype(np.float64)
    F = np.asarray(g.faces)
    T = V[F]                                   # (n,3,3)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    up = n[:, 1] / np.maximum(1e-6, np.linalg.norm(n, axis=1)) > 0.35
    c = T.mean(1, keepdims=True)
    P = T + (c - T) * 0.001                    # verifier probe points
    return up, P


def points():
    OUT.mkdir(parents=True, exist_ok=True)
    for l in (0, 1):
        s = load(l); pts = []
        for name, g in targets(s):
            up, P = probes(g)
            pts.append(P[up][:, :, [0, 2]].reshape(-1))
        a = np.concatenate(pts)
        json.dump({"points": [round(float(v), 7) for v in a]}, open(OUT / f"probe_in_lod{l}.json", "w"))
        print(l, len(a) // 2, "probes")


def build():
    rep = {}
    for l in (0, 1):
        s = load(l)
        H = json.load(open(OUT / f"probe_out_lod{l}.json"))["heights"]
        GE = {}
        k = 0; st = {"probes": 0, "missing": 0, "moved_over_2cm": 0, "skirt_quads": 0, "max_move_m": 0.0}
        for name, g in list(targets(s)):
            up, P = probes(g)
            V = np.asarray(g.vertices, np.float64); F = np.asarray(g.faces)
            uv = np.asarray(g.visual.uv) if getattr(g.visual, "uv", None) is not None else None
            nU = int(up.sum()); h = np.array([np.nan if v is None else v for v in H[k:k + nU * 3]], np.float64).reshape(nU, 3); k += nU * 3
            # unweld upward triangles
            fu = F[up]; NV = V[fu].reshape(-1, 3).copy()
            old = NV[:, 1].copy()
            hy = h.reshape(-1)
            ok = ~np.isnan(hy)
            NV[ok, 1] = hy[ok] + 0.015
            st["probes"] += len(hy); st["missing"] += int((~ok).sum())
            d = np.abs(NV[:, 1] - old); st["moved_over_2cm"] += int((d > 0.02).sum()); st["max_move_m"] = max(st["max_move_m"], float(d.max(initial=0)))
            NUV = uv[fu].reshape(-1, 2) if uv is not None else None
            nf = np.arange(len(NV)).reshape(-1, 3)
            SV, SF, SUV = [], [], []
            base = len(NV)
            # collect upward edges globally (keyed by quantised original endpoints) for skirts across meshes
            OV = V[fu].reshape(-1, 3)
            for t in range(len(fu)):
                for e in range(3):
                    i0, i1 = t * 3 + e, t * 3 + (e + 1) % 3
                    ka = tuple(np.round(OV[i0, [0, 2]] * 1000).astype(int)); kb = tuple(np.round(OV[i1, [0, 2]] * 1000).astype(int))
                    if ka > kb:
                        ka, kb, i0, i1 = kb, ka, i1, i0
                    GE.setdefault((ka, kb), []).append((name, NV[i0].copy(), NV[i1].copy(), None if NUV is None else (NUV[i0], NUV[i1])))
            # steep faces of this mesh: keep with their original vertices
            fs = F[~up]
            KV = V[fs].reshape(-1, 3); KUV = uv[fs].reshape(-1, 2) if uv is not None else None
            off = base + len(SV)
            allV = np.vstack([NV] + ([np.array(SV)] if SV else []) + [KV])
            allF = np.vstack([nf] + ([np.array(SF)] if SF else []) + [np.arange(len(KV)).reshape(-1, 3) + off])
            m = trimesh.Trimesh(allV, allF, process=False)
            if uv is not None:
                allUV = np.vstack([NUV] + ([np.array(SUV)] if SUV else []) + [KUV])
                m.visual = trimesh.visual.TextureVisuals(uv=allUV, material=g.visual.material)
            else:
                m.visual = g.visual.copy()
            s.geometry[name] = m
        assert k == len(H), (k, len(H))
        # skirts: an edge shared by two triangles (same or different mesh) whose sides now differ by > 5 mm
        add = {}
        for key, occ in GE.items():
            if len(occ) != 2:
                continue
            (n1, a1, b1, u1), (n2, a2, b2, u2) = occ
            if max(abs(a1[1] - a2[1]), abs(b1[1] - b2[1])) <= 0.005:
                continue
            add.setdefault(n1, []).append(([a1, b1, b2, a2], None if u1 is None else [u1[0], u1[1], u1[1], u1[0]]))
            st["skirt_quads"] += 1
        for name, quads in add.items():
            g = s.geometry[name]; V0 = np.asarray(g.vertices); F0 = np.asarray(g.faces); n0 = len(V0)
            QV = np.array([q for qq, _ in quads for q in qq]); QF = []
            for i in range(len(quads)):
                o = n0 + 4 * i
                QF += [[o, o + 1, o + 2], [o, o + 2, o + 3], [o, o + 2, o + 1], [o, o + 3, o + 2]]
            m = trimesh.Trimesh(np.vstack([V0, QV]), np.vstack([F0, QF]), process=False)
            if getattr(g.visual, "uv", None) is not None:
                QU = np.array([u for _, uu in quads for u in uu])
                m.visual = trimesh.visual.TextureVisuals(uv=np.vstack([g.visual.uv, QU]), material=g.visual.material)
            s.geometry[name] = m
        st["max_move_m"] = round(st["max_move_m"], 3)
        s.export(OUT / f"guney_ground_lod{l}.glb")
        rep[f"lod{l}"] = st
        print(l, st)
    json.dump({"source": "work/v21/ground (Step 21A paving)", "support": "live app infrastructure.supportHeight at the verifier probe points",
               "result": rep}, open(OUT / "report22.json", "w"), indent=1)


if __name__ == "__main__":
    {"points": points, "build": build}[sys.argv[1]]()
