"""Step 21A tree architectures. Re-uses the 19A generator (space colonisation, pipe-model radii, photographic foliage
cards, bounverse.wind.v1 attributes, LOD0/LOD1, pivot at trunk base) with four new crown architectures taken from the
campus photographs, so mature trees differ in structure and not only in scale:
  terrace   : mature broadleaf with a leaning trunk and a one-sided, flat-topped crown (gece n1/c2; trees on slopes lean
              to the light over the lawn). Ovate leaf sprays.
  spreading : old broad-domed broadleaf, low heavy limbs, crown wider than tall (2005 Commons photo, right).
  ovoid     : tall narrow evergreen ovoid, dense to the ground (gece c1/s1; bay / cherry-laurel habit). Laurel sprays.
  multistem : small tree forking at knee height into a vase of stems (lawn edges). Ovate sprays.
Species are not identified from the evidence; names describe habit only."""
import sys, json, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import trees19 as T
from common_ng import NG
FOL21 = NG / "work/v21/foliage"; OUT = NG / "work/v21/library"
NEW = {
    "terrace": dict(name="terrace broadleaf, mature, leaning one-sided crown (species not identified)", cat="tree_terrace", bark="chinese_hackberry_bark",
                    bark_tint=(.82, .8, .78), fol=str(FOL21 / "ovate"), base="broadleaf", variants=[("a", 211, 1.0), ("b", 212, .9), ("c", 213, 1.1)]),
    "spreading": dict(name="spreading old broadleaf, broad dome (species not identified)", cat="tree_spreading", bark="bark_platanus",
                      bark_tint=(.7, .7, .68), fol=str(FOL21 / "ovate"), base="plane", variants=[("a", 221, 1.0), ("b", 222, .9)]),
    "ovoid": dict(name="ovoid evergreen small tree, bay / cherry-laurel habit (species not identified)", cat="tree_ovoid", bark="chinese_hackberry_bark",
                  bark_tint=(.6, .6, .58), fol=str(FOL21 / "laurel"), base="broadleaf", variants=[("a", 231, 1.0), ("b", 232, .85)]),
    "multistem": dict(name="multi-stem small tree, vase habit (species not identified)", cat="tree_multistem", bark="chinese_hackberry_bark",
                      bark_tint=(.75, .72, .7), fol=str(FOL21 / "ovate"), base="broadleaf", variants=[("a", 241, 1.0), ("b", 242, .85)]),
}
NATTR = {"terrace": 3600, "spreading": 4600, "ovoid": 2600, "multistem": 2000}
RBASE = {"terrace": .42, "spreading": .55, "ovoid": .2, "multistem": .15}
TINT = {"terrace": (.86, .9, .8), "spreading": (.84, .88, .78), "ovoid": (.78, .86, .76), "multistem": (.9, .93, .82)}
_env0 = T.envelope


