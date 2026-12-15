"""Rendering-owned calibrated colour baking and SPZ partitioning. Never writes source assets."""
import sys,json,hashlib,shutil
from pathlib import Path
sys.path.insert(0,str(Path('pipeline').resolve()))
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from PIL import Image
from atlas_refined import spz
ROOT=Path('frontend/public');OUT=ROOT/'reconstruction-assets/surfaces';OUT.mkdir(exist_ok=True)
DATA=Path('data/local_reconstruction/datasets/mv_khw_v')
campus=json.loads((ROOT/'campus/campus.json').read_text());coverage=json.loads(Path('data/local_reconstruction/coverage/coverage.json').read_text())
assets={a['id']:a for a in campus['assets']};cams={}
for l in (DATA/'sparse/0/cameras.txt').read_text().splitlines():
 if l and not l.startswith('#'):
  a=l.split();cams[int(a[0])]=list(map(float,a[2:]))
frames=[]
for l in (DATA/'sparse/0/images.txt').read_text().splitlines():
 if not l or l.startswith('#'):continue
 a=l.split()
 if len(a)!=10:continue
 q=np.array(list(map(float,a[1:5])));R=Rotation.from_quat(q[[1,2,3,0]]).as_matrix();t=np.array(list(map(float,a[5:8])));K=cams[int(a[8])];C=-R.T@t+np.array([168,-13,75]);frames.append(dict(name=a[9],R=R,t=t,C=C,K=K))
