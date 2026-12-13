"""Keep stair flights clear of building walls (QA-03).

OSM stair centre lines are drawn freehand and their width is usually untagged (the game uses a 2.5 m
estimate). Where the stair corridor overlaps a building footprint, a player walking up the flight brushes
the building's collider. Within the mapping uncertainty (~1 m), the flight is shifted sideways away from
the building; if that is not enough, it is narrowed (never below `min_width_m`). Every change is recorded
on the path (`geometryAdjusted`) and in the terrain refinement report."""
from __future__ import annotations

import numpy as np
from shapely.affinity import translate
from shapely.geometry import LineString, Polygon


def clear_stairs(paths, buildings, clearance_m=0.3, max_shift_m=1.5, min_width_m=1.4):
    polys = [(b["id"], Polygon(b["footprint"])) for b in buildings]
    out = []
    for p in paths:
        if p.get("highway") != "steps" or p.get("tunnel"):
            continue
        pts = np.asarray(p["points"], float)
        line = LineString(pts[:, [0, 2]])
        half = p["width"] / 2

        def hits(ln, hw):
            return [(bid, g) for bid, g in polys if g.distance(ln) < hw + clearance_m]
        bad = hits(line, half)
        if not bad:
            continue
        d = line.coords[-1][0] - line.coords[0][0], line.coords[-1][1] - line.coords[0][1]
        n = np.array([-d[1], d[0]]) / max(np.hypot(*d), 1e-9)
        # push away from the offending buildings (sum of directions from the building to the line)
        away = np.zeros(2)
        for _, g in bad:
            c = np.array(g.centroid.coords[0]); m = np.array(line.interpolate(line.project(g.centroid)).coords[0])
            away += (m - c) / max(np.linalg.norm(m - c), 1e-9)
        sgn = 1.0 if away @ n >= 0 else -1.0
        best = None
        for shift in np.arange(0.1, max_shift_m + 1e-6, 0.1):
            ln = translate(line, *(n * sgn * shift))
            if not hits(ln, half):
                best = (shift, ln, p["width"])
                break
        if best is None:   # shift to the maximum and narrow to fit
            ln = translate(line, *(n * sgn * max_shift_m))
            dist = min(g.distance(ln) for _, g in polys if g.distance(ln) < half + clearance_m + 5) if polys else half
            w = max(min_width_m, 2 * (dist - clearance_m))
            best = (max_shift_m, ln, round(min(p["width"], w), 2))
        shift, ln, w = best
        if hits(ln, w / 2):
            out.append({"path": p["id"], "buildings": [bid for bid, _ in bad], "resolved": False, "changed": False,
                        "note": "stair corridor overlaps a building by more than the mapping uncertainty allows to correct; "
                                "left unchanged (likely a covered/indoor stair or a footprint error)"})
            continue
        before = {"overlap_m2": round(sum(g.intersection(line.buffer(half)).area for _, g in bad), 2),
                  "min_clearance_m": round(min(g.distance(line) for _, g in bad) - half, 2)}
        new_xy = np.array(ln.coords)
        p["points"] = [[round(float(x), 3), float(y), round(float(z), 3)] for (x, z), y in zip(new_xy, pts[:, 1])]
        p["width"] = float(w)
        after_hits = hits(ln, w / 2)
        rec = {"path": p["id"], "buildings": [bid for bid, _ in bad], "shift_m": round(float(shift), 2), "width_before_m": round(half * 2, 2),
               "width_after_m": w, "before": before,
               "after_min_clearance_m": round(min(g.distance(ln) for _, g in polys if g.distance(ln) < 10) - w / 2, 2),
               "resolved": not after_hits,
               "note": "OSM stair line shifted sideways within mapping uncertainty to clear the building wall (QA-03 class of snag)"}
        p["geometryAdjusted"] = rec
        out.append(rec)
    return out