def envelope(sp, rng, age):
    a = min(age, 1.15)
    if sp == "terrace":
        H = rng.uniform(13, 16) * (.55 + .45 * a); R = rng.uniform(5.2, 6.4) * (.55 + .45 * a); Hb = rng.uniform(2.6, 3.4)
        cy = Hb + (H - Hb) * .55; lean = rng.uniform(1.6, 2.6)
        main = (np.array([lean, cy, rng.normal(0, .5)]), np.array([R, (H - Hb) * .48, R * rng.uniform(.75, .9)]))
        lobes = [main]
        for _ in range(int(rng.integers(5, 8))):
            c = main[0] + [rng.uniform(-.2, 1.0) * R * .6, rng.normal(0, (H - Hb) * .16), rng.normal(0, R * .4)]
            lobes.append((c, np.array([R, (H - Hb) * .4, R]) * rng.uniform(.35, .6)))
        return dict(H=H, R=R, Hb=Hb, lobes=lobes, shell=(.45, 1.0), leany=True)
    if sp == "spreading":
        H = rng.uniform(11, 13) * (.6 + .4 * a); R = rng.uniform(7.0, 8.5) * (.6 + .4 * a); Hb = rng.uniform(2.2, 2.8)
        cy = Hb + (H - Hb) * .5
        main = (np.array([rng.normal(0, .6), cy, rng.normal(0, .6)]), np.array([R, (H - Hb) * .42, R * rng.uniform(.85, 1.0)]))
        lobes = [main] + [(main[0] + [np.cos(t) * R * .55, rng.uniform(-1.5, .5), np.sin(t) * R * .55], np.array([R * .5, (H - Hb) * .3, R * .5]) * rng.uniform(.8, 1.1))
                          for t in rng.uniform(0, 2 * np.pi, int(rng.integers(5, 8)))]
        return dict(H=H, R=R, Hb=Hb, lobes=lobes, shell=(.42, 1.0))
    if sp == "ovoid":
        H = rng.uniform(7.5, 9.5) * (.6 + .4 * a); R = rng.uniform(2.3, 2.9) * (.6 + .4 * a); Hb = rng.uniform(.8, 1.2)
        main = (np.array([0, Hb + (H - Hb) * .5, 0]), np.array([R, (H - Hb) * .52, R * .9]))
        lobes = [main] + [(main[0] + rng.normal(0, 1, 3) * [R * .3, (H - Hb) * .2, R * .3], np.array([R, (H - Hb) * .4, R]) * rng.uniform(.4, .6)) for _ in range(3)]
        return dict(H=H, R=R, Hb=Hb, lobes=lobes, shell=(.3, 1.0))
    if sp == "multistem":
        H = rng.uniform(5.5, 7.0) * (.6 + .4 * a); R = rng.uniform(3.0, 3.6) * (.6 + .4 * a); Hb = .55
        cy = H * .62
        main = (np.array([0, cy, 0]), np.array([R, H * .3, R]))
        lobes = [main] + [(np.array([np.cos(t) * R * .55, cy - rng.uniform(0, .8), np.sin(t) * R * .55]), np.array([R * .5, H * .25, R * .5])) for t in np.linspace(0, 2 * np.pi, 5)[:-1] + rng.uniform(0, 1)]
        return dict(H=H, R=R, Hb=Hb, lobes=lobes, shell=(.38, 1.0))
    return _env0(sp, rng, age)


def patched_build():
    src = open(T.__file__, encoding="utf-8").read()
    body = "def build(" + src.split("def build(")[1].split("\ndef materials(")[0]
    body = body.replace("env = envelope(sp, rng, age)", "env = envelope21(sp, rng, age)")
    body = body.replace('n_attr = {"stonepine": 3200, "plane": 4200, "broadleaf": 2800, "cedar": 5200}[sp]', "n_attr = NATTR[sp]")
    body = body.replace('r_base = {"stonepine": .36, "plane": .48, "broadleaf": .26, "cedar": .5}[sp]', "r_base = RBASE[sp]")
    body = body.replace("}[sp]", "}[BASE21(sp)]").replace(".get(sp, .35)", ".get(BASE21(sp), .35)")
    body = body.replace("sat = {", "sat = SAT21[sp] if (sp in SAT21 and lod == 0) else {").replace("size = {", "size = SIZE21.get(sp, 1.0) * {")
    body = body.replace('sp == "stonepine"', 'BASE21(sp) == "stonepine"').replace("sp != \"plane\"", "BASE21(sp) != \"plane\"")
    ns = dict(T.__dict__); ns.update(SAT21={'terrace': 6, 'spreading': 6, 'ovoid': 6, 'multistem': 4}, SIZE21={'terrace': .92, 'spreading': .92, 'ovoid': .9, 'multistem': .9}, envelope21=envelope, NATTR=NATTR, RBASE=RBASE, BASE21=lambda s: NEW[s]["base"] if s in NEW else s)
    exec(compile(body, T.__file__, "exec"), ns)
    return ns["build"]


def main(only=None):
    T.SPECIES.update(NEW)
    for k, v in NEW.items(): T.FOLTINT[k] = TINT[k]; T.WIND[k] = dict(T.WIND[v["base"]])
    T.WIND["ovoid"].update(maxTrunkBendRad=.02, maxBranchBendRad=.08)
    T.build = patched_build(); T.OUT = OUT; OUT.mkdir(parents=True, exist_ok=True)
    src = open(T.__file__, encoding="utf-8").read()
    mainsrc = "def main(" + src.split("def main(")[1].split("\nif __name__")[0]
    mainsrc = mainsrc.replace('aid = f"{sp}19_{var}"', 'aid = f"{sp}21_{var}"').replace('"trees19.json"', '"trees21.json"').replace('"step": "19A"', '"step": "21A"')
    ns = dict(T.__dict__); exec(compile(mainsrc, T.__file__, "exec"), ns)
    ns["main"](only or list(NEW))


if __name__ == "__main__":
    main(sys.argv[1:] or None)