sources={};provenance=[]
for key,url in [('pilot','local_pilot/local_pilot_compact.spz'),('multiview','local_multiview/local_multiview_compact.spz')]:
 path=ROOT/'campus'/url;s=spz.read(path);sources[key]=(s,s.xyz+np.array([168,-13,75]));provenance.append(dict(id=key,url=url,sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
atlas=np.zeros((4096,4096,4),np.uint8);patches=[];kept={k:np.zeros(len(v[0]),bool) for k,v in sources.items()};images={}
def picture(f):
 name=f['name']
 if name not in images:
  im=np.array(Image.open(DATA/'images'/name).convert('RGBA'));mp=DATA/'masks'/name
  if mp.exists():im[:,:,3]=np.minimum(im[:,:,3],np.array(Image.open(mp).convert('L')))
  rgb=im[:,:,:3].astype(float)/255;green=(rgb[:,:,1]>rgb[:,:,0]*1.08)&(rgb[:,:,1]>rgb[:,:,2]*1.14)&((rgb.max(2)-rgb.min(2))>.09);im[green,3]=0;images[name]=im
 return images[name]
def bake(patch,points,shape,source):
 s,xyz=sources[source];a=np.array(patch['a']);b=np.array(patch['b']);v=b-a;length=np.linalg.norm(v);u=v/length
 if patch['kind']=='facade':
  n=np.array(patch['normal']);along=(xyz[:,[0,2]]-a)@u;side=(xyz[:,[0,2]]-a)@n
  m=(np.abs(side)<1.6)&(along>-.1)&(along<length+.1)&(xyz[:,1]>patch['minY'])&(xyz[:,1]<patch['maxY'])
 else:
  along=np.clip((xyz[:,[0,2]]-a)@u,0,length);foot=a+along[:,None]*u;dist=np.linalg.norm(xyz[:,[0,2]]-foot,axis=1);y=patch['minY']+(patch['maxY']-patch['minY'])*along/length;m=(dist<patch['width'])&(np.abs(xyz[:,1]-y)<.35)&((xyz[:,0]<178) if source=='pilot' else (xyz[:,0]>=178))
 m &= (s.alpha>.02)&(np.exp(s.log_scale).max(1)<(2.5 if patch['kind']=='facade' else .7))
 kept[source]|=m
 support=np.flatnonzero(m&(s.alpha>.15));rgba=np.zeros((len(points),4),np.uint8)
 if len(support)>10:
  tree=cKDTree(xyz[support]);distance,index=tree.query(points,k=1);dc=s.colors01()[support[index]];valid=distance<.6
  centre=points.mean(0);rank=[]
  for f in frames:
   ray=f['C']-centre;d=np.linalg.norm(ray);q=f['R']@(centre-np.array([168,-13,75]))+f['t'];w,h,fx,fy,cx,cy=f['K']
   incidence=ray[1]/d if patch['kind']=='ground' else np.dot(ray[[0,2]],np.array(patch['normal']))/d
   if q[2]<=1 or d>55 or incidence<.25:continue
   px=fx*q[0]/q[2]+cx;py=fy*q[1]/q[2]+cy
   if -.3*w<px<1.3*w and -.3*h<py<1.3*h:rank.append((incidence/max(d,2),f))
  rank.sort(key=lambda x:x[0],reverse=True);best=np.zeros(len(points));used=[]
  for _,f in rank[:20]:
   im=picture(f);w,h,fx,fy,cx,cy=f['K'];q=(f['R']@(points-np.array([168,-13,75])).T).T+f['t'];px=fx*q[:,0]/np.maximum(q[:,2],.01)+cx;py=fy*q[:,1]/np.maximum(q[:,2],.01)+cy;ok=valid&(q[:,2]>1)&(px>4)&(px<w-4)&(py>4)&(py<h-4);ix=np.clip(px.astype(int),0,int(w)-1);iy=np.clip(py.astype(int),0,int(h)-1);pixels=im[iy,ix];consistent=np.abs(pixels[:,:3]/255-dc).mean(1)<.28;score=(pixels[:,3]/255)*(1-np.maximum(np.abs(px-w/2)/(w/2),np.abs(py-h/2)/(h/2)))*ok*consistent
   take=score>best
   if take.any():rgba[take,:3]=pixels[take,:3];rgba[take,3]=np.minimum(230,(score[take]*400)).astype(np.uint8);best[take]=score[take];used.append(f['name'])
  patch['photographs']=used;patch['colourSupportFraction']=float((rgba[:,3]>64).mean())
 else:patch['photographs']=[];patch['colourSupportFraction']=0
 slot=len(patches);col=slot%4;row=slot//4;W,H=shape;atlas[row*512:row*512+H,col*1024:col*1024+W]=rgba.reshape(H,W,4);patch['atlasRect']=[col/4,row/8,W/4096,H/4096];patch['source']=source;patches.append(patch)
# Reliable photographed GIS facade planes; keep original architectural topology.
for bid in ['BSC-018','BSC-021']:
 a=assets['arch-'+bid];faces=coverage['buildings'][bid]['facades_seen'];faces=sorted(faces,key=lambda f:sum(v['frames'] for v in f['sources'].values())*f['length_m']**.5,reverse=True)[:8]
 for fi,f in enumerate(faces):
  pa=np.array(f['a']);pb=np.array(f['b']);v=pb-pa;L=np.linalg.norm(v);u=v/L;bearing=np.deg2rad(f['normal_bearing_deg']);n=np.array([np.sin(bearing),-np.cos(bearing)]);lo=a['position'][1];hi=lo+18
  H,W=512,1024;x=(np.arange(W)+.5)/W*L;y=hi-(np.arange(H)+.5)/H*(hi-lo);xx,yy=np.meshgrid(x,y);xz=pa+xx.reshape(-1,1)*u;points=np.c_[xz[:,0],yy.reshape(-1),xz[:,1]]
  patch=dict(id=bid+'-'+str(fi),kind='facade',assetId='arch-'+bid,a=pa.tolist(),b=pb.tolist(),normal=n.tolist(),minY=lo,maxY=hi,width=1.6)
  bake(patch,points,(W,H),'multiview')
# Narrow, observed ground ribbons; photographic trees are deliberately not inferred.
path=json.loads((ROOT/'campus/atlas_pilot/viewing_regions.json').read_text())['observed_headings'];path=path[::10]+[path[-1]]
for idx,(f,g) in enumerate(zip(path,path[1:])):
 a=np.array([f['x'],f['z']]);b=np.array([g['x'],g['z']]);L=np.linalg.norm(b-a)
 if L<.3:continue
 u=(b-a)/L;n=np.array([-u[1],u[0]]);H,W=256,1024;xx,zz=np.meshgrid((np.arange(W)+.5)/W*L,((np.arange(H)+.5)/H*2-1)*1.8);xz=a+xx.reshape(-1,1)*u+zz.reshape(-1,1)*n;y=f['y']-1.19+(g['y']-f['y'])*xx.reshape(-1)/L;points=np.c_[xz[:,0],y,xz[:,1]];patch=dict(id='ground-'+str(idx),kind='ground',a=a.tolist(),b=b.tolist(),normal=n.tolist(),minY=f['y']-1.19,maxY=g['y']-1.19,width=1.8)
 bake(patch,points,(W,H),'pilot' if (a[0]+b[0])/2<178 else 'multiview')
Image.fromarray(atlas).save(OUT/'colour-atlas.png')
for key,(s,xyz) in sources.items():
 subset=s.subset(kept[key]);file=OUT/(key+'-surfaces.spz');spz.write(subset,file);print(key,'partition',len(subset),'/',len(s));provenance.append(dict(id=key+'-surfaces',url='surfaces/'+file.name,sha256=hashlib.sha256(file.read_bytes()).hexdigest(),bytes=file.stat().st_size,splats=len(subset)))
manifest=dict(version=1,origin=campus['origin'],transform=dict(position=[168,-13,75],rotation=[0,0,0],scale=[1,1,1]),atlas='surfaces/colour-atlas.png',patches=patches,sources=provenance,validation='experimental source-supported surface partition; not unrestricted geographic validation',method='Calibrated images on existing GIS facade planes and near-walk ground; people/sky/green masks and Gaussian distance/colour agreement. No geometry reconstruction.')
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2));print('patches',len(patches),'baked fractions',[(p['id'],round(p['colourSupportFraction'],2)) for p in patches])
