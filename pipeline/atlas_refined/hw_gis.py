"""Hamlin (BSC-021) and Washburn (BSC-018) on their official GIS footprints (2026-12-14).

* Architectural specs: the facade layouts were measured on orthophotos of the old Atlas georeference and multiplied by
  1.226 so they filled the OSM outlines. The GIS-validated registration says the true factor is 1.151 (x old georef),
  so every measured length (positions along faces, window sizes, storey and eave heights, roof dimensions) is
  multiplied by K = 1.151 / 1.226, and the frame is re-anchored on the GIS corner and face direction.
  Originals are kept in config/architecture/osm_footprint_v1/ (restore = copy back and rebuild).
* Old Atlas reconstruction asset (mesh + collider in the 0.857 georeference): re-registered with the same GIS
  similarity as the splats, expressed as the asset's position / rotation / scale (files unchanged).
"""
import json
import math
import shutil

import numpy as np

from common import CAMPUS_DIR, DATA_DIR, PIPELINE_DIR, PROCESSED_DIR, read_json, write_json
from atlas_refined import control, geometry as g

SPEC = PIPELINE_DIR / "config" / "architecture"
BACKUP = SPEC / "osm_footprint_v1"
OLD_FACTOR = 1.226
NOT_LENGTH = {"bars", "tol", "surround", "depth", "out_m", "rail_m", "overhang_v2", "rise", "teeth", "sill", "bridge",
              "arch", "kind", "status", "id", "side", "style", "spacing_m_unused"}
FRAMES = {"BSC-021": ("N_corner_hamlin", "H_NE", "GIS north corner (court/passage) toward the SE along the passage face"),
          "BSC-018": ("W_corner", "W_SW", "GIS west corner along the passage face to the south-east")}


def factor():
    return read_json(DATA_DIR / "atlas_refined/alignment/control_points.json")["gis"]["scale_relative_to_old_georef"] / OLD_FACTOR


def _scale(o, k, key=None):
    if key in NOT_LENGTH:
        return o
    if isinstance(o, bool) or o is None or isinstance(o, str):
        return o
    if isinstance(o, (int, float)):
        return round(o * k, 3)
    if isinstance(o, list):
        return [_scale(v, k, key) for v in o]
    if isinstance(o, dict):
        return {kk: _scale(v, k, kk) for kk, v in o.items()}
    return o


def rescale_specs():
    BACKUP.mkdir(exist_ok=True)
    k = factor()
    gis = control.MAP["gis"]
    out = {}
    for bsc, (corner, line, src) in FRAMES.items():
        if not (BACKUP / f"{bsc}.json").exists():
            shutil.copy2(SPEC / f"{bsc}.json", BACKUP / f"{bsc}.json")
        s = read_json(BACKUP / f"{bsc}.json")
        a, b = (np.array(p, float) for p in gis["lines"][line])
        s["frame"] = {"origin_xz": list(gis[corner]), "u_dir_xz": (b - a).round(3).tolist(), "source": src + " (control.MAP['gis'])"}
        s["blocks"] = _scale(s["blocks"], k)
        det = s["detail"]
        for key in ("faces", "string_courses", "inferred"):
            det[key] = _scale(det[key], k)
        det["plinth"] = {**det["plinth"], "top_m": round(det["plinth"]["top_m"] * k, 3)}
        s["standalone"]["scale_note"] = (
            f"Facade layouts were measured on orthophotos of the old Atlas georeference. They were first scaled by {OLD_FACTOR} to fill "
            f"the OSM outline; the GIS-validated registration (data/atlas_refined/alignment) gives 1.151 instead, so all measured "
            f"lengths and heights are now x{k:.4f} of the v1 spec (kept in config/architecture/osm_footprint_v1/). Footprint: official "
            "GIS polygon (registry policy release_protection_for_official_footprint).")
        s["_doc"] = s["_doc"] + " v2 (2026-12-14): rebuilt on the official GIS footprint at the photographically validated scale."
        write_json(SPEC / f"{bsc}.json", s)
        out[bsc] = {"k": round(k, 4), "frame": s["frame"], "eave_m": [b_["eave_m"] for b_ in s["blocks"]]}
    return out


