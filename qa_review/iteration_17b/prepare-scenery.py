from pathlib import Path
import json,math,hashlib
import numpy as np,trimesh,tifffile
from scipy.ndimage import map_coordinates
from shapely.geometry import Polygon,Point
r=Path('qa_review/iteration_17b');out=r/'scenery';out.mkdir(exist_ok=True)
m=json.loads(Path('frontend/public/campus/campus.json').read_text());origin=m['origin'];d=json.loads((r/'opposite-shore-osm.json').read_text());
with tifffile.TiffFile('data/raw/dem/Copernicus_DSM_COG_10_N41_00_E029_00_DEM.tif') as tif:
 dem=tif.pages[0].asarray();tie=tif.pages[0].tags['ModelTiepointTag'].value;scale=tif.pages[0].tags['ModelPixelScaleTag'].value
axis=np.arange(-4200,4201,60);xx,zz=np.meshgrid(axis,axis);lat=origin['lat']-zz/111132;lon=origin['lon']+xx/(111320*math.cos(math.radians(origin['lat'])));heights=map_coordinates(dem,[(tie[4]-lat)/scale[1],(lon-tie[3])/scale[0]],order=1,mode='nearest')-origin['elevation']-.5
project=lambda p:((p['lon']-origin['lon'])*111320*math.cos(math.radians(origin['lat'])),(origin['lat']-p['lat'])*111132)
def height(x,z):
 u=(x+4200)/60;v=(z+4200)/60;i=int(u);j=int(v);u-=i;v-=j
 if not(0<=i<140 and 0<=j<140):return None
 h00,h10,h01,h11=map(float,[heights[j,i],heights[j,i+1],heights[j+1,i],heights[j+1,i+1]])
 return h00+(h10-h00)*u+(h01-h00)*v if u+v<=1 else h11+(h01-h11)*(1-u)+(h10-h11)*(1-v)
vertices=[];faces=[];colors=[];records=[];forests=[];dropped=0
palette=[[188,181,164],[179,167,153],[195,185,176],[171,168,158],[186,169,151]]
def tri(points,color):
 idx=len(vertices);vertices.extend(points);faces.append([idx,idx+1,idx+2]);colors.extend([color+[255]]*3)
for e in d['elements']:
 pts=[project(p) for p in e.get('geometry',[])];tags=e.get('tags',{});
 if len(pts)<4:continue
 poly=Polygon(pts)
 if not poly.is_valid or poly.area<3:continue
 x,z=poly.centroid.x,poly.centroid.y;y=height(x,z)
 if y is None or math.hypot(x,z)>3950 or y+origin['elevation']<1:dropped+=1;continue
 if 'building' not in tags:
  if tags.get('natural')=='wood' or tags.get('landuse')=='forest' or tags.get('leisure')=='park':forests.append((e['id'],poly))
  continue
 try:h=float(tags.get('height',str(float(tags.get('building:levels',3))*3.0)).replace(' m',''))
 except ValueError:h=9
 h=max(3,min(70,h));seed=e['id']%997;ring=pts[:-1] if pts[0]==pts[-1] else pts
 base=min(height(a,b) if height(a,b) is not None else y for a,b in ring)-.7;top=max(height(a,b) if height(a,b) is not None else y for a,b in ring)+h;color=palette[seed%len(palette)]
 for i,p in enumerate(ring):
  q=ring[(i+1)%len(ring)];a=[p[0],base,p[1]];b=[q[0],base,q[1]];c=[p[0],top,p[1]];v=[q[0],top,q[1]];tri([a,c,b],color);tri([b,c,v],color)
 pitched=tags.get('roof:shape') not in ['flat','terrace'] and seed%4==0;roof=[x,top+(1.1 if pitched else 0),z];roofcolor=[112,82,65] if pitched else [151,142,124]
 # Concave roofs triangulated from the mapped polygon; pitched proxy uses a shallow centre fan.
 if pitched:
  for i,p in enumerate(ring):
   q=ring[(i+1)%len(ring)];tri([[p[0],top,p[1]],roof,[q[0],top,q[1]]],roofcolor)
 else:
  from shapely.ops import triangulate
  for t in triangulate(poly):
   if poly.covers(t.representative_point()):
    p=list(t.exterior.coords)[:3];tri([[a,top,b] for a,b in reversed(p)],roofcolor)
 records.append({'osmWay':e['id'],'heightM':h,'heightSource':'height' if 'height'in tags else 'building:levels' if 'building:levels'in tags else 'inferred 3 storeys','roof':'mapped or inferred shallow roof proxy'})
mesh=trimesh.Trimesh(np.array(vertices),np.array(faces),vertex_colors=np.array(colors,dtype=np.uint8),process=False);scene=trimesh.Scene();scene.add_geometry(mesh,node_name='OSM-footprints-inferred-height-silhouettes');scene.export(out/'opposite-shore.glb')
trees=[]
for oid,poly in forests:
 minx,minz,maxx,maxz=poly.bounds
 for x in np.arange(minx,maxx,26):
  for z in np.arange(minz,maxz,26):
   px=x+math.sin(x*12+z)*6;pz=z+math.cos(z*13+x)*6
   if not poly.contains(Point(px,pz)):continue
   h=height(px,pz)
   if h is not None and math.hypot(px,pz)<3950:trees.append([round(px,2),round(h,2),round(pz,2)])
(out/'distant-woodland.json').write_text(json.dumps({'source':'OSM mapped park/forest/wood polygons; canopy positions and dimensions inferred, visual only','points':trees}))
(out/'opposite-shore-metadata.json').write_text(json.dumps({'buildings':len(records),'triangles':len(faces),'woodlandCanopies':len(trees),'excluded':dropped,'source':json.loads((r/'scenery-source.json').read_text()),'limitations':'Mapped footprint outlines. Heights/roofs/colours inferred unless tagged. Anchored to existing 60 m DSM visual surface. Not an accurate digital twin. No collision geometry.','records':records},indent=2))
print(len(records),'mapped buildings,',len(faces),'triangles,',len(trees),'forest/park canopies')
