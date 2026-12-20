"""Step 23A: maritime contract for Codex's ambient traffic (bounverse.maritime.v1 + bounverse.maritime-routes.v1).

Builds the vessel GLBs (ships23), compresses them with gltfpack (meshopt; named nodes, materials and extras kept so
the nav-light / wake empties survive), derives plausible routes on the sea mask, and publishes to
frontend/public/campus/production/maritime/v23/ (manifest.json, routes.json, *.glb).  The production manifest is not
touched: Codex opts in by loading maritime/v23/manifest.json.

Routes are PLAUSIBLE AMBIENT PATTERNS, not live or historical AIS traffic:
  transit lanes   centreline of the strait from the sea mask, northbound on the east (Asian) half and southbound on the
                  west (European) half (right-hand traffic, as in the Istanbul Strait traffic separation scheme;
                  lane geometry inferred, not the official TSS coordinates)
  ferry lines     zig-zag passenger lines between pier positions (OSM amenity=ferry_terminal where fetched, otherwise
                  estimated pier coordinates), paths routed through water (Dijkstra on an 40 m sea grid)
  crossings       short cross-strait motor-boat shuttles
  leisure areas   loiter polygons for yachts / fishing boats near the shores (inferred)
usage: python -m bosphorus23.maritime23"""
from __future__ import annotations

import hashlib
import heapq
import json
import shutil
import subprocess

import cv2
import numpy as np

from bosphorus.osmgeo import F
from bosphorus23 import ships23
from common import CAMPUS_DIR, DATA_DIR

ROOT = DATA_DIR.parent
SRC = DATA_DIR / "bosphorus/v23/maritime"
PUB = CAMPUS_DIR / "production/maritime/v23"
GLTFPACK = ROOT / "experiments/nextgen/tools/gltfpack/gltfpack.exe"
# estimated pier positions (lat, lon), replaced by OSM ferry terminals within 250 m when those are available
PIERS = {
    "Ortakoy": (41.0473, 29.0268), "Beylerbeyi": (41.0446, 29.0434), "Kurucesme": (41.0596, 29.0352),
    "Cengelkoy": (41.0509, 29.0523), "Arnavutkoy": (41.0682, 29.0442), "Bebek": (41.0772, 29.0444),
    "Kandilli": (41.0746, 29.0594), "Rumelihisari": (41.0846, 29.0566), "Anadoluhisari": (41.0840, 29.0663),
    "Emirgan": (41.1052, 29.0567), "Kanlica": (41.0996, 29.0657), "Istinye": (41.1129, 29.0591),
    "Cubuklu": (41.1070, 29.0791), "Yenikoy": (41.1217, 29.0689),
}


def sea_grid(step=40.0):
    g = np.load(DATA_DIR / "bosphorus/grid.npz")
    sea = g["sea"].astype(np.uint8); s0 = float(g["step"])
    k = int(step / s0)
    H, W = sea.shape[0] // k * k, sea.shape[1] // k * k
    m = sea[:H, :W].reshape(H // k, k, W // k, k).mean((1, 3)) > 0.75
    n, lab = cv2.connectedComponents(m.astype(np.uint8))
    big = np.argmax(np.bincount(lab.ravel())[1:]) + 1
    m = lab == big
    dist = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5) * step
    return m, dist, float(g["x0"]), float(g["z0"]), step


def to_ij(x, z, G):
    m, d, x0, z0, st = G
    return int(round((z - z0) / st)), int(round((x - x0) / st))


def to_xz(i, j, G):
    m, d, x0, z0, st = G
    return x0 + j * st, z0 + i * st


def snap(x, z, G, min_d=60.0):
    m, d, *_ = G
    i, j = to_ij(x, z, G)
    ii, jj = np.nonzero(d >= min_d)
    k = np.argmin((ii - i) ** 2 + (jj - j) ** 2)
    return int(ii[k]), int(jj[k])


def route(a, b, G, keep=90.0):
    """water path a -> b (grid cells), cost penalises water closer than `keep` metres to the shore"""
    m, d, *_ = G
    cost = 1.0 + np.clip((keep - d) / keep, 0, 1) * 6
    cost[~m] = np.inf
    H, W = m.shape; best = {a: 0.0}; prev = {}; pq = [(0.0, a)]
    nb = [(-1, 0, 1), (1, 0, 1), (0, -1, 1), (0, 1, 1), (-1, -1, 1.414), (-1, 1, 1.414), (1, -1, 1.414), (1, 1, 1.414)]
    while pq:
        c, u = heapq.heappop(pq)
        if u == b: break
        if c > best.get(u, 1e18): continue
        for di, dj, w in nb:
            v = (u[0] + di, u[1] + dj)
            if not (0 <= v[0] < H and 0 <= v[1] < W) or not m[v]: continue
            nc = c + w * cost[v]
            if nc < best.get(v, 1e18): best[v] = nc; prev[v] = u; heapq.heappush(pq, (nc, v))
    p = [b]
    while p[-1] != a: p.append(prev[p[-1]])
    P = np.array([to_xz(i, j, G) for i, j in p[::-1]])
    return smooth(P)


