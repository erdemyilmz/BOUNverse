"""Finds identical embedded images across the served GLBs (by sha256 of the image bytes)."""
import json, struct, hashlib, sys, collections
from pathlib import Path
def images(p):
    b = open(p, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); bin0 = 20 + n + 8
    out = []
    for im in j.get('images', []):
        if 'bufferView' not in im: continue
        v = j['bufferViews'][im['bufferView']]; o = bin0 + v.get('byteOffset', 0); d = b[o:o + v['byteLength']]
        out.append((hashlib.sha256(d).hexdigest(), len(d), im.get('name', '')))
    return out
root = Path(sys.argv[1]); files = json.load(open(sys.argv[2]))['files']
occ = collections.defaultdict(list)
for f in files:
    if not f['file'].endswith('.glb') or f['package'] not in ('core', 'stream'): continue
    try:
        for h, n, name in images(root / f['file']): occ[h].append((f['file'], n, name))
    except Exception as e: pass
tot = sum(v[0][1] * len(v) for v in occ.values()); uniq = sum(v[0][1] for v in occ.values())
dup = sorted(((len(v), v[0][1], v[0][2], sorted({x[0] for x in v})[:4]) for v in occ.values() if len(v) > 1), key=lambda x: -x[0] * x[1])
print(f'images {sum(len(v) for v in occ.values())}, bytes {tot/1e6:.1f} MB, unique {uniq/1e6:.1f} MB, duplicate {(tot-uniq)/1e6:.1f} MB')
for d in dup[:15]: print(d[0], f'{d[1]/1e6:.2f}', d[2], d[3])
json.dump({'total': tot, 'unique': uniq, 'top': dup[:60]}, open(Path(__file__).parent / 'dedupe_scan.json', 'w'), indent=1)
