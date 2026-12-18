"""Move every embedded image of a GLB into a shared, content-addressed folder and repack the binary chunk.
Images become {"uri": "<relative path>/<sha256>.<ext>"}; identical images in different GLBs then share one file
(one download with immutable caching). Handles EXT_meshopt_compression views that point into buffer 0."""
import hashlib, json, struct, os
from pathlib import Path

EXT = {"image/jpeg": "jpg", "image/png": "png", "image/ktx2": "ktx2", "image/webp": "webp"}


def share(glb: Path, shared_dir: Path):
    b = glb.read_bytes(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n])
    if len(b) <= 20 + n + 8 or not j.get('images'):
        return 0, []
    bl = struct.unpack('<I', b[20 + n:24 + n])[0]; bin0 = b[28 + n:28 + n + bl]
    views = j['bufferViews']; img_views = {im['bufferView'] for im in j['images'] if 'bufferView' in im}
    moved = []
    for im in j['images']:
        if 'bufferView' not in im:
            continue
        v = views[im['bufferView']]; d = bin0[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]
        h = hashlib.sha256(d).hexdigest(); ext = EXT.get(im.get('mimeType'), 'bin'); f = shared_dir / f"{h}.{ext}"
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(d)
        im.pop('bufferView'); im['uri'] = os.path.relpath(f, glb.parent).replace('\\', '/'); moved.append((h, len(d)))
    # regions of buffer 0 still needed: direct views on buffer 0 and meshopt sources on buffer 0
    regions = []
    for i, v in enumerate(views):
        if i in img_views:
            continue
        if v.get('buffer', 0) == 0 and 'byteLength' in v and not (v.get('extensions', {}).get('EXT_meshopt_compression') and j['buffers'][0].get('extensions', {}).get('EXT_meshopt_compression', {}).get('fallback')):
            regions.append(('view', i, v.get('byteOffset', 0), v['byteLength']))
        m = v.get('extensions', {}).get('EXT_meshopt_compression')
        if m and m.get('buffer', 0) == 0:
            regions.append(('mesh', i, m.get('byteOffset', 0), m['byteLength']))
    out = bytearray(); remap = {}
    for kind, i, off, ln in sorted(regions, key=lambda r: r[2]):
        key = (off, ln)
        if key not in remap:
            while len(out) % 4: out.append(0)
            remap[key] = len(out); out += bin0[off:off + ln]
        if kind == 'view':
            views[i]['byteOffset'] = remap[key]
        else:
            views[i]['extensions']['EXT_meshopt_compression']['byteOffset'] = remap[key]
    # drop image views (keep indices stable: make them zero-length placeholders is invalid; instead remove and reindex)
    keep = [i for i in range(len(views)) if i not in img_views]; idx = {o: k for k, o in enumerate(keep)}
    j['bufferViews'] = [views[i] for i in keep]
    for a in j.get('accessors', []):
        if 'bufferView' in a: a['bufferView'] = idx[a['bufferView']]
        sp = a.get('sparse')
        if sp:
            sp['indices']['bufferView'] = idx[sp['indices']['bufferView']]; sp['values']['bufferView'] = idx[sp['values']['bufferView']]
    while len(out) % 4: out.append(0)
    j['buffers'][0]['byteLength'] = len(out)
    js = json.dumps(j, separators=(',', ':')).encode(); js += b' ' * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(out)
    glb.write_bytes(struct.pack('<III', 0x46546C67, 2, total) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(out), 0x004E4942) + bytes(out))
    return len(b) - total, moved