def recon_asset_transform():
    """GIS correction of the old reconstruction asset (applied to reconstruction_assets.json, reversibly)."""
    s, R, t = g.correction()
    p = PROCESSED_DIR / "reconstruction_assets.json"
    bak = DATA_DIR / "atlas_refined" / "alignment" / "reconstruction_assets.before_gis.json"
    if not bak.exists():
        shutil.copy2(p, bak)
    r = read_json(bak)
    a = next(x for x in r["campusAssets"] if x["id"].startswith("recon-seg_TMsyf4WBJ9Q"))
    P = np.array(a["position"], float)
    new = g.old_local_to_local(P[None])[0]
    phi = math.atan2(R[1, 0], R[0, 0])
    a2 = {**a, "position": new.round(3).tolist(), "rotation": [0, round(-phi, 6), 0], "scale": [round(s, 6)] * 3}
    r2 = json.loads(json.dumps(r))
    r2["campusAssets"] = [a2 if x["id"] == a["id"] else x for x in r2["campusAssets"]]
    meta = r2["metadata"][a["id"]]
    meta["registration"] = {"status": "re-registered 2026-12-14 to the official GIS outlines (same similarity as the refined splats)",
                            "scale_relative_to_old_georef": s, "rotation_deg": math.degrees(phi), "translation_xz": t.tolist(),
                            "ty": g.TY, "before": {k: a[k] for k in ("position", "rotation", "scale")},
                            "evidence": "data/atlas_refined/alignment/control_points.json, independent_controls.json",
                            "revert": "copy data/atlas_refined/alignment/reconstruction_assets.before_gis.json back"}
    write_json(p, r2)
    return a2


def check_recon_collider(a2):
    """Collider vertices after the new transform vs the GIS lines (wall faces only)."""
    import trimesh
    m = trimesh.load(CAMPUS_DIR / a2["colliderUrl"], force="mesh")
    V = np.asarray(m.vertices)
    th, s = a2["rotation"][1], a2["scale"][0]
    c, sn = math.cos(th), math.sin(th)
    x = s * (V[:, 0] * c + V[:, 2] * sn) + a2["position"][0]
    z = s * (-V[:, 0] * sn + V[:, 2] * c) + a2["position"][2]
    res = {}
    for k, (p, q) in control.MAP["gis"]["lines"].items():
        p, q = np.array(p), np.array(q)
        d = (q - p) / np.linalg.norm(q - p)
        n = np.array([-d[1], d[0]])
        rel = np.column_stack([x, z]) - p
        tt, rr = rel @ d, rel @ n
        m_ = (tt > 1) & (tt < np.linalg.norm(q - p) - 1) & (np.abs(rr) < 3)
        res[k] = {"vertices": int(m_.sum()), "offset_median_m": round(float(np.median(rr[m_])), 2) if m_.any() else None}
    return res


RECON = "seg_TMsyf4WBJ9Q_385-500s"
IDS = {"BSC-021": "osm-way-162852679", "BSC-018": "osm-way-162852663"}


