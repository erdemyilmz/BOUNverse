"""Read Claude's prepared arrays/maps; write only rendering-owned variants."""
import hashlib, io, json
from pathlib import Path
import numpy as np
from PIL import Image
import trimesh
from scipy.spatial import cKDTree
Image.MAX_IMAGE_PIXELS=None
source=Path('experiments/nextgen/work/proj')
out=Path('frontend/public/environment/nextgen/architecture');out.mkdir(parents=True,exist_ok=True)
publication=json.loads(Path('frontend/public/campus/nextgen/manifest.json').read_text(encoding='utf8'))
zones=[]
def image(path,size):
    im=Image.open(path).convert('RGB');im.thumbnail((size,size),Image.Resampling.LANCZOS)
    b=io.BytesIO();im.save(b,format='WEBP',quality=92);return Image.open(io.BytesIO(b.getvalue()))
for name in ['BSC-018','BSC-021']:
    item=next(a for a in publication['assets'] if a['id']=='nextgen-'+name)
    folder=source/name;arrays=np.load(folder/'mesh.npz');anchor=np.array(item['position'])
    vertices=arrays['pos'].astype(float)-anchor
    original=trimesh.load(Path('frontend/public/campus/models/architecture')/(name+'.glb'),force='scene',process=False)
    centres=[];stone=[]
    for node in original.graph.nodes_geometry:
        transform,geo=original.graph[node];g=original.geometry[geo]
        centres.append(trimesh.transform_points(g.triangles_center,transform)+anchor)
        stone.extend(['stone' in str(g.visual.material.name).lower()]*len(g.faces))
    distances,nearest=cKDTree(np.vstack(centres)).query(arrays['pos'][arrays['faces']].mean(axis=1))
    keep=(distances<.002)&np.array(stone)[nearest]
    faces=arrays['faces'][keep]
    print(name,'masonry faces',len(faces),'source masonry',sum(stone),'matching',float((distances<.002).mean()))
    assert len(faces)>=sum(stone)*.99,'Masonry classification mismatch'
    levels=[]
    for tier,size in [(0,4096),(1,2048)]:
        mesh=trimesh.Trimesh(vertices,faces,process=False)
        material=trimesh.visual.material.PBRMaterial(baseColorTexture=image(folder/'albedo_delit.png',size),metallicFactor=0,roughnessFactor=1,doubleSided=False)
        mesh.visual=trimesh.visual.TextureVisuals(uv=arrays['uv'],material=material)
        mesh.remove_unreferenced_vertices()
        target=out/f'{name}-delit-lod{tier}.glb';mesh.export(target)
        levels.append(dict(distance=0 if tier==0 else 55,url='environment/nextgen/architecture/'+target.name,sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
    zones.append(dict(id='nextgen-delit-'+name,validated=False,experimental=True,position=item['position'],rotation=[0,0,0],scale=[1,1,1],bounds=dict(min=(arrays['pos'].min(axis=0)-.1).tolist(),max=(arrays['pos'].max(axis=0)+.1).tolist()),replaceAssetIds=item['replacesAssets'],materialNames=['stone'],levels=levels,releaseDistance=220))
origin=json.loads(Path('frontend/public/campus/campus.json').read_text())['origin']
registry=dict(version=1,origin=origin,zones=zones)
(out.parent/'mesh-zones.json').write_text(json.dumps(registry,indent=2))
print('Delit rendering-owned variants exported; original arrays/maps/publications unchanged')