def smooth(P, it=3):
    P = np.asarray(P, float)
    for _ in range(it):
        if len(P) < 4: break
        Q = [P[0]]
        for a, b in zip(P[:-1], P[1:]): Q += [0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b]
        Q.append(P[-1]); P = np.array(Q)
    # decimate to ~40 m spacing
    out = [P[0]]
    for p in P[1:-1]:
        if np.linalg.norm(p - out[-1]) >= 40: out.append(p)
    out.append(P[-1])
    return [[round(float(x), 1), round(float(z), 1)] for x, z in out]


def lanes(G):
    m, d, x0, z0, st = G
    mid, wid, zs = [], [], []
    for i in range(m.shape[0]):
        row = m[i]
        if not row.any(): continue
        # longest run of water in this row = the strait (bays and harbours are shorter)
        r = np.diff(np.r_[0, row.astype(int), 0]); s = np.nonzero(r == 1)[0]; e = np.nonzero(r == -1)[0]
        k = np.argmax(e - s)
        if (e[k] - s[k]) * st < 450: continue
        mid.append(x0 + (s[k] + e[k] - 1) / 2 * st); wid.append((e[k] - s[k]) * st); zs.append(z0 + i * st)
    mid, wid, zs = map(np.array, (mid, wid, zs))
    ker = np.exp(-np.linspace(-2, 2, 25) ** 2); ker /= ker.sum()
    pad = lambda a: np.convolve(np.r_[[a[0]] * 12, a, [a[-1]] * 12], ker, "valid")
    ms, ws = pad(mid), pad(wid)
    lane_off = np.clip(ws * 0.18, 90, 400)
    nb = [[round(float(x + o), 1), round(float(z), 1)] for x, o, z in zip(ms, lane_off, zs)][::-1]    # northbound: south -> north (z decreasing)
    sb = [[round(float(x - o), 1), round(float(z), 1)] for x, o, z in zip(ms, lane_off, zs)]
    thin = lambda L: [p for k, p in enumerate(L) if k % 3 == 0 or k == len(L) - 1]
    return thin(nb), thin(sb), float(np.median(ws))


def piers(G):
    out = {}
    osm = {}
    f = DATA_DIR / "raw/osm/bosphorus23/waterfront.json"
    if f.exists():
        for el in json.load(open(f, encoding="utf-8"))["elements"]:
            t = el.get("tags", {})
            if t.get("amenity") == "ferry_terminal":
                lat, lon = (el["lat"], el["lon"]) if el["type"] == "node" else (el["center"]["lat"], el["center"]["lon"]) if "center" in el else (el["geometry"][0]["lat"], el["geometry"][0]["lon"])
                osm[(lat, lon)] = t.get("name", "")
    for name, (lat, lon) in PIERS.items():
        x, z = F.lonlat_to_xz([lon], [lat]); x, z = float(x[0]), float(z[0]); ev = "estimated"
        best = None
        for (la, lo), nm in osm.items():
            ox, oz = F.lonlat_to_xz([lo], [la]); dd = np.hypot(ox[0] - x, oz[0] - z)
            if dd < 250 and (best is None or dd < best[0]): best = (dd, float(ox[0]), float(oz[0]), nm)
        if best: x, z, ev = best[1], best[2], f"observed (OSM ferry_terminal '{best[3]}')"
        out[name] = {"pier_xz": [round(x, 1), round(z, 1)], "evidence": ev, "cell": snap(x, z, G)}
    return out


def pack(src, dst):
    r = subprocess.run([str(GLTFPACK), "-i", str(src), "-o", str(dst), "-cc", "-kn", "-km", "-ke", "-vp", "14"], capture_output=True, text=True)
    if r.returncode or not dst.exists():
        shutil.copyfile(src, dst); return "raw (gltfpack failed: " + r.stderr[-120:] + ")"
    return "meshopt (gltfpack -cc -kn -km -ke -vp 14)"


