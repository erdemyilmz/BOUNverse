"""Minimal BVH reader with vectorised forward kinematics. Output axes: Z up, character forward -Y, +X = character left (Blender/target rig axes)."""
import numpy as np, pathlib, hashlib, os
from scipy.spatial.transform import Rotation as Rot
C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)      # BVH (x left, y up, z forward) -> (x, -z, y)
CACHE = pathlib.Path(__file__).resolve().parents[2] / "experiments/nextgen/work/char25/cache"
def read(path):
    path = pathlib.Path(path); CACHE.mkdir(exist_ok=True, parents=True); lines = path.read_text().splitlines()
    names, par, off, chan, stack, end = [], [], [], [], [], {}; i = 0; inend = False
    while not lines[i].startswith("MOTION"):
        t = lines[i].split(); i += 1
        if not t: continue
        if t[0] in ("ROOT", "JOINT"): names.append(t[1]); par.append(stack[-1] if stack else -1); off.append(None); chan.append(None)
        elif t[0] == "End": inend = True
        elif t[0] == "{": stack.append(-9 if inend else len(names) - 1)
        elif t[0] == "}":
            if stack.pop() == -9: inend = False
        elif t[0] == "OFFSET":
            v = np.array(t[1:4], float)
            if inend: end[names[-1]] = v
            else: off[-1] = v
        elif t[0] == "CHANNELS": chan[-1] = t[2:]
    dt = float(lines[i + 2].split()[-1]); cf = CACHE / (path.stem + ".npy")
    if cf.exists(): M = np.load(cf)
    else: M = np.array([l.split() for l in lines[i + 3:] if l.strip()], float); np.save(cf, M)
    F = len(M); G = np.zeros((F, len(names), 3, 3)); P = np.zeros((F, len(names), 3)); k = 0
    for j, n in enumerate(names):
        c = chan[j]; d = M[:, k:k + len(c)]; k += len(c); pos = np.tile(off[j], (F, 1)); ax = ""; ang = []
        for q, ch in enumerate(c):
            if ch.endswith("position"): pos[:, "XYZ".index(ch[0])] = d[:, q] + (off[j]["XYZ".index(ch[0])] if par[j] >= 0 else 0)
            else: ax += ch[0]; ang.append(d[:, q])
        L = Rot.from_euler(ax, np.stack(ang, 1), degrees=True).as_matrix()
        if par[j] < 0: G[:, j] = L; P[:, j] = pos
        else: p = par[j]; G[:, j] = G[:, p] @ L; P[:, j] = P[:, p] + np.einsum("fij,fj->fi", G[:, p], pos)
    rest = np.zeros((len(names), 3))
    for j in range(len(names)): rest[j] = (rest[par[j]] if par[j] >= 0 else 0) + (off[j] if par[j] >= 0 else 0)
    return dict(names=names, par=par, dt=dt, G=C @ G @ C.T, P=P @ C.T, rest=rest @ C.T, end={k: C @ v for k, v in end.items()})
def heading(G):      # yaw of the pelvis forward axis (-Y), radians
    f = -G[:, 0, :, 1]; return np.unwrap(np.arctan2(f[:, 0], -f[:, 1]))
