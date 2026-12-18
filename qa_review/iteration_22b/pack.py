"""Read-only adapter for the published distant schema. Run from project root."""
import hashlib,json,struct,math
from pathlib import Path
import numpy as np
source=Path('data/bosphorus')
import sys
out=Path(sys.argv[1]) if len(sys.argv)>1 else Path('frontend/public/environment/strait22')
campus=Path('frontend/public/campus')
contract=json.loads((campus/'production/manifest.json').read_bytes())['distant22']
published=campus/contract['url']
assert hashlib.sha256(published.read_bytes()).hexdigest()==contract['sha256']
out.mkdir(parents=True,exist_ok=True)
blob=bytearray()
hashes={}
def read(name):
 p=source/name
 assert p.resolve().is_relative_to(source.resolve())
 b=p.read_bytes()
 hashes[name]=hashlib.sha256(b).hexdigest()
 return b
def add(b):
 blob.extend(bytes(-len(blob)%4))
 start=len(blob)
 blob.extend(b)
 return [start,len(b)]
def primitive(name):
 b=read(name)
 size=struct.unpack_from('<I',b,12)[0]
 j=json.loads(b[20:20+size])
 assert len(j['nodes'])==1 and not set(j['nodes'][0]).intersection(['scale','rotation','translation','matrix'])
 a,=j['meshes'][0]['primitives']
 def array(i):
  x=j['accessors'][i];v=j['bufferViews'][x['bufferView']]
  assert 'byteStride' not in v
  offset=28+size+v.get('byteOffset',0)+x.get('byteOffset',0)
  return np.frombuffer(b,dtype={5125:'<u4',5126:'<f4'}[x['componentType']],count=x['count']*{'SCALAR':1,'VEC2':2,'VEC3':3}[x['type']],offset=offset)
 return array(a['attributes']['POSITION']).reshape(-1,3),array(a['indices']),array(a['attributes']['TEXCOORD_0']).reshape(-1,2)
def mesh(rows):
 pos=[];idx=[];uv=[];start=0
 for i,(p,f,t) in enumerate(rows):
  pos.append(p);idx.append(f+start);start+=len(p)
  uv.append(((t.clip(.01,.99)+[i%8,i//8])/8).astype('<f4'))
 return dict(xyz=add(np.concatenate(pos).tobytes()),index=add(np.concatenate(idx).tobytes()),uv=add(np.concatenate(uv).tobytes()))
m=json.loads(read('environment22.json'))
assert m['schema']=='bounverse.distant.v1' and abs(m['water']['sea_y']+101.118)<.001
# Use the masters before meshopt quantization for the combined static buffers.
# The descriptor and raw instance streams must agree with the published release.
descriptor=json.loads(published.read_bytes())
descriptor.pop('published')
assert descriptor==m
chunks=m['terrain']['chunks']
pages=[]
for k in range(0,len(chunks),64):
 rows=[];jpg=[]
 for c in chunks[k:k+64]:
  x,z,u,v=c['bounds_xz']
  dist=math.hypot((x+u)/2-150,(z+v)/2-80)
  lod=next(i for i,r in enumerate(m['streaming']['lod_distance_m']) if dist<r)
  while 'lod'+str(lod) not in c['lods']:lod-=1
  rows.append(primitive('terrain/'+c['lods']['lod'+str(lod)]['file']))
  jpg.append(add(read('landcover/'+c['albedo'])))
 pages.append(dict(**mesh(rows),jpg=jpg))
water=[primitive('water/'+c['file']) for c in m['water']['tiles']]
sea=mesh(water)
# Rasterize only unpaired outer edges. Include the campus cutout in adjacency
# so its shared boundary cannot create a rectangular band of shallow water.
from collections import Counter
from scipy.ndimage import distance_transform_edt
edges=Counter()
for p,f,_ in water+[primitive('water/'+m['water']['campus_overlap']['file'])]:
 pts=[tuple(x) for x in np.round(p[:,[0,2]],2)]
 for a,b,c in f.reshape(-1,3):
  for u,v in [(a,b),(b,c),(c,a)]:edges[tuple(sorted((pts[u],pts[v])))]+=1
grid=np.ones((2048,2048),dtype=np.uint8)
for (a,b),count in edges.items():
 if count!=1:continue
 line=np.linspace(a,b,2+int(math.dist(a,b)/5))
 x,z=np.rint((line+16384)/16).astype(int).T
 valid=(x>=0)&(z>=0)&(x<2048)&(z<2048)
 grid[z[valid],x[valid]]=0
mask=add((255*np.exp(-distance_transform_edt(grid)*16/32)).astype('u1').tobytes())
marks=[add(read('landmarks/'+c['file'])) for c in m['landmarks']['meshes']]
batches=[]
for group in ['vegetation','buildings']:
 for c in (m.get(group) or {}).get('batches',[]):
  data=read(group+'/'+c['file'])
  assert (published.parent/group/c['file']).read_bytes()==data
  assert c['stride']==10 and len(data)==40*c['count'] and c['geometry'] in ('box','hip','crown')
  batches.append(dict(kind=c['geometry'],data=add(data)))
h=hashlib.sha256(blob).hexdigest()
(out/(h+'.bin')).write_bytes(blob)
(out/'index.json').write_text(json.dumps(dict(schema=1,publication=contract['sha256'],sha256=h,bytes=len(blob),seaY=m['water']['sea_y'],mask=mask,sea=sea,pages=pages,marks=marks,batches=batches),separators=(',',':')))
(out/'sources.json').write_text(json.dumps(dict(source='data/bosphorus',publication=contract,step=m['step'],centre=[150,80],attribution='© OpenStreetMap contributors (ODbL), Copernicus GLO-30 and Overture Maps Foundation. See /campus/production/LICENSES.md, Step 22A.',sha256=hashes),indent=2))
print(h,len(blob),len(pages),len(batches))
