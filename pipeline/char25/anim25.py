"""Retarget CMU / 100STYLE clips to the v25 skeleton: direction-and-hinge aligned FK, root extraction, seamless loop, contact detection,
foot locking against the treadmill ground, 30 fps resample. -> anims.json (local pose rotations as Blender pose-bone quaternions, metres)."""
import json, sys, numpy as np
from concurrent.futures import ProcessPoolExecutor
from scipy.ndimage import gaussian_filter1d as gf
from scipy.spatial.transform import Rotation as Rot, Slerp
from bvh25 import read, heading, CACHE
W = CACHE.parent; D = W / "dl"; RIG = json.load(open(W / "rig.json")); B = RIG["bones"]; N = [b["name"] for b in B]; I = {n: i for i, n in enumerate(N)}
PAR = [I[b["parent"]] if b["parent"] else -1 for b in B]; HEAD = np.array([b["head"] for b in B]); TAIL = np.array([b["tail"] for b in B]); M0 = np.array([b["m"] for b in B])
SOLE = RIG["sole"]; FPS = 30
CMU = {"pelvis": "Hips", "spine_01": "LowerBack", "spine_02": "Spine", "spine_03": "Spine1", "neck_01": "Neck1", "head": "Head"}
XS = {"pelvis": "Hips", "spine_01": "Chest", "spine_02": "Chest3", "spine_03": "Chest4", "neck_01": "Neck", "head": "Head"}
for s, a in (("l", "Left"), ("r", "Right")):
    CMU |= {f"clavicle_{s}": a + "Shoulder", f"upperarm_{s}": a + "Arm", f"lowerarm_{s}": a + "ForeArm", f"hand_{s}": a + "Hand", f"thigh_{s}": a + "UpLeg", f"calf_{s}": a + "Leg", f"foot_{s}": a + "Foot", f"ball_{s}": a + "ToeBase"}
    XS |= {f"clavicle_{s}": a + "Collar", f"upperarm_{s}": a + "Shoulder", f"lowerarm_{s}": a + "Elbow", f"hand_{s}": a + "Wrist", f"thigh_{s}": a + "Hip", f"calf_{s}": a + "Knee", f"foot_{s}": a + "Ankle", f"ball_{s}": a + "Toe"}
nrm = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True)
def frame(d, ref):
    d = nrm(d); r = nrm(ref - (ref * d).sum() * d); return np.stack([d, r, np.cross(d, r)], 1)
def quat(m): return Rot.from_matrix(m)
def ry(a): return Rot.from_rotvec(np.array([0, 0, a])).as_matrix() if np.isscalar(a) else Rot.from_rotvec(np.stack([a * 0, a * 0, a], 1)).as_matrix()

def alignment(src):
    """per target bone: rotation taking the MakeHuman A-pose bone to the capture skeleton's rest pose."""
    mp = CMU if "LeftUpLeg" in src["names"] else XS; ix = {k: src["names"].index(v) for k, v in mp.items()}; rs = src["rest"]; A = {}
    for k in mp: A[k] = np.eye(3)
    for s, sg in (("l", 1), ("r", -1)):
        j = lambda n: HEAD[I[n + "_" + s]]; q = lambda n: rs[ix[n + "_" + s]]
        u, f = j("lowerarm") - j("upperarm"), j("hand") - j("lowerarm"); hinge = np.cross(u, f) * sg            # elbow flexion axis: straight down in a palms-down T-pose (after the side sign)
        sh = np.array([0, 0, 1.])
        A["upperarm_" + s] = frame(q("lowerarm") - q("upperarm"), -sh) @ frame(u, hinge).T
        A["lowerarm_" + s] = frame(q("hand") - q("lowerarm"), -sh) @ frame(f, hinge).T
        hd = j("middle_01") - j("hand"); pn = np.cross(j("index_01") - j("hand"), j("pinky_01") - j("hand")) * sg   # back-of-hand normal
        if pn[2] < 0: pn = -pn
        A["hand_" + s] = frame(np.array([sg, 0, 0.]), sh) @ frame(hd, pn).T
        fw = np.array([0, -1., 0])
        A["thigh_" + s] = frame(q("calf") - q("thigh"), fw) @ frame(j("calf") - j("thigh"), fw).T
        A["calf_" + s] = frame(q("foot") - q("calf"), fw) @ frame(j("foot") - j("calf"), fw).T
    return ix, A

def fk(L, root):     # L: F,B,3,3 local rotations relative to parent *in armature axes at rest* -> global R (armature space, applied to rest M0) and heads
    F = len(L); G = np.zeros_like(L); P = np.zeros((F, len(N), 3))
    for b in range(len(N)):
        p = PAR[b]
        if p < 0: G[:, b] = L[:, b]; P[:, b] = HEAD[b]
        else: G[:, b] = G[:, p] @ L[:, b]; P[:, b] = P[:, p] + np.einsum("fij,j->fi", G[:, p], HEAD[b] - HEAD[p])
        if N[b] == "pelvis": P[:, b] = root
    return G, P
def locals_(G):
    L = G.copy()
    for b in range(len(N)):
        if PAR[b] >= 0: L[:, b] = np.swapaxes(G[:, PAR[b]], 1, 2) @ G[:, b]
    return L
