from pathlib import Path
import json
root=Path('frontend/public');path=root/'reconstruction-zones.json';registry=json.loads(path.read_text());manifest=json.loads((root/'reconstruction-assets/surfaces/manifest.json').read_text())
for zone in registry['zones']:
 for candidate in zone['candidates']:
  if candidate.get('surfacePatches'):
   source=candidate['id'][8:];record=next(s for s in manifest['sources'] if s['id']==source+'-surfaces');candidate['experimentalPreview']['sha256']=record['sha256'];candidate['surfacePatches']=[s for s in manifest['patches'] if s['source']==source]
path.write_text(json.dumps(registry,indent=2)+'\n')
print('Updated rendering-owned surface registration; no campus files written.')
