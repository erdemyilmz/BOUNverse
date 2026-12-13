import json,hashlib
from pathlib import Path
root=Path('qa_review/iteration_07');before=json.loads((root/'inputs/source_hashes.before.json').read_text())
after={p:hashlib.sha256(Path(p).read_bytes()).hexdigest() if Path(p).exists() else None for p in before}
changed=[p for p in before if before[p]!=after[p]]
recon=[p for p in before if 'recon' in p.lower() or p.lower().endswith('.spz')]
out={'note':'Concurrent Claude exports changed some source files; frontend work did not write these paths. Both matched QA phases replay frozen input bytes. Current export was tested separately.','baselineFiles':len(before),'changedSinceBaseline':changed,'reconstructionFiles':recon,'reconstructionUnchanged':all(before[p]==after[p] for p in recon),'after':after}
import trimesh
geometry={}
for name,p in [('archived',root/'inputs/campus/models/terrain/terrain.glb'),('current',Path('frontend/public/campus/models/terrain/terrain.glb'))]:
 geometry[name]={k:{'vertices':len(g.vertices),'faces':len(g.faces),'geometrySha256':hashlib.sha256(g.vertices.tobytes()+g.faces.tobytes()).hexdigest()} for k,g in trimesh.load(p,force='scene').geometry.items()}
out['terrainGeometry']=geometry
out['terrainGeometryUnchanged']=geometry['archived']==geometry['current']
(root/'source-audit.json').write_text(json.dumps(out,indent=2))
print(json.dumps({k:v for k,v in out.items() if k!='after'},indent=2))
