"""Step 21A Anderson garden evidence from the solved roundabout night photo (gece) and checks in the other two photos.
Ground features: pixel rays cast onto Codex's 20B support surface. Trees: trunk base by ground hit where visible, else the
crown-centre column on the upper terrace (inferred distance); height from the crown-top row at that distance."""
import json, math, numpy as np
from photocam import cams
from common21 import sy, W21, ROOT

O = np.array([55.76, 27.82]); U = np.array([-7.19, 40.87]); U = U / np.linalg.norm(U); N = np.array([U[1], -U[0]]); N = N if N[0] > 0 else -N
def uv(x, z): d = np.array([x, z]) - O; return float(d @ U), float(d @ N)
def at_uv(u, v): p = O + u * U + v * N; return p

C = cams(); G = C["gece"]

def hit(px, py, y0=None):
    """ray onto the support surface, or onto the level y0 when given (the camera looks up 15.8 deg and the garden rises
    1.8 m above the eye, so grazing rays onto the app terrain are unreliable; levels come from the tier analysis)."""
    v = G.ray(px, py)
    if y0 is not None:
        t = (y0 - G.c[1]) / v[1]
        return G.c + t * v if t > 0 else None
    P = G.ground_hit(px, py, tmax=80, step=.03); return None if P is None else P
def top_y(px, py, P):
    v = G.ray(px, py); dh = math.hypot(P[0] - G.c[0], P[2] - G.c[2]); t = dh / math.hypot(v[0], v[2]); return float(G.c[1] + t * v[1])
def on_v(px, v_target):
    """crown-centre column meets the line v = v_target (upper terrace band) -> world xz"""
    r = G.ray(px, G.H / 2); h = np.array([r[0], r[2]]); h /= np.linalg.norm(h); c = G.c[[0, 2]]
    # solve (c + t h - O) . N = v
    t = (v_target - (c - O) @ N) / (h @ N); p = c + t * h; return np.array([p[0], float(sy(*p)), p[1]])

# ------------------------------------------------------------------ structure (observed in gece; positions from rays)
LEVEL = {"south_stair_foot": -13.1, "north_stair_foot": -13.05, "garden_kerb": -13.15, "tiers_bottom": -13.0, "tiers_top": -10.9,
         "south_stair_top": -10.6, "north_stair_top": -10.6}
STRUCT = {
    "south_stair_foot": [(258, 930), (437, 926)], "south_stair_top": [(389, 745), (503, 745)],
    "north_stair_foot": [(1224, 909), (1403, 909)], "north_stair_top": [(1197, 786), (1259, 786)],
    "garden_kerb": [(445, 908), (1225, 906)], "tiers_bottom": [(560, 905), (1065, 905)], "tiers_top": [(560, 780), (1065, 776)],
}
# ------------------------------------------------------------------ plants (gece px): base px (visible) or crown-centre column + terrace v
PLANTS = [
    # id, kind, crown left/right px, top row, base px or None, terrace v if base hidden, status, note
    ("and-cedar-s", "cedar", (180, 380), 260, ((300, 760), -10.6), None, "observed", "deodar cedar beside the south stair top, drooping lit branches over the lamp"),
    ("and-tree-s1", "broadleaf_small", (380, 515), 590, None, 4.0, "observed", "small tree in front of the south bay entrance, lit yellow (upper terrace)"),
    ("and-tree-c1", "broadleaf_small", (575, 730), 595, ((675, 712), -10.0), None, "observed", "small open tree on the upper terrace, trunk visible above the railing"),
    ("and-tree-c2", "broadleaf_mature", (730, 980), 450, None, 6.0, "estimated", "large dark tree, centre of the upper terrace, green floodlight in the crown"),
    ("and-tree-n1", "broadleaf_mature", (975, 1290), 410, ((1150, 880), -12.7), None, "observed", "large leaning tree rooted at the north end of the tiers, trunk visible"),
    ("and-shrub-n1", "shrub_column", (1160, 1225), 775, ((1192, 890), -12.9), None, "observed", "clipped columnar shrub beside the north stair foot"),
    ("and-shrub-n2", "shrub_ball", (1331, 1425), 758, ((1380, 840), -12.6), None, "observed", "clipped shrub ball on the grass bank north of the north stair"),
    ("and-tree-n2", "broadleaf_mature", (1380, 1600), 300, ((1556, 790), -12.0), None, "estimated", "large tree on the north bank (autumn-lit crown), trunk right of the lamp"),
    ("and-tree-n3", "broadleaf_mature", (1300, 1420), 330, ((1350, 775), -12.0), None, "estimated", "tree behind the north lamp"),
    ("and-bed-s", "shrub_bed", (100, 285), 852, ((190, 935), -13.2), None, "observed", "flowering shrub bed at the south stair foot"),
    ("and-tree-s2", "broadleaf_mature", (0, 230), 280, ((120, 880), -12.0), None, "inferred", "dark tree mass south of the cedar (crowns only)"),
]
LIGHTS = {"lamp_south": {"head": (289, 716), "base": (238, 874)}, "lamp_north": {"head": (1335, 705), "base": (1386, 867)},
          "sign_south": {"base": (201, 852)}, "sign_north": {"base": (1458, 893)}}


def main():
    out = {"camera": "work/v21/gece_pose.json", "frame": {"O": O.tolist(), "U": U.tolist(), "N": N.tolist(), "note": "u along the facade from the NE corner, v outward from the facade"},
           "structure": {}, "plants": [], "lights": {}}
    for k, pts in STRUCT.items():
        P = [hit(*p, LEVEL.get(k)) for p in pts]; out["structure"][k] = [{"px": p, "xyz": None if q is None else [round(float(a), 2) for a in q], "uv": None if q is None else [round(a, 2) for a in uv(q[0], q[2])]} for p, q in zip(pts, P)]
    for pid, kind, (l, r), top, base, vt, st, note in PLANTS:
        if base:
            P = hit(*base[0], base[1]); how = f"trunk/base pixel ray onto the level y = {base[1]} (garden level from the tier analysis)"
        else:
            P = on_v((l + r) / 2, vt); how = f"crown-centre column on the upper terrace at v = {vt} m (base hidden)"
        if P is None: print("no hit", pid); continue
        yt = top_y((l + r) / 2, top, P); H = yt - float(P[1])
        dh = math.hypot(P[0] - G.c[0], P[2] - G.c[2]); w = (r - l) / G.f * dh
        out["plants"].append({"id": pid, "kind": kind, "xz": [round(float(P[0]), 2), round(float(P[2]), 2)], "base_y": round(float(P[1]), 2), "uv": [round(a, 2) for a in uv(P[0], P[2])],
                              "height_m": round(H, 1), "crown_width_m": round(w, 1), "status": st, "position_method": how, "note": note, "photo_px": {"crown": [l, r], "top": top, "base": base[0] if base else None}})
    for k, d in LIGHTS.items():
        q = hit(*d["base"], {"lamp_south": -11.4, "lamp_north": -12.6, "sign_south": -12.0, "sign_north": -13.0}[k]); e = {"xyz": [round(float(a), 2) for a in q]}
        if "head" in d: e["height_m"] = round(top_y(*d["head"], q) - float(q[1]), 2)
        out["lights"][k] = e
    json.dump(out, open(W21 / "anderson_evidence.json", "w"), indent=1)
    for p in out["plants"]: print(p["id"], p["xz"], p["uv"], "H", p["height_m"], "W", p["crown_width_m"], p["status"])
    for k, v in out["structure"].items(): print(k, [e["xyz"] for e in v], [e["uv"] for e in v])
    print(out["lights"])

if __name__ == "__main__":
    main()
