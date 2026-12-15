"""Independent checks of the GIS-based registration (2026-12-14).

The similarity that places the photographic model was fitted to three Hamlin/Washburn corners and four facade lines
(atlas_refined/control.py). Here it is tested against evidence NOT used in that fit:

  facades   every other building edge (official GIS footprints, cbs.bogazici.edu.tr ykr_yapi, and OSM) that the walk
            sees: signed distance from the edge to the photographed wall (COLMAP points 1-9 m above the walker ground,
            within 3 m of the edge, between its ends). 0 = the wall stands on the mapped line.
  paths     mapped footway centrelines vs the camera walk (lateral offset where the walk follows the path).
  vertical  camera height above the photographic ground (scale cue independent of any map).
The same evidence is evaluated under the OSM-based fit (scale 1.19), so the two candidate registrations can be
compared on equal terms.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon, shape

from common import CAMPUS_DIR, DATA_DIR, PROCESSED_DIR, read_json, write_json
from atlas_refined import control, geometry as g

OUT = DATA_DIR / "atlas_refined" / "alignment"
FITTED = {"BSC-021", "BSC-018"}       # Hamlin, Washburn: their faces were used in the fit


def _frame():
    from geospatial.projection import LocalFrame
    o = read_json(CAMPUS_DIR / "campus.json")["origin"]
    return LocalFrame(o["lat"], o["lon"], o["elevation"])


def gis_footprints():
    fr = _frame()
    out = []
    for f in read_json(PROCESSED_DIR / "building_footprints.geojson")["features"]:
        p = f["properties"]
        if "GIS" not in (p.get("footprint_source") or ""):
            continue
        geo = shape(f["geometry"])
        geo = geo if geo.geom_type == "Polygon" else max(geo.geoms, key=lambda q: q.area)
        lon, lat = np.array(geo.exterior.coords).T
        x, z = fr.lonlat_to_xz(lon, lat)
        out.append({"id": p["id"], "name": p.get("name_en") or p.get("name_tr"), "source": "gis", "poly": Polygon(np.column_stack([x, z]))})
    return out


def osm_footprints():
    c = read_json(CAMPUS_DIR / "campus.json")
    meta = read_json(CAMPUS_DIR / "metadata.json")["buildings"]
    return [{"id": b["id"], "registry": meta.get(b["id"], {}).get("registryId"), "name": b.get("name"), "source": "osm",
             "poly": Polygon(b["footprint"])} for b in c["buildings"] if meta.get(b["id"], {}).get("footprint", {}).get("source") == "OpenStreetMap"]


def frames():
    """Walker ground, camera centres and wall points (campus local) under the adopted GIS fit and the OSM fit."""
    names = g.views().names
    C = np.array([g.cam_matrices(n)[1] for n in names]) + g.OFFSET
    ids, X, err, tl = g.points3d()
    X = X[(err < 1.5) & (tl >= 3)] + g.OFFSET
    out = {"gis": (C, X)}
    # OSM alternative: undo the GIS correction, apply the OSM similarity (same old georef underneath)
    fo = control.fit("osm")
    s, R, t = fo["scale_relative_to_old_georef"], np.array(fo["R"]), np.array(fo["translation"])

    def to_osm(L):
        O = g.local_to_old_local(L - g.OFFSET + g.OFFSET)   # campus local -> old local
        xz = (s * (R @ O[:, [0, 2]].T)).T + t
        return np.column_stack([xz[:, 0], s * O[:, 1] + g.TY, xz[:, 1]])
    out["osm"] = (to_osm(C), to_osm(X))
    return out


def facade_offsets(C, X, footprints, max_cam=70.0, band=4.0, min_pts=15):
    tree = cKDTree(C[:, [0, 2]])
    gy = cKDTree(C[:, [0, 2]])
    rows = []
    for fp in footprints:
        ring = np.array(fp["poly"].exterior.coords)
        if fp["poly"].distance(Point(*np.median(C[:, [0, 2]], 0))) > 200:
            continue
        cen = np.array(fp["poly"].centroid.coords[0])
        for i in range(len(ring) - 1):
            a, b = ring[i], ring[i + 1]
            L = np.linalg.norm(b - a)
            if L < 4:
                continue
            mid = (a + b) / 2
            dc, ci = tree.query(mid)
            if dc > max_cam:
                continue
            d = (b - a) / L
            n = np.array([-d[1], d[0]])
            if (cen - mid) @ n > 0:
                n = -n                                    # outward normal
            if (C[ci, [0, 2]] - mid) @ n < 0:
                continue                                  # camera behind the face: not seen from outside
            rel = X[:, [0, 2]] - a
            tt = rel @ d
            r = rel @ n
            _, gi = gy.query(X[:, [0, 2]])
            hgt = X[:, 1] - (C[gi, 1] - 1.4)
            m = (tt > 0.15 * L) & (tt < 0.85 * L) & (np.abs(r) < band) & (hgt > 1.0) & (hgt < 9.0)
            if m.sum() < min_pts:
                continue
            # the wall: densest 0.5 m slab in r (vegetation and people scatter, the wall stacks)
            h, e = np.histogram(r[m], bins=np.arange(-band, band + 0.01, 0.25))
            k = int(np.argmax(np.convolve(h, [1, 1], "same")))
            sel = m & (np.abs(r - (e[k] + 0.125)) < 0.6)
            if sel.sum() < min_pts * 0.6:
                continue
            off = float(np.median(r[sel]))
            rows.append({"in_fit": in_fit(a, b, fp["source"]), "building": fp["id"], "name": fp.get("name"), "source": fp["source"], "edge": i,
                         "a": a.round(2).tolist(), "b": b.round(2).tolist(), "length_m": round(L, 1),
                         "camera_distance_m": round(float(dc), 1), "points": int(sel.sum()),
                         "offset_m": round(off, 2), "spread_m": round(float(np.percentile(r[sel], 84) - np.percentile(r[sel], 16)) / 2, 2)})
    return rows


def path_offsets(C, max_gap=1.5):
    c = read_json(CAMPUS_DIR / "campus.json")
    out = []
    for p in c["paths"]:
        if p["type"] not in ("footway", "path", "pedestrian", "steps"):
            continue
        line = LineString(np.array(p["points"])[:, [0, 2]])
        d = np.array([line.distance(Point(x, z)) for x, z in C[:, [0, 2]]])
        on = d < max(p["width"] / 2 + max_gap, 2.5)
        if on.sum() < 15:
            continue
        sd = []
        for x, z in C[on][:, [0, 2]]:
            s = line.project(Point(x, z))
            q = np.array(line.interpolate(s).coords[0])
            q2 = np.array(line.interpolate(min(s + 0.5, line.length)).coords[0])
            dd = (q2 - q) / max(np.linalg.norm(q2 - q), 1e-6)
            sd.append(((np.array([x, z]) - q) @ np.array([-dd[1], dd[0]])))
        out.append({"path": p["id"], "type": p["type"], "width_m": p["width"], "cameras": int(on.sum()),
                    "lateral_offset_median_m": round(float(np.median(sd)), 2), "abs_p90_m": round(float(np.percentile(np.abs(sd), 90)), 2)})
    return out


def in_fit(a, b, source):
    """Edge lies on one of the four facade lines used in the fit (angle < 4 deg, midpoint within 0.8 m)."""
    d = (np.asarray(b) - a) / np.linalg.norm(np.asarray(b) - a)
    mid = (np.asarray(a) + b) / 2
    for p, q in control.MAP[source]["lines"].values():
        p, q = np.array(p, float), np.array(q, float)
        e = (q - p) / np.linalg.norm(q - p)
        if abs(d @ e) > np.cos(np.radians(4)) and abs((mid - p) @ np.array([-e[1], e[0]])) < 0.8:
            return True
    return False


def summarize(rows, exclude=()):
    v = np.array([r["offset_m"] for r in rows if not r["in_fit"] and r["building"] not in exclude])
    if not len(v):
        return {"edges": 0}
    return {"edges": int(len(v)), "median_m": round(float(np.median(v)), 2), "mean_m": round(float(v.mean()), 2),
            "rms_m": round(float(np.sqrt(np.mean(v ** 2))), 2), "abs_p90_m": round(float(np.percentile(np.abs(v), 90)), 2)}


def run():
    F = frames()
    gis, osm = gis_footprints(), osm_footprints()
    res = {"_doc": __doc__, "registrations": {}}
    for reg, (C, X) in F.items():
        fg = facade_offsets(C, X, gis)
        fo = facade_offsets(C, X, osm)
        res["registrations"][reg] = {
            "facades_vs_gis": fg, "facades_vs_osm": fo,
            "summary_independent_vs_gis": summarize(fg), "summary_independent_vs_osm": summarize(fo),
            "summary_fit_edges_vs_gis": {"edges": sum(r["in_fit"] for r in fg),
                                         "rms_m": round(float(np.sqrt(np.mean([r["offset_m"] ** 2 for r in fg if r["in_fit"]] or [np.nan]))), 2)},
            "summary_fit_edges_vs_osm": {"edges": sum(r["in_fit"] for r in fo),
                                         "rms_m": round(float(np.sqrt(np.mean([r["offset_m"] ** 2 for r in fo if r["in_fit"]] or [np.nan]))), 2)},
            "paths": path_offsets(C),
            "camera_y_span_m": round(float(np.ptp(C[:, 1])), 2)}
    write_json(OUT / "independent_controls.json", res)
    return res
