"""Method B input: the GIS-accurate architecture + terrain + stairs of the benchmark zone as one mesh, subdivided
so that each triangle can take its own photograph, written in the COLMAP frame for OpenMVS TextureMesh.
Outputs work/proxy/{proxy_colmap.ply, proxy_local.ply, labels.npy, parts.json} and an alignment overlay."""
import json

import numpy as np
import trimesh

from common_ng import NG, ZONE, CAMPUS, asset, load_local, local_to_colmap

OUT = NG / "work/proxy"
MAX_EDGE = 0.50
NO_SUBDIV = ("_trim", "_frame", "_iron", "_recess")   # already finely tessellated details


def crop(m, pad=0.0):
    c = m.triangles_center
    k = (c[:, 0] > ZONE["x"][0] - pad) & (c[:, 0] < ZONE["x"][1] + pad) & (c[:, 2] > ZONE["z"][0] - pad) & (c[:, 2] < ZONE["z"][1] + pad)
    return m.submesh([np.where(k)[0]], append=True) if k.any() else None


def subdiv(m, edge=MAX_EDGE):
    v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, max_edge=edge, max_iter=12)
    return trimesh.Trimesh(v, f, process=False)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts, meshes = [], []
    for b in ("BSC-018", "BSC-021"):
        a = asset(f"arch-{b}")
        for name, m in load_local(a["url"], a["position"]):
            parts.append({"name": name, "kind": "architecture", "source": a["url"]}); meshes.append(m)
    c = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    for a in c["assets"]:
        if a["type"] == "stairs":
            p = np.array(a["position"])
            if ZONE["x"][0] <= p[0] <= ZONE["x"][1] and ZONE["z"][0] <= p[2] <= ZONE["z"][1]:
                for name, m in load_local(a["url"], a["position"]):
                    parts.append({"name": f"{a['id']}:{name}", "kind": "stairs", "source": a["url"]}); meshes.append(m)
    for name, m in load_local(c["terrain"]["modelUrl"], [0, 0, 0]):
        m = crop(m)
        if m is not None:
            parts.append({"name": "terrain:" + name, "kind": "terrain", "source": c["terrain"]["modelUrl"]}); meshes.append(m)
    a = asset("guney-hardscape")
    for name, m in load_local(a["url"], a["position"]):
        m = crop(m)
        if m is not None:
            parts.append({"name": "hardscape:" + name, "kind": "hardscape", "source": a["url"]}); meshes.append(m)
    V, F, L = [], [], []
    off = 0
    for i, m in enumerate(meshes):
        if not parts[i]["name"].endswith(NO_SUBDIV):
            m = subdiv(m)
        V.append(m.vertices); F.append(m.faces + off); L.append(np.full(len(m.faces), i)); off += len(m.vertices)
        parts[i]["faces"] = int(len(m.faces))
    V, F, L = np.vstack(V), np.vstack(F), np.concatenate(L)
    loc = trimesh.Trimesh(V, F, process=False)
    loc.export(OUT / "proxy_local.ply")
    trimesh.Trimesh(local_to_colmap(V), F, process=False).export(OUT / "proxy_colmap.ply")
    np.save(OUT / "labels.npy", L.astype(np.int16))
    (OUT / "parts.json").write_text(json.dumps(parts, indent=1, ensure_ascii=False), encoding="utf-8")
    print(len(F), "faces", len(V), "verts"); [print(p["kind"], p["name"], p["faces"]) for p in parts]


if __name__ == "__main__":
    main()
