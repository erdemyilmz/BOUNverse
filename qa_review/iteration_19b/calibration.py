import cv2,numpy as np,hashlib,json,struct
from pathlib import Path
out={}
for asset in json.load(open('frontend/public/campus/production/manifest.json'))['library']:
 if not asset.get('category','').startswith('tree_'):continue
 for lod,entry in asset['lods'].items():
  original=Path('frontend/public/campus')/entry['url']
  new=Path('experiments/nextgen/work/v19/library')/original.parent.parent.name/original.name
  if not new.exists():continue
  def read(path):
   b=path.read_bytes();n=struct.unpack_from('<I',b,12)[0];doc=json.loads(b[20:20+n])
   m=doc['materials'][1];pbr=m['pbrMetallicRoughness']
   image=doc['images'][doc['textures'][pbr['baseColorTexture']['index']]['source']]
   v=doc['bufferViews'][image['bufferView']];data=b[n+28+v['byteOffset']:][:v['byteLength']]
   a=cv2.imdecode(np.frombuffer(data,np.uint8),-1);rgb=a[a[:,:,3]>127,:3][:,::-1]/255
   lin=np.where(rgb>.04045,((rgb+.055)/1.055)**2.4,rgb/12.92)
   return hashlib.sha256(b).hexdigest(),(lin.mean(0)*pbr['baseColorFactor'][:3]),m
  sha,before,m=read(original);assert sha==entry['sha256']
  target,after,mat=read(new)
  out[sha]=dict(name=m['name'],target=str(new),targetSHA=target,meanBefore=before.tolist(),meanTarget=after.tolist(),gain=(after/before).round(4).tolist(),specular=mat['extras']['foliageCorrection']['specularFactor'])
print({v['name']:v['gain'] for v in out.values()})
Path('qa_review/iteration_19b/calibration.json').write_text(json.dumps(out,indent=1))

Path('frontend/src/leaf-calibration.json').write_text(json.dumps({k:v['gain'] for k,v in out.items()},separators=(',',':')))