LEG = np.linalg.norm(HEAD[I["calf_l"]] - HEAD[I["thigh_l"]]) + np.linalg.norm(HEAD[I["foot_l"]] - HEAD[I["calf_l"]])
CURL = {}
for s, sg in (("l", 1), ("r", -1)):
    j = lambda n: HEAD[I[n + "_" + s]]; pn = np.cross(j("index_01") - j("hand"), j("pinky_01") - j("hand")); pn = nrm(pn if pn[2] < 0 else -pn)      # palmar normal
    for f in ("index", "middle", "ring", "pinky"):
        for k in "123":
            b = I[f"{f}_0{k}_{s}"]; CURL[b] = (nrm(np.cross(nrm(TAIL[b] - HEAD[b]), pn)), {"index": .85, "middle": 1., "ring": 1.08, "pinky": 1.12}[f] * {"1": .8, "2": 1.1, "3": .7}[k])
    for k in "23": b = I[f"thumb_0{k}_{s}"]; CURL[b] = (nrm(np.cross(nrm(TAIL[b] - HEAD[b]), nrm(j("pinky_01") - j("index_01")))), .45)

def retarget(path, t0=None, t1=None, curl=.38, arm_out=4., hand=.5, gaze=-2., chest=None):
    """-> dict(L, root, dt): rotations and pelvis path in capture space, rotated so the mean heading is -Y."""
    src = read(path); ix, A = alignment(src); dt = src["dt"]; a = int((t0 or 2 * dt) / dt); z = int(t1 / dt) if t1 else len(src["P"])
    S, P = src["G"][a:z], src["P"][a:z]; F = len(S); rs = src["rest"]; q = lambda n: rs[ix[n]]
    sleg = np.linalg.norm(q("calf_l") - q("thigh_l")) + np.linalg.norm(q("foot_l") - q("calf_l")); k = LEG / sleg
    G = np.tile(np.eye(3), (F, len(N), 1, 1)); done = {}
    for b, n in enumerate(N):
        if n in ix: G[:, b] = S[:, ix[n]] @ A[n]
        elif PAR[b] >= 0: G[:, b] = G[:, PAR[b]]
    # the hip joints of the source define the pelvis position
    hs = (P[:, ix["thigh_l"]] + P[:, ix["thigh_r"]]) / 2; ho = (HEAD[I["thigh_l"]] + HEAD[I["thigh_r"]]) / 2 - HEAD[I["pelvis"]]
    root = hs * k - np.einsum("fij,j->fi", G[:, I["pelvis"]], ho)
    L = locals_(G)
    for s, sg in (("l", 1), ("r", -1)):
        h = I["hand_" + s]; r = Rot.from_matrix(L[:, h]).as_rotvec(); L[:, h] = Rot.from_rotvec(np.clip(gf(r, 3, axis=0) * hand, -.6, .6)).as_matrix()
    for b, (ax, w) in CURL.items(): L[:, b] = Rot.from_rotvec(ax * w * curl * 1.6).as_matrix()
    G, _ = fk(L, root); fwd = G[:, I["head"], :, 1] * -1; pit = np.degrees(np.median(np.arcsin(np.clip(fwd[:, 2], -1, 1))))        # head pitch; captures often look at the floor
    up = G[:, I["spine_03"], :, 2]; ch = np.degrees(np.median(np.arcsin(np.clip(-(up * nrm(fwd * [1, 1, 0])).sum(1), -1, 1))))        # chest lean, + = backwards
    dc = np.clip(chest - ch, -12, 12) if chest is not None else 0; dh = np.clip(gaze - pit - dc, -40, 40)
    for bn, a_ in (("spine_02", dc * .5), ("spine_03", dc * .5), ("neck_01", dh * .45), ("head", dh * .55)): L[:, I[bn]] = L[:, I[bn]] @ Rot.from_euler("x", -a_, degrees=True).as_matrix()
    G, _ = fk(L, root)
    for s, sg in (("l", 1), ("r", -1)):      # room for the hoodie: swing the upper arm outwards about the chest's forward axis
        c = G[:, I["spine_03"]]; ax = np.einsum("fij,j->fi", c, np.array([0, -1., 0])); d = np.einsum("fij,j->fi", G[:, I["upperarm_" + s]], nrm(HEAD[I["lowerarm_" + s]] - HEAD[I["upperarm_" + s]]))
        side = np.einsum("fij,j->fi", c, np.array([sg, 0, 0.])); lat = (d * side).sum(1); add = np.radians(np.clip(arm_out + 60 * np.clip(.10 - lat, 0, .3), 0, 14)); add = gf(add, 3)
        R = Rot.from_rotvec(ax * (add * sg)[:, None]).as_matrix(); u = I["upperarm_" + s]; G2 = R @ G[:, u]; L[:, u] = np.swapaxes(G[:, PAR[u]], 1, 2) @ G2; G, _ = fk(L, root)
    print(f"    {path.stem}: head pitch {pit:.0f} chest lean {ch:.0f}"); return dict(L=L, root=root, dt=dt, src=src, name=str(path.stem))