def recon_collider_gis():
    """New collider for the old reconstruction asset: the (GIS) runtime footprints extruded, in that asset's unchanged
    local frame. The asset's visual mesh, splat registration and transform stay as they are; the original collider
    file is kept. Visual and collision are thus decoupled on purpose: collision follows the validated outline."""
    import trimesh
    from generation.meshes import extrude_footprint
    camp = read_json(CAMPUS_DIR / "campus.json")
    meta = read_json(CAMPUS_DIR / "metadata.json")["buildings"]
    bak = DATA_DIR / "atlas_refined" / "alignment" / "reconstruction_assets.before_gis.json"
    p = PROCESSED_DIR / "reconstruction_assets.json"
    if not bak.exists():
        shutil.copy2(p, bak)
    r = read_json(bak)
    a = next(x for x in r["campusAssets"] if x["id"] == f"recon-{RECON}")
    anchor = np.array(a["position"])
    old_m = r["metadata"][a["id"]]["measuredHeights"]
    cols, rep = {}, {}
    for i, (bsc, bid) in enumerate(IDS.items()):
        b = next(x for x in camp["buildings"] if x["id"] == bid)
        base = meta[bid]["baseElevation"]["y"] - anchor[1]
        top = old_m[bid]["top_p99_m"]
        fp = [[x - anchor[0], z - anchor[2]] for x, z in b["footprint"][:-1]] if b["footprint"][0] == b["footprint"][-1] else \
             [[x - anchor[0], z - anchor[2]] for x, z in b["footprint"]]
        cols[f"c{i}"] = extrude_footprint(fp, [], base - 2.0, base + top)
        rep[bsc] = {"building": bid, "footprint_vertices": len(fp), "footprintSource": meta[bid].get("footprint", {}).get("source"),
                    "base_rel_anchor_m": round(base - 2.0, 2), "top_rel_anchor_m": round(base + top, 2)}
    out = CAMPUS_DIR / "models" / "reconstructions" / f"{RECON}_collider_gis.glb"
    trimesh.Scene(cols).export(out)
    r2 = json.loads(json.dumps(r))
    a2 = next(x for x in r2["campusAssets"] if x["id"] == a["id"])
    a2["colliderUrl"] = f"models/reconstructions/{RECON}_collider_gis.glb"
    r2["metadata"][a["id"]]["colliderRevision"] = {
        "date": "2026-12-14", "collider": a2["colliderUrl"], "previous": a["colliderUrl"],
        "footprints": "official GIS (registry release_protection_for_official_footprint)",
        "note": "visual mesh and transform unchanged (legacy, old 0.857 georeference); only collision follows the validated outlines",
        "revert": "copy data/atlas_refined/alignment/reconstruction_assets.before_gis.json to data/processed/reconstruction_assets.json"}
    write_json(p, r2)
    return rep


def validate():
    """Colliders vs footprints, passage gap, and the photographed walls against every collider."""
    import trimesh
    from shapely.geometry import Polygon, Point
    from atlas_refined.independent import frames
    camp = read_json(CAMPUS_DIR / "campus.json")
    by = {a["id"]: a for a in camp["assets"]}
    polys = {bsc: Polygon(next(x for x in camp["buildings"] if x["id"] == bid)["footprint"]) for bsc, bid in IDS.items()}
    out = {"passage_min_gap_m": round(polys["BSC-021"].distance(polys["BSC-018"]), 2)}

    def world(aid, which):
        a = by[aid]
        sc = trimesh.load(CAMPUS_DIR / a[which], force="scene")
        Vs = []
        for n in sc.graph.nodes_geometry:
            T, gname = sc.graph[n]
            gm = sc.geometry[gname]
            V = trimesh.transformations.transform_points(gm.vertices, T)
            Vs.append((V, gm))
        return a, Vs

    for bsc in IDS:
        aid = f"arch-{bsc}"
        a, Vs = world(aid, "colliderUrl")
        V = np.vstack([v for v, _ in Vs]) * a["scale"][0] + np.array(a["position"])
        fp = polys[bsc]
        dev = max(fp.exterior.distance(Point(x, z)) for x, z in V[:, [0, 2]])
        wt = all(gm.is_watertight for _, gm in Vs)
        av, Vv = world(aid, "url")
        VV = np.vstack([v for v, _ in Vv]) + np.array(av["position"])
        buf = fp.buffer(0.8)
        share = float(np.mean([buf.contains(Point(x, z)) for x, z in VV[::25, [0, 2]]]))
        out[aid] = {"collider_watertight": wt, "collider_max_dev_from_gis_footprint_m": round(dev, 3),
                    "collider_y": [round(float(V[:, 1].min()), 2), round(float(V[:, 1].max()), 2)],
                    "visual_vertex_share_within_footprint_plus_0.8m": round(share, 4), "visual_vertices": int(len(VV))}
    # photographed walls vs runtime footprints (GIS frame)
    C, X = frames()["gis"]
    from atlas_refined.independent import facade_offsets
    fps = [{"id": bsc, "name": bsc, "source": "gis", "poly": p} for bsc, p in polys.items()]
    rows = facade_offsets(C, X, fps, max_cam=12, min_pts=200)
    out["photographed_walls_vs_runtime_footprints"] = rows
    v = np.array([r["offset_m"] for r in rows])
    out["photographed_walls_summary"] = {"edges": int(len(v)), "rms_m": round(float(np.sqrt(np.mean(v ** 2))), 3) if len(v) else None,
                                         "max_abs_m": round(float(np.abs(v).max()), 3) if len(v) else None}
    write_json(DATA_DIR / "architecture" / "hw" / "validation_gis.json", out)
    return out
