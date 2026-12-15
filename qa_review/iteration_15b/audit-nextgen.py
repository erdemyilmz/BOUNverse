import hashlib, json
from pathlib import Path
import numpy as np
import trimesh
from scipy.spatial import cKDTree

root = Path(__file__).parent
base = Path('frontend/public/campus')
publication = json.loads((base / 'nextgen/manifest.json').read_text(encoding='utf8'))
campus = json.loads((base / 'campus.json').read_text(encoding='utf8'))
checks, zones = [], []

def vertices(path):
    scene = trimesh.load(path, force='scene', process=False)
    points = np.vstack([
        trimesh.transform_points(scene.geometry[scene.graph[n][1]].vertices, scene.graph[n][0])
        for n in scene.graph.nodes_geometry])
    return np.unique(np.round(points, 4), axis=0)

for asset in publication['assets']:
    row = dict(id=asset['id'], position=asset['position'], observedTexelShare=asset['coverage']['observedTexelShare'])
    files = []
    for level in [asset['runtime']] + ([asset['lod1']] if 'lod1' in asset else []):
        path = Path('frontend/public' + level['url'])
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        files.append(dict(file=str(path), bytes=path.stat().st_size, sha256=sha, match=sha == level['sha256']))
    row['files'] = files
    if asset['kind'] == 'building':
        original = next(a for a in campus['assets'] if a['id'] == asset['replacesAssets'][0])
        source = vertices(base / original['url'])
        candidate = vertices(Path(files[0]['file']))
        row['sameUniquePositionsAt0_1mm'] = np.array_equal(source, candidate)
        row['sameTransform'] = original['position'] == asset['position'] and original['rotation'] == [0,0,0] and original['scale'] == [1,1,1]
        row['originalUniqueVertices'] = len(source)
        row['candidateUniqueVertices'] = len(candidate)
        row['maxNearestVertexDistanceMetres'] = max(float(cKDTree(source).query(candidate)[0].max()), float(cKDTree(candidate).query(source)[0].max()))
        lo, hi = candidate.min(axis=0) + asset['position'], candidate.max(axis=0) + asset['position']
        zones.append(dict(id=asset['id'], validated=False, position=asset['position'], rotation=[0,0,0], scale=[1,1,1],
                          bounds=dict(min=(lo-.05).tolist(), max=(hi+.05).tolist()), replaceAssetIds=asset['replacesAssets'],
                          levels=[dict(distance=0 if i == 0 else 40, url=Path(f['file']).name, sha256=f['sha256']) for i,f in enumerate(files)], releaseDistance=160))
    checks.append(row)
result = dict(status='Experimental publication discovered during final audit. Not production-approved. Building geometry equality is a placement check, not unrestricted photographic validation.',
              filesMatch=all(f['match'] for row in checks for f in row['files']), assets=checks)
(root/'nextgen-publication-audit.json').write_text(json.dumps(result, indent=2), encoding='utf8')
(root/'nextgen-proposed-registry.json').write_text(json.dumps(dict(version=1, origin=campus['origin'], zones=zones), indent=2), encoding='utf8')
print(json.dumps(result, indent=2))