def resample(c, T0, T1, n, rate=1.):
    """n+1 samples over capture time [T0,T1] seconds from clip start."""
    F = len(c["root"]); t = np.arange(F) * c["dt"]; u = np.clip(np.linspace(T0, T1, n + 1), 0, t[-1]); out = np.zeros((n + 1, len(N), 3, 3))
    for b in range(len(N)): out[:, b] = Slerp(t, Rot.from_matrix(c["L"][:, b]))(u).as_matrix()
    return out, np.stack([np.interp(u, t, gf(c["root"][:, i], 1)) for i in range(3)], 1)

def close_loop(L, root):
    """spread the end/start mismatch over the whole cycle so frame n equals frame 0."""
    n = len(L) - 1; w = np.linspace(-.5, .5, n + 1)
    for b in range(len(N)):
        d = (Rot.from_matrix(L[0, b]) * Rot.from_matrix(L[n, b]).inv()).as_rotvec()      # takes end to start
        L[:, b] = (Rot.from_rotvec(w[:, None] * d) * Rot.from_matrix(L[:, b])).as_matrix()
        L[n, b] = L[0, b]
    root += w[:, None] * (root[0] - root[n]); root[n] = root[0]; return L, root

def footpts(G, P, s):
    f, b = I["foot_" + s], I["ball_" + s]; x = HEAD[f][0]; z = SOLE["zmin"]
    heel = P[:, f] + np.einsum("fij,j->fi", G[:, f], np.array([x, SOLE["heel_y"], z]) - HEAD[f])
    ball = P[:, b] + np.einsum("fij,j->fi", G[:, f], np.array([HEAD[b][0], HEAD[b][1], z]) - HEAD[b])
    toe = P[:, b] + np.einsum("fij,j->fi", G[:, b], np.array([HEAD[b][0], SOLE["toe_y"] + .015, z + .008]) - HEAD[b]); return heel, ball, toe

