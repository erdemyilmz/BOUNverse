"""Method C input: photogrammetric ground-level surfaces (paving, stairs, curbs, retaining walls, terrace, low walls)
from the masked multi-video OpenMVS mesh, kept only where the evidence is good, joined to the clean GIS buildings.
Kept faces: inside the benchmark zone, outside the Hamlin/Washburn footprints (shrunk 0.4 m, the projected facades
own those), at most 2.5 m above the corrected terrain, within 12 m of a camera that filmed them (dense stereo
degrades quickly with distance on 0.9 MP frames), largest connected pieces only. Writes work/hybrid/groundpg_local.ply
and residuals vs terrain (alignment check: the photogrammetric ground should sit on the GIS-corrected terrain)."""
import json
import sys

import numpy as np
import trimesh
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, Point
from shapely.prepared import prep

from common_ng import NG, CAMPUS, ZONE, colmap_to_local
from atlas_refined import compare as Cm

OUT = NG / "work/hybrid"


def main(src):
    OUT.mkdir(parents=True, exist_ok=True)
    m = trimesh.load(src, process=False)
    V = colmap_to_local(m.vertices)
    F = m.faces
    c = V[F].mean(1)
    k = (c[:, 0] > ZONE["x"][0]) & (c[:, 0] < ZONE["x"][1]) & (c[:, 2] > ZONE["z"][0]) & (c[:, 2] < ZONE["z"][1])
    camp = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    polys = [prep(Polygon(b["footprint"]).buffer(-0.4)) for b in camp["buildings"] if b.get("registryId") in ("BSC-018", "BSC-021")]
    import shapely
    inside = np.zeros(len(c), bool)
    for b in camp["buildings"]:
        if b.get("registryId") in ("BSC-018", "BSC-021"):
            inside |= shapely.contains_xy(Polygon(b["footprint"]).buffer(-0.4), c[:, 0], c[:, 2])
    ty = Cm.terrain_y(c[:, 0], c[:, 2])
    dh = c[:, 1] - ty
    cams = np.load(NG / "work/cams_local.npy") if (NG / "work/cams_local.npy").exists() else None
    d, _ = cKDTree(cams).query(c)
    k &= ~inside & (dh < 2.5) & (dh > -1.5) & (d < 12.0)
    mm = trimesh.Trimesh(V, F[k], process=False)
    mm.remove_unreferenced_vertices()
    comps = mm.split(only_watertight=False)
    comps = sorted(comps, key=lambda x: -len(x.faces))
    keep = [x for x in comps if len(x.faces) >= 2000]
    out = trimesh.util.concatenate(keep)
    out.export(OUT / "groundpg_local.ply")
    cc = out.triangles_center
    r = cc[:, 1] - Cm.terrain_y(cc[:, 0], cc[:, 2])
    flat = np.abs(out.face_normals[:, 1]) > 0.95
    st = {"source": str(src), "faces_in": int(len(F)), "faces_kept": int(len(out.faces)), "components": len(keep),
          "area_m2": round(float(out.area), 1),
          "flat_faces_height_above_terrain_m_p5_50_95": np.percentile(r[flat], [5, 50, 95]).round(3).tolist() if flat.any() else None}
    (OUT / "groundpg_stats.json").write_text(json.dumps(st, indent=1))
    print(st)


if __name__ == "__main__":
    main(sys.argv[1])
