"""Which unmodelled (white placeholder) buildings are most visible from the priority area? Panoramic ray casts against
extruded footprints from pedestrian viewpoints (Güney Meydan, Rectorate, Anderson, Albert Long, main routes)."""
import json, collections
import numpy as np, trimesh
from shapely.geometry import Polygon
from common_ng import NG, CAMPUS
from atlas_refined import compare as Cm
_d = np.load(Cm.PROCESSED_DIR / "terrain_detail.npz"); _x0, _z0, _st, _Y = float(_d["x0"]), float(_d["z0"]), float(_d["step"]), _d["y"]
def ty(x, z):
    x = np.clip(np.asarray(x, float), _x0, _x0 + _st * (_Y.shape[1] - 2)); z = np.clip(np.asarray(z, float), _z0, _z0 + _st * (_Y.shape[0] - 2))
    return Cm.terrain_y(x, z)

c = json.load(open(CAMPUS / "campus.json", encoding="utf-8"))
man = json.load(open(CAMPUS / "production/manifest.json", encoding="utf-8"))
modelled = {"162852663", "162852679", "162767852", "162767850", "162852678", "162852672", "162852660", "162852671", "350966143"}
meshes, ids = [], []
for b in c["buildings"]:
    fp = np.array(b["footprint"])[:, [0, -1]]
    if len(fp) < 3: continue
    cx, cz = fp.mean(0)
    if np.hypot(cx - 110, cz - 70) > 300 or not (-250 < fp.min() and fp.max() < 480): continue
    fp = np.clip(fp, -255, 470)
    poly = Polygon(fp).buffer(0)
    if poly.is_empty or poly.geom_type != "Polygon": continue
    base = float(np.min(ty(fp[:, 0], fp[:, 1])))
    m = trimesh.creation.extrude_polygon(poly, b["height"] + 1.0)
    # extrude_polygon builds in XY, z up -> to campus X, Y up, Z south
    v = m.vertices.copy(); m.vertices = np.column_stack([v[:, 0], v[:, 2] + base - 1.0, v[:, 1]])
    m.fix_normals(); meshes.append(m); ids.append(b["id"])
M = trimesh.util.concatenate(meshes); owner = np.concatenate([[i] * len(m.faces) for i, m in enumerate(meshes)])
VP = {"meydan_c": (115, 62), "meydan_w": (95, 70), "meydan_e": (135, 55), "roundabout": (88, 58), "rect_front": (88, 100),
      "anderson_e": (55, 50), "anderson_s": (40, 70), "alh_front": (140, 110), "route_meydan_hamlin": (150, 62),
      "route_south": (120, 30), "gates": (95, 130), "theo": (85, 20)}
az = np.radians(np.arange(0, 360, 1.0)); el = np.radians(np.arange(-5, 40, 1.0))
A, E = np.meshgrid(az, el); D = np.column_stack([np.sin(A.ravel()) * np.cos(E.ravel()), np.sin(E.ravel()), -np.cos(A.ravel()) * np.cos(E.ravel())])
score = collections.Counter(); per = {}
ri = trimesh.ray.ray_triangle.RayMeshIntersector(M)
for n, (x, z) in VP.items():
    o = np.array([x, float(ty(x, z)) + 1.7, z])
    tri = ri.intersects_first(np.repeat(o[None], len(D), 0), D)
    hit = collections.Counter(ids[owner[t]] for t in tri if t >= 0)
    per[n] = {k: v for k, v in hit.most_common(8) if k.split("-")[-1] not in modelled}
    for k, v in hit.items():
        if k.split("-")[-1] not in modelled: score[k] += v
name = {b["id"]: (b.get("name", ""), b.get("registryId")) for b in c["buildings"]}
rows = [{"id": k, "name": name[k][0], "registryId": name[k][1], "solid_angle_deg2": v} for k, v in score.most_common(20)]
json.dump({"viewpoints": VP, "ranking": rows, "per_view": per}, open(NG / "work/v19/placeholder_visibility.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
for r in rows: print(r)