def flatten_feet(L, root, contact_z=.035):
    """remove the constant pitch/roll error of the capture skeleton's ankle: the sole is flat in mid-stance."""
    G, P = fk(L, root)
    for s in "lr":
        f, b = I["foot_" + s], I["ball_" + s]; h, bl, t = footpts(G, P, s); sp = np.linalg.norm(np.gradient(h, axis=0), axis=1) + np.linalg.norm(np.gradient(bl, axis=0), axis=1)
        lowv = h[:, 2] + bl[:, 2]; m = np.argsort(sp / sp.max() + 3 * (lowv - lowv.min()) / max(np.ptp(lowv), .02))[:max(3, len(sp) // 12)]
        up = nrm(np.mean(np.einsum("fij,j->fi", G[m, f], np.array([0, 0, 1.])), 0)); lup = np.mean(np.einsum("fji,j->fi", G[m, f], np.array([0, 0, 1.])), 0); lup = nrm(lup)
        r = Rot.from_rotvec(np.cross(np.array([0, 0, 1.]), lup) * (np.arccos(np.clip(lup[2], -1, 1)) / max(np.linalg.norm(np.cross([0, 0, 1.], lup)), 1e-6)))
        L[:, f] = L[:, f] @ r.as_matrix(); L[:, b] = Rot.from_rotvec(Rot.from_matrix(L[:, b]).as_rotvec() * np.array([1, .2, .2])).as_matrix()
        tb = Rot.from_matrix(L[m, b]).as_rotvec().mean(0); L[:, b] = Rot.from_rotvec(np.clip(Rot.from_matrix(L[:, b]).as_rotvec() - tb, -.75, .75)).as_matrix()
    return L

def ik(L, G, P, s, target, Gfoot):
    """two-bone leg IK in place for all frames; keeps the knee plane."""
    a, k, f = I["thigh_" + s], I["calf_" + s], I["foot_" + s]; l1, l2 = np.linalg.norm(HEAD[k] - HEAD[a]), np.linalg.norm(HEAD[f] - HEAD[k])
    A0, K, E = P[:, a], P[:, k], P[:, f]; v = target - A0; d = np.linalg.norm(v, axis=1); dm = np.clip(d, .3, (l1 + l2) * .9985); vh = v / d[:, None]
    fwd = np.einsum("fij,j->fi", G[:, a], np.array([0, -1., 0])); pole = K - (A0 + E) / 2 + fwd * .08; pole -= (pole * vh).sum(1)[:, None] * vh; pole = nrm(pole)
    ca = (l1 ** 2 + dm ** 2 - l2 ** 2) / (2 * l1 * dm); K2 = A0 + vh * (l1 * ca)[:, None] + pole * (l1 * np.sqrt(np.clip(1 - ca ** 2, 0, 1)))[:, None]; E2 = A0 + vh * dm[:, None]
    def swing(R, u, w):
        u, w = nrm(u), nrm(w); c = np.cross(u, w); n = np.linalg.norm(c, axis=1); ang = np.arctan2(n, (u * w).sum(1)); return Rot.from_rotvec(c / np.maximum(n, 1e-9)[:, None] * ang[:, None]).as_matrix() @ R
    Ga = swing(G[:, a], K - A0, K2 - A0); Gk = swing(G[:, k], E - K, E2 - K2)
    p = PAR[a]; L[:, a] = np.swapaxes(G[:, p], 1, 2) @ Ga; L[:, k] = np.swapaxes(Ga, 1, 2) @ Gk; L[:, f] = np.swapaxes(Gk, 1, 2) @ Gfoot

def lock(L, root, traj, yaw, loop, thr_v, thr_z=.03, airborne=False, soft=.12):
    """ground-lock the feet. traj/yaw: controller motion the runtime applies. Returns contact masks per foot."""
    n = len(L); fps = FPS; Ry = ry(yaw)
    ground = []; G, P = fk(L, root); info = {}
    for s in "lr": h, b, t = footpts(G, P, s); ground.append(np.minimum(np.minimum(h[:, 2], b[:, 2]), t[:, 2]))
    g = np.min(ground, 0)
    if not airborne: root[:, 2] -= gf(g, 2.5, mode="wrap" if loop else "nearest") if loop is None else np.percentile(g, 25)
    else: root[:, 2] -= np.median(np.r_[g[:4], g[-4:]])
    root[:, 2] -= .006                                                                              # slightly softer knees than the capture
    for it in range(2):
        G, P = fk(L, root)
        for s in "lr":
            f = I["foot_" + s]; h, b, t = footpts(G, P, s); wd = lambda x: np.einsum("fij,fj->fi", Ry, x) + traj; wh, wb = wd(h), wd(b)
            m = "wrap" if loop else "nearest"
            def vel(x):
                y = x.copy()
                if loop: e = traj[-1] - traj[0]; y = np.r_[x[-3:-1] - e, x, x[1:3] + e]
                else: y = np.r_[x[:1], x[:1], x, x[-1:], x[-1:]]
                return np.linalg.norm((y[4:] - y[:-4])[:, :2], axis=1) / 4 * fps
            if it == 0:
                low = min(h[:, 2].min(), b[:, 2].min()); low = max(low, -.02) if airborne else low
                cb = (b[:, 2] < low + thr_z) & (vel(wb) < thr_v); ch = (h[:, 2] < low + thr_z) & (vel(wh) < thr_v); c = cb | ch
                c = np.convolve(np.r_[c[-3:-1] if loop else c[:2], c, c[1:3] if loop else c[-2:]].astype(int), np.ones(3), "valid")[1:-1] >= 2
                if loop: c[-1] = c[0]
                info[s] = c; info[s + "b"] = cb
            c = info[s]
            # anchor: the ball of the foot, falling back to the heel before the ball is down
            use = np.where(info[s + "b"], 1., 0.); cor = np.zeros((n, 3)); w = np.zeros(n)
            runs = []; i = 0; idx = np.arange(n)
            ext = np.r_[c[:-1], c] if loop else c; NN = n - 1
            while i < len(ext):
                if ext[i]:
                    k = i
                    while k + 1 < len(ext) and ext[k + 1]: k += 1
                    if not loop or (i > 0 and i < NN + (0 if k < len(ext) - 1 else 0)) or (i == 0 and not c[-2]): runs.append((i, k))
                    i = k + 1
                else: i += 1
            runs = [r for r in runs if not loop or (r[0] < NN and r[1] < 2 * NN)]
            if loop and c.all(): runs = [(0, n - 1)]          # planted for the whole loop: one single anchor
            key = {}
            for a, k in runs:
                ii = np.arange(a, k + 1); e = traj[-1] - traj[0]; fr = ii % NN if loop else ii; off = (ii // NN)[:, None] * e if loop else 0
                X = np.where(use[fr, None] > 0, wb[fr], wh[fr]) + off; ub = use[fr] > 0
                if ub.any() and (~ub).any():       # heel-only frames (before or after the ball) keep the heel-to-ball offset of the nearest ball frame
                    ju = np.where(ub)[0]; jn = ju[np.argmin(np.abs(np.arange(len(ub))[:, None] - ju[None]), 1)]; o2 = np.broadcast_to(np.asarray(off, float) if loop else np.zeros((len(fr), 3)), X.shape); X = np.where(ub[:, None], X, X + (wb[fr[jn]] + o2[jn]) - (wh[fr[jn]] + o2[jn]))
                tgt = np.median(X, 0); cc = tgt - X; cc[:, 2] = 0
                for q, x in zip(fr, cc): key[q] = x
            if key:
                ks = np.array(sorted(key)); V = np.array([key[q] for q in ks])
                if loop: ks2 = np.r_[ks - NN, ks, ks + NN]; V2 = np.r_[V, V, V]
                else: ks2, V2 = np.r_[-12, ks, n + 11], np.r_[V[:1] * 0, V, V[-1:] * 0]
                for d in range(2): cor[:, d] = np.interp(np.arange(n), ks2, V2[:, d])
                cor[:, :2] = np.stack([gf(cor[:, d], .6, mode=m) * (~c) + cor[:, d] * c for d in range(2)], 1)
            low = np.minimum(np.minimum(h[:, 2], b[:, 2]), t[:, 2]); zc = np.where(c, -low, np.maximum(-low, 0)); zc = gf(zc, 1., mode=m); zc = np.maximum(zc, -low)
            body = np.einsum("fji,fj->fi", Ry, cor); body[:, 2] = zc; ik(L, G, P, s, P[:, f] + body, G[:, f]); G, P = fk(L, root)
            if loop: L[-1] = L[0]
    return info

def slide(L, root, traj, yaw, info):
    G, P = fk(L, root); r = {}
    for s in "lr":
        h, b, t = footpts(G, P, s); w = np.einsum("fij,fj->fi", ry(yaw), b) + traj; c = info[s] & info[s + "b"]; m = c[1:] & c[:-1]
        r[s] = [round(float(np.mean(np.linalg.norm(np.diff(w, axis=0)[m][:, :2], axis=1)) * FPS), 4) if m.any() else None, round(float(min(h[:, 2].min(), b[:, 2].min(), t[:, 2].min())), 4)]
    return r

def finish(name, L, root, info, traj, yaw, loop, **meta):
    n = len(L) - 1; G, P = fk(L, root); q = np.zeros((n + 1, len(N), 4))
    for b in range(len(N)):
        r = Rot.from_matrix(M0[b].T @ L[:, b] @ M0[b]).as_quat()                                        # pose-bone basis
        for i in range(1, n + 1):
            if (r[i] * r[i - 1]).sum() < 0: r[i] *= -1
        q[:, b] = r[:, [3, 0, 1, 2]]
    con = {}
    for s, k in (("l", "left"), ("r", "right")):
        c = info.get(s); ev = []
        if c is not None:
            i = 0
            while i <= n:
                if c[i]:
                    j = i
                    while j < n and c[j + 1]: j += 1
                    ev.append([round(i / FPS, 3), round(j / FPS, 3)]); i = j + 1
                else: i += 1
        con[k] = ev
    sl = slide(L, root, traj, yaw, info) if info else {}
    pop = 0.
    for s_ in "lr": e_ = np.diff(P[:, I["foot_" + s_]], axis=0); pop = max(pop, float(np.linalg.norm(np.diff(e_, axis=0), axis=1).max()))
    if pop > .07: print("POP", name, round(pop, 3), "m change of foot step between frames")
    print(f"{name:16s} {n / FPS:5.2f}s loop={loop} {meta.get('speed_mps', '')} contacts {con} slide/zmin {sl}", flush=True)
    return dict(name=name, frames=n + 1, fps=FPS, loop=loop, q=np.round(q, 5).tolist(), root=np.round(root - HEAD[I["pelvis"]], 5).tolist(), contacts=con, slide=sl, **meta)

def cycle(name, path, speed_hint=None, rate=1., t=None, nstride=1, dirn=(0, -1), minT=.55, maxT=1.6, thr_v=None, source="", straight=True, **kw):
    c = retarget(D / path, *(t or (None, None)), **kw); dt = c["dt"]; G, P = fk(c["L"], c["root"]); feat = np.concatenate([(P[:, [I[x] for x in ("foot_l", "foot_r", "calf_l", "calf_r", "ball_l", "ball_r")]] - c["root"][:, None]) , .4 * (P[:, [I[x] for x in ("hand_l", "hand_r", "head", "lowerarm_l", "lowerarm_r")]] - c["root"][:, None])], 1)
    yw = gf(np.unwrap(np.arctan2(-G[:, 0 + I["pelvis"], 0, 1], G[:, I["pelvis"], 1, 1])), .25 / dt)                        # pelvis heading
    fr = np.einsum("fji,fbj->fbi", ry(yw), feat).reshape(len(feat), -1); vf = np.gradient(gf(fr, 2, axis=0), axis=0) / dt * .12; X = np.concatenate([fr, vf], 1)
    F = len(X); st = max(1, int(1 / 60 / dt)); best = (1e9,); lo, hi = int(minT * nstride / dt), int(maxT * nstride / dt); rt = c["root"][:, :2]
    ks = np.arange(lo, min(hi, F - 2), st)
    for a in range(0, F - lo - 1, st * (4 if F > 3000 else 1)):
        k = ks[ks + a < F - 1]
        if not len(k): break
        e = np.linalg.norm(X[a + k] - X[a], axis=1); dy = np.abs(yw[a + k] - yw[a]); d = rt[a + k] - rt[a]; sp = np.linalg.norm(d, axis=1) / (k * dt)
        mh = (yw[a + k] + yw[a]) / 2; mv = np.arctan2(d[:, 0], -d[:, 1]); want = np.arctan2(dirn[0], -dirn[1]); de = np.abs((mv - mh - want + np.pi) % (2 * np.pi) - np.pi)
        cost = e + 2.0 * dy + 1.1 * de + (.8 * np.abs(sp - speed_hint) if speed_hint else 0) + (0 if e.min() else 0); j = np.argmin(cost)
        if cost[j] < best[0]: best = (cost[j], a, k[j], e[j], np.degrees(dy[j]), np.degrees(de[j]), sp[j])
    _, a, k, e, dy, de, sp = best; T = k * dt; dur = T / rate; n = max(8, round(dur * FPS)); L, root = resample(c, a * dt, (a + k) * dt, n)
    d = root[-1, :2] - root[0, :2]; psi = np.arctan2(d[0], -d[1]) - np.arctan2(dirn[0], -dirn[1])                              # travel direction defines "forward"
    Rz = ry(-psi); p = I["pelvis"]; L[:, p] = Rz @ L[:, p]; L[:, 0] = np.eye(3); root = root @ Rz.T
    s = np.linspace(0, 1, n + 1)[:, None]; tr = root[-1] - root[0]; tr[2] = 0; dist = np.linalg.norm(tr); root = root - s * tr; root[:, :2] -= root[:, :2].mean(0); root[:, :2] += HEAD[p][:2]
    L, root = close_loop(L, root); L = flatten_feet(L, root + s * tr * np.array([1, 1, 1])); traj = s * np.r_[np.array(dirn, float) * dist, 0]; yaw = np.zeros(n + 1); v = dist / (n / FPS)
    print(f"  {name}: {path} t={a * dt:.2f}+{T:.2f} err {e:.3f} dyaw {dy:.1f} ddir {de:.1f} src speed {sp:.2f}")
    info = lock(L, root, traj, yaw, True, thr_v or max(.45, .28 * v), thr_z=.035)
    c = info["l"][:-1]; k0 = next((i for i in range(n) if c[i] and not c[i - 1]), 0); rl = lambda x: np.concatenate([np.roll(x[:-1], -k0, 0), np.roll(x[:-1], -k0, 0)[:1]])      # phase 0 = left foot strike in every gait
    L, root = rl(L), rl(root); info = {q: rl(x) for q, x in info.items()}
    return finish(name, L, root, info, traj, yaw, True, speed_mps=round(float(v), 3), stride_m=round(float(dist), 3), source=source or path, playback_rate=rate)

def over_feet(L, root, y):
    """slide the pelvis over the planted feet until its mean fore-aft offset equals the idle pose (y), re-solving the legs."""
    G, P = fk(L, root); d = np.array([0, y - np.mean(root[:, 1] - feetmid(L, root)[:, 1]), 0]); keep = {s: (P[:, I["foot_" + s]].copy(), G[:, I["foot_" + s]].copy()) for s in "lr"}; root = root + d; G, P = fk(L, root)
    for s in "lr": ik(L, G, P, s, keep[s][0], keep[s][1])
    return L, root
def smooth(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def mix(La, Lb, w):
    out = La.copy()
    for b in range(len(N)):
        d = (Rot.from_matrix(np.swapaxes(La[:, b], 1, 2) @ Lb[:, b])).as_rotvec(); out[:, b] = La[:, b] @ Rot.from_rotvec(d * w[:, None]).as_matrix()
    return out
def station(path, t0, t1, rate=1., heading_free=True, **kw):
    """stationary clip, mean heading removed, feet centred; returns L, root (n+1 samples)."""
    c = retarget(D / path, t0, t1, **kw); T = (len(c["root"]) - 1) * c["dt"]; n = round(T / rate * FPS); L, root = resample(c, 0, T, n); return L, root
def yaw_of(L): G = L[:, I["pelvis"]]; return np.unwrap(np.arctan2(-G[:, 0, 1], G[:, 1, 1]))
def rotz(L, root, a, c):
    R = ry(a) if not np.isscalar(a) else np.tile(ry(a), (len(L), 1, 1)); L[:, I["pelvis"]] = R @ L[:, I["pelvis"]]; root[:] = np.einsum("fij,fj->fi", R, root - c) + c * np.array([0, 0, 1.]) + np.array([0, 0, 0.]); return L, root
def feetmid(L, root): G, P = fk(L, root); return (P[:, I["ball_l"]] + P[:, I["ball_r"]] + P[:, I["foot_l"]] + P[:, I["foot_r"]]) / 4
def base_pose():
    """neutral standing pose every stationary clip starts and ends in."""
    L, root = station("100style/Neutral_ID.bvh", 14.0, 24.0, curl=.36, arm_out=5, hand=.6, chest=1.); return L, root
def to_origin(L, root, ref=0):
    m = feetmid(L, root)[ref]; y = yaw_of(L)[ref]; c = np.array([m[0], m[1], 0]); L, root = rotz(L, root, -float(y), c); root[:, 1] += -.02; return L, root
def idle():
    L, root = base_pose(); L, root = to_origin(L, root); n = len(L) - 1; k = 45                                                  # crossfade the last 1.5 s into the first
    w = smooth(np.linspace(0, 1, k + 1)); L2, r2 = L[: n - k + 1].copy(), root[: n - k + 1].copy()
    L2[-(k + 1):] = L[n - 2 * k: n - k + 1]; L0 = np.concatenate([L[:1]] * (k + 1)); L2[-(k + 1):] = mix(L2[-(k + 1):], L0, w); r2[-(k + 1):] = r2[-(k + 1):] * (1 - w[:, None]) + root[0] * w[:, None]
    L2 = flatten_feet(L2, r2); return L2, r2
def settle(L, root, Lb, rb, a, b):
    """blend the first a and last b seconds into the base pose."""
    n = len(L); t = np.arange(n) / FPS; w = np.maximum(1 - smooth(t / a) if a else 0 * t, 1 - smooth((t[-1] - t) / b) if b else 0 * t); LB = np.repeat(Lb[None], n, 0)
    return mix(L, LB, w), root * (1 - w[:, None]) + rb * w[:, None]
def stationary(name, L, root, yaw=None, airborne=False, loop=False, thr=.22, **meta):
    n = len(L); yaw = np.zeros(n) if yaw is None else yaw; traj = np.zeros((n, 3)); info = lock(L, root, traj, yaw, loop, thr, thr_z=.03 if thr < 1 else .2, airborne=airborne); return finish(name, L, root, info, traj, yaw, loop, **meta)
def job_idle(_):
    L, r = idle(); a = stationary("idle", L.copy(), r.copy(), loop=True, speed_mps=0, source="100STYLE Neutral_ID"); return a
def job_shift(_):
    Lb, rb = idle(); L, r = station("cmu/77_02.bvh", 2.0, 7.2, curl=.36, arm_out=5, hand=0); L, r = to_origin(L, r); L = flatten_feet(L, r); r[:, 2] += rb[0, 2] - r[:15, 2].mean(); L, r = over_feet(L, r, rb[0, 1] - feetmid(Lb[:1], rb[:1])[0, 1]); f = feetmid(L, r).mean(0) - feetmid(Lb[:1], rb[:1])[0]; r[:, :2] -= f[:2]
    L, r = settle(L, r, Lb[0], rb[0], .9, .9); return stationary("idle_shift", L, r, loop=True, thr=9., speed_mps=0, source="CMU 77_02")
def job_look(_):
    Lb, rb = idle(); n = 151; L = np.concatenate([Lb, Lb[1:]])[:n].copy(); r = np.concatenate([rb, rb[1:]])[:n].copy(); L, r = settle(L, r, Lb[0], rb[0], 0, .8); t = np.arange(n) / FPS
    k = lambda pts: np.interp(t, *zip(*pts)); y = gf(k([(0, 0), (.5, 0), (1.15, 42), (2.1, 46), (2.9, -34), (3.9, -40), (4.6, 0), (5, 0)]), 5); p = gf(k([(0, 0), (.6, 0), (1.2, -5), (2.2, 3), (3, -6), (3.8, 2), (4.6, 0), (5, 0)]), 5)
    for b, wy in (("spine_02", .08), ("spine_03", .14), ("neck_01", .33), ("head", .45)):
        L[:, I[b]] = L[:, I[b]] @ Rot.from_euler("zx", np.stack([y * wy, p * wy * 1.6], 1), degrees=True).as_matrix()
    return stationary("look_around", L, r, loop=True, speed_mps=0, source="100STYLE Neutral_ID + authored head and spine layer")
def job_turn(a):
    name, path, t0, t1, rate, deg = a; Lb, rb = idle(); L, r = station(path, t0, t1, rate, curl=.36, arm_out=5, hand=0); L, r = to_origin(L, r); L = flatten_feet(L, r); L, r = over_feet(L, r, rb[0, 1] - feetmid(Lb[:1], rb[:1])[0, 1]) if abs(deg) < 1 else (L, r); n = len(L); t = np.linspace(0, 1, n)
    y = yaw_of(L); prog = gf(y - y[0], 4); prog = (prog - prog[0]) / (prog[-1] - prog[0]) * np.radians(deg); prog = np.maximum.accumulate(prog * np.sign(deg)) * np.sign(deg)
    m = feetmid(L, r); c = np.stack([np.interp(t, [0, 1], [m[0, i], m[-1, i]]) for i in (0, 1)] + [t * 0], 1); p = I["pelvis"]; R = ry(-prog); L[:, p] = R @ L[:, p]; r = np.einsum("fij,fj->fi", R, r - c)
    r[:, 1] += rb[0, 1] - r[0, 1]; r[:, 0] += rb[0, 0] - r[0, 0]; r[:, 2] += rb[0, 2] - np.median(r[:, 2]); L, r = settle(L, r, Lb[0], rb[0], .25, .3)
    return stationary(name, L, r, yaw=prog, loop=False, speed_mps=0, source=path, yaw_degrees=deg, yaw_curve_deg=[round(float(np.degrees(x)), 2) for x in prog])
def job_jump(_):
    """one captured standing jump split into start (anticipation to toe-off), rise, fall loop and land; root height is the controller's job."""
    Lb, rb = idle(); L, r = station("cmu/16_02.bvh", 1.05, 3.05, curl=.4, arm_out=5, hand=0); L, r = to_origin(L, r); L = flatten_feet(L, r); r[:, :2] += rb[0, :2] - r[0, :2]; r[:, 2] += rb[0, 2] - r[:5, 2].mean()
    G, P = fk(L, r); low = np.min([np.min([q[:, 2] for q in footpts(G, P, s)], 0) for s in "lr"], 0); low -= np.percentile(low, 20); air = np.where(low > .035)[0]; a, b = air[0], air[-1]; n = len(L)
    apex = a + int(np.argmax(low[a:b + 1])); print("  jump: takeoff", a / FPS, "apex", apex / FPS, "land", b / FPS, "of", n / FPS, "clearance", round(low.max(), 3))
    t = np.arange(n); z = np.where((t >= a) & (t <= b), low - .035 * 0, 0); r[:, 2] -= z; out = []
    def part(nm, i, j, hd, tl, loop=False, **k):
        l, q = L[i:j + 1].copy(), r[i:j + 1].copy()
        if hd or tl: l, q = settle(l, q, Lb[0], rb[0], hd, tl)
        return l, q
    s0 = max(0, a - round(.42 * FPS)); l, q = part("", s0, a, .12, 0); out.append(stationary("jump_start", l, q, airborne=True, speed_mps=0, source="CMU 16_02", takeoff_time=round((a - s0) / FPS, 3)))
    l, q = part("", a, apex + 1, 0, 0); inf = {s: np.zeros(len(l), bool) for s in ("l", "r", "lb", "rb")}; out.append(finish("jump_rise", l, q, inf, np.zeros((len(l), 3)), np.zeros(len(l)), False, speed_mps=0, source="CMU 16_02"))
    m = 31; F = np.repeat(L[apex + 1][None], m, 0); q = np.repeat(r[apex + 1][None], m, 0); u = np.linspace(0, 2 * np.pi, m)
    for s, sg, ph in (("l", 1, 0), ("r", -1, 1.1)):
        F[:, I["upperarm_" + s]] = Rot.from_euler("yx", np.stack([-sg * (16 + 5 * np.sin(u + ph)), 6 * np.sin(u + ph + .7)], 1), degrees=True).as_matrix() @ F[:, I["upperarm_" + s]]
        F[:, I["thigh_" + s]] = Rot.from_euler("x", 3.5 * np.sin(u + ph * 2)[:, None] - (6 if s == "l" else -2), degrees=True).as_matrix() @ F[:, I["thigh_" + s]]
        F[:, I["calf_" + s]] = F[:, I["calf_" + s]] @ Rot.from_euler("x", 4 * np.sin(u + ph * 2 + .8)[:, None] + (10 if s == "l" else 4), degrees=True).as_matrix()
    F[:, I["spine_02"]] = F[:, I["spine_02"]] @ Rot.from_euler("xz", np.stack([1.5 * np.sin(u), 1.2 * np.cos(u)], 1), degrees=True).as_matrix(); q[:, 2] += .006 * np.sin(u); F[-1] = F[0]; q[-1] = q[0]
    inf = {s: np.zeros(m, bool) for s in ("l", "r", "lb", "rb")}; out.append(finish("fall_loop", F, q, inf, np.zeros((m, 3)), np.zeros(m), True, speed_mps=0, source="CMU 16_02 airborne pose + authored sway"))
    e = min(n - 1, b + round(.95 * FPS)); l, q = part("", b, e, 0, .4); out.append(stationary("land", l, q, airborne=True, speed_mps=0, source="CMU 16_02")); return out
W1 = [(cycle, a) for a in [
 dict(name="walk", path="cmu/07_01.bvh", speed_hint=1.4, minT=.9, maxT=1.3, curl=.36, hand=0, source="CMU 07_01"),
 dict(name="jog", path="cmu/16_36.bvh", speed_hint=2.8, minT=.6, maxT=.95, rate=1.06, curl=.75, hand=0, arm_out=6, source="CMU 16_36"),
  dict(name="sprint", path="cmu/127_06.bvh", speed_hint=4.2, minT=.5, maxT=.85, rate=1.2, curl=.85, hand=0, arm_out=6, source="CMU 127_06"),
 dict(name="walk_back", path="100style/Neutral_BW.bvh", t=(6.4, 130), speed_hint=.95, dirn=(0, 1), minT=.8, maxT=1.5, rate=1.15, curl=.36, chest=0., source="100STYLE Neutral_BW"),
 dict(name="strafe_left", path="100style/Neutral_SW.bvh", t=(6, 95), speed_hint=.95, dirn=(1, 0), minT=.8, maxT=1.6, rate=1.35, curl=.36, chest=0., source="100STYLE Neutral_SW"),
 dict(name="strafe_right", path="100style/Neutral_SW.bvh", t=(6, 95), speed_hint=.95, dirn=(-1, 0), minT=.8, maxT=1.6, rate=1.35, curl=.36, chest=0., source="100STYLE Neutral_SW")]]
def call(a): return a[0](**a[1]) if isinstance(a[1], dict) else a[0](a[1])
JOBS = W1 + [(job_idle, 0), (job_shift, 0), (job_look, 0), (job_jump, 0), (job_turn, ("turn_left_90", "cmu/69_17.bvh", .72, 2.62, 1.45, 90)), (job_turn, ("turn_right_90", "cmu/69_18.bvh", .95, 2.95, 1.45, -90)),
 (job_turn, ("turn_left_180", "cmu/69_17.bvh", .72, 4.05, 1.7, 180)), (job_turn, ("turn_right_180", "cmu/69_18.bvh", .95, 4.05, 1.7, -180))]
if __name__ == "__main__":
    pick = sys.argv[1:]; jobs = [j for j in JOBS if not pick or any(p in str(j[1]) + j[0].__name__ for p in pick)]
    with ProcessPoolExecutor(6) as e: res = [y for x in e.map(call, jobs) for y in (x if isinstance(x, list) else [x])]
    if pick and (W / "anims.json").exists(): old = json.load(open(W / "anims.json"))["clips"]; new = {r["name"]: r for r in res}; res = [new.pop(o["name"], o) for o in old] + list(new.values())
    json.dump({"bones": N, "clips": res}, open(W / "anims.json", "w")); print(len(res), "clips")