def main():
    vessels, mats = ships23.main()
    PUB.mkdir(parents=True, exist_ok=True)
    for v in vessels:
        for k, L in v["lods"].items():
            src = SRC / L["url"].split("/")[-1]; dst = PUB / src.name
            L["encoding"] = pack(src, dst)
            b = dst.read_bytes(); L["bytes"] = len(b); L["sha256"] = hashlib.sha256(b).hexdigest(); L["master_bytes"] = src.stat().st_size
    G = sea_grid()
    nb, sb, wmed = lanes(G)
    P = piers(G)
    sea_y = float(json.load(open(DATA_DIR / "bosphorus/water/water.json"))["sea_y"])
    line = lambda names: [P[n] for n in names]

    def path(names, keep=90.0):
        pts = []
        for a, b in zip(names[:-1], names[1:]):
            seg = route(tuple(P[a]["cell"]), tuple(P[b]["cell"]), G, keep)
            pts += seg if not pts else seg[1:]
        return pts
    ferry_lines = [
        {"id": "ferry_bosphorus_zigzag", "vessel": ["ferry_bosphorus"], "stops": ["Ortakoy", "Cengelkoy", "Arnavutkoy", "Kandilli", "Bebek", "Anadoluhisari", "Rumelihisari", "Kanlica", "Emirgan", "Istinye", "Yenikoy"],
         "dwell_s": [60, 150], "speed_kn": [10, 13], "headway_min": [30, 60], "double_ended": True},
        {"id": "ferry_upper_shuttle", "vessel": ["ferry_bosphorus", "ferry_catamaran"], "stops": ["Bebek", "Kandilli", "Anadoluhisari", "Kanlica", "Emirgan"],
         "dwell_s": [45, 120], "speed_kn": [10, 14], "headway_min": [40, 90], "double_ended": True},
        {"id": "seabus_express", "vessel": ["ferry_catamaran"], "stops": ["Ortakoy", "Bebek", "Emirgan", "Yenikoy"], "dwell_s": [40, 90], "speed_kn": [18, 26], "headway_min": [60, 120]},
    ]
    for f in ferry_lines: f["polyline"] = path(f["stops"])
    crossings = []
    for a, b in (("Rumelihisari", "Anadoluhisari"), ("Bebek", "Kandilli"), ("Emirgan", "Kanlica"), ("Istinye", "Cubuklu"), ("Kurucesme", "Cengelkoy")):
        crossings.append({"id": f"motor_{a}_{b}".lower(), "vessel": ["motor_passenger"], "stops": [a, b], "polyline": path([a, b], 60.0),
                          "dwell_s": [120, 300], "speed_kn": [8, 11], "headway_min": [15, 30]})
    def area(lat, lon, r):
        x, z = F.lonlat_to_xz([lon], [lat]); i, j = snap(float(x[0]), float(z[0]), G, 80)
        cx, cz = to_xz(i, j, G); return {"centre_xz": [round(cx, 1), round(cz, 1)], "radius_m": r}
    leisure = [
        dict(id="bebek_bay_moorings", vessels=["yacht_motor", "yacht_sail"], behaviour="moored or slow loiter", count=[6, 14], **area(41.0790, 29.0450, 220)),
        dict(id="kurucesme_arnavutkoy_sailing", vessels=["yacht_sail", "yacht_motor"], behaviour="slow loiter, tack across the wind", count=[2, 6], **area(41.0640, 29.0400, 450)),
        dict(id="kandilli_shore_fishing", vessels=["fishing_purse"], behaviour="slow drift near the Asian shore", count=[1, 3], **area(41.0700, 29.0610, 300)),
        dict(id="istinye_bay_yachts", vessels=["yacht_motor"], behaviour="moored", count=[4, 10], **area(41.1120, 29.0570, 200)),
    ]
    routes = {
        "schema": "bounverse.maritime-routes.v1", "step": "23A",
        "disclaimer": "Plausible ambient traffic patterns for visual atmosphere. They do not represent live, historical or official AIS / VTS traffic, timetables or the official traffic separation scheme coordinates.",
        "frame": "campus-local metres: X east, Z south; polylines are [x, z] on the sea surface (y = sea_y)",
        "sea_y": sea_y, "heading_convention": "vessel +X (bow) is aligned with the polyline direction",
        "transit_lanes": [
            {"id": "transit_northbound", "direction": "south -> north", "side": "east (Asian) half", "polyline": nb, "lane_width_m": 180,
             "vessel_mix": {"cargo_bulk": 0.3, "cargo_container": 0.2, "tanker_product": 0.2, "cargo_general": 0.25, "tug": 0.05},
             "speed_kn": [8, 12], "spacing_m": [1500, 4000], "evidence": "inferred lane geometry; right-hand traffic as in the strait's TSS"},
            {"id": "transit_southbound", "direction": "north -> south", "side": "west (European) half", "polyline": sb, "lane_width_m": 180,
             "vessel_mix": {"cargo_bulk": 0.3, "cargo_container": 0.2, "tanker_product": 0.2, "cargo_general": 0.25, "tug": 0.05},
             "speed_kn": [8, 12], "spacing_m": [1500, 4000], "evidence": "inferred lane geometry"}],
        "ferry_lines": ferry_lines, "crossings": crossings, "leisure_areas": leisure,
        "piers": {k: {"pier_xz": v["pier_xz"], "berth_xz": list(to_xz(*v["cell"], G)), "evidence": v["evidence"]} for k, v in P.items()},
        "strait_width_median_m": round(wmed),
        "density_presets": {"low": {"transit_per_lane": 2, "ferries": 2, "crossings": 2, "leisure": 0.5},
                            "normal": {"transit_per_lane": 4, "ferries": 4, "crossings": 4, "leisure": 1.0},
                            "busy": {"transit_per_lane": 7, "ferries": 6, "crossings": 6, "leisure": 1.5}},
        "night": "vessels show COLREGS navigation lights (manifest nav lights); ferries and passenger boats also light their windows (material glass).",
        "sources": "routes: own inference on the OSM coastline sea mask (ODbL, © OpenStreetMap contributors); pier positions estimated or OSM"}
    rj = json.dumps(routes, indent=1, ensure_ascii=False).encode()
    (PUB / "routes.json").write_bytes(rj)
    man = {
        "schema": "bounverse.maritime.v1", "step": "23A", "status": "initial contract: models, LODs, lights and wake points are final in shape; visual detail may improve in later 23A versions without schema changes",
        "frame": {"vessel": "metres; origin on the design waterline at mid-length on the centreline; +X bow, +Y up, +Z starboard",
                  "placement": "world = translate(x, sea_y, z) * rotateY(heading) where heading = atan2(-dz, dx) of the route direction in campus x/z (x east, z south)",
                  "units": "metres, knots in routes"},
        "routes": {"url": "maritime/v23/routes.json", "bytes": len(rj), "sha256": hashlib.sha256(rj).hexdigest()},
        "materials": {m["name"]: {k: m[k] for k in ("color", "emissive", "emissiveStrength", "extras") if k in m} for m in mats},
        "variant_rule": "variants[].colors maps material name -> linear RGB baseColor; clone the material per vessel instance group",
        "lights": {"node_prefix": "nav_", "types": {
            "masthead": "white, 225 deg forward arc (112.5 each side of ahead)", "sidelight": "red port / green starboard, 112.5 deg from ahead",
            "sternlight": "white, 135 deg aft arc", "anchor": "white all-round, only when at anchor", "towing": "white masthead in a vertical line when towing",
            "fishing_allround": "green over white all-round when trawling", "tricolour_masthead": "sailing vessel tricolour"},
            "emissive_meshes": "lod0 / lod1 carry small emissive boxes at each nav light (materials light_white / light_red / light_green; not emissive by day, night values in material extras)",
            "extras": "each nav_* node has extras {type, color, arc_deg, range_nm?, when?}"},
        "wake": {"node_prefix": "wake_ / spray_", "points": {"wake_stern": "centre of the stern wake (extras.width_m)", "wake_bow": "bow wave origin (extras.width_m)",
                 "spray_bow": "bow spray at speed", "wake_prop_*": "propeller wash (twin for catamarans, fore and aft for double-ended ferries)"}},
        "lod_rule": "lodN for camera distance below lod_distance_m[N]",
        "vessels": vessels,
        "rights": "own procedural models (CC0), no third-party textures, no names, logos or operator liveries; public-safe",
    }
    mj = json.dumps(man, indent=1, ensure_ascii=False).encode()
    (PUB / "manifest.json").write_bytes(mj)
    tot = sum(L["bytes"] for v in vessels for L in v["lods"].values())
    print("published", len(vessels), "vessels", round(tot / 1e6, 2), "MB;", len(ferry_lines), "ferry lines,", len(crossings), "crossings; lanes", len(nb), len(sb))
    print({k: v["evidence"][:30] for k, v in P.items()})


if __name__ == "__main__":
    main()
