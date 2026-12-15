"""Derive distant visual context from the existing georeferenced DEM, never physics."""
import json, hashlib
from pathlib import Path
import numpy as np
import tifffile, trimesh
from scipy.ndimage import map_coordinates
campus=json.loads(Path('frontend/public/campus/campus.json').read_text())
origin=campus['origin'];file=Path('data/raw/dem/Copernicus_DSM_COG_10_N41_00_E029_00_DEM.tif')
with tifffile.TiffFile(file) as tif:
    dem=tif.pages[0].asarray();tie=tif.pages[0].tags['ModelTiepointTag'].value;scale=tif.pages[0].tags['ModelPixelScaleTag'].value
terrain=trimesh.load(Path('frontend/public/campus')/campus['terrain']['modelUrl'],force='scene')
bounds=terrain.bounds[:,[0,2]]
step=60;axis=np.arange(-4200,4201,step);xx,zz=np.meshgrid(axis,axis)
lat=origin['lat']-zz/111132;lon=origin['lon']+xx/(111320*np.cos(np.radians(origin['lat'])))
elevation=map_coordinates(dem,[(tie[4]-lat)/scale[1],(lon-tie[3])/scale[0]],order=1,mode='nearest')
positions=np.stack([xx,elevation-origin['elevation']-.5,zz],axis=-1).reshape(-1,3)
inside=(positions[:,0]>bounds[0,0])&(positions[:,0]<bounds[1,0])&(positions[:,2]>bounds[0,1])&(positions[:,2]<bounds[1,1]);positions[inside,1]-=15
faces=[];n=len(axis)
for y in range(n-1):
    for x in range(n-1):
        ids=[y*n+x,y*n+x+1,(y+1)*n+x,(y+1)*n+x+1]
        p=positions[ids][:,[0,2]]
        # Fully separate distant visuals from existing local terrain.
        if p[:,0].max()>bounds[0,0]+80 and p[:,0].min()<bounds[1,0]-80 and p[:,1].max()>bounds[0,1]+80 and p[:,1].min()<bounds[1,1]-80:continue
        faces.extend([[ids[0],ids[2],ids[1]],[ids[1],ids[2],ids[3]]])
height=elevation.reshape(-1)
urban=.5+.5*np.sin(xx.reshape(-1)*.034)*np.sin(zz.reshape(-1)*.028)
colours=np.stack([.065+.04*urban,.10+.035*urban,.055+.03*urban,np.ones(len(height))],axis=1)
faces=np.array(faces);water=(height[faces].mean(axis=1)<1)
scene=trimesh.Scene()
mesh=trimesh.Trimesh(positions,faces[~water],vertex_colors=(colours*255).astype('uint8'),process=False)
scene.add_geometry(mesh,node_name='distant-terrain')
sea=trimesh.Trimesh(positions,faces[water],process=False)
sea.visual=trimesh.visual.ColorVisuals(sea,vertex_colors=np.tile([71,121,134,255],(len(positions),1)))
scene.add_geometry(sea,node_name='Bosphorus-water')
out=Path('frontend/public/environment/nextgen');out.mkdir(parents=True,exist_ok=True)
scene.export(out/'bosphorus-context.glb')
city=[]
for row in range(1,n-1):
    for col in range(1,n-1):
        x,z=xx[row,col],zz[row,col];h=elevation[row,col]
        slope=max(abs(float(h-elevation[row-1,col])),abs(float(h-elevation[row,col-1])))/step
        if (x>1200 or x< -800) and np.hypot(x,z)<3900 and 8<h<220 and slope<.4:
            city.append([int(x),round(float(h-origin['elevation']),2),int(z)])
(out/'distant-urban-context.json').write_text(json.dumps(dict(status='Approximate visual urban mass on existing DEM land, not surveyed individual buildings; never physical/playable.',points=city)))
metadata=dict(source=str(file),sha256=hashlib.sha256(file.read_bytes()).hexdigest(),origin=origin,cellMetres=step,
              localTerrainBounds=bounds.tolist(),radiusMetres=4200,collision=False,
              attribution=json.loads(file.with_suffix('.meta.json').read_text())['attribution'],
              note='Distant DSM terrain and sea-level context; no surveyed individual distant buildings or synthetic campus colliders.')
(out/'bosphorus-context.json').write_text(json.dumps(metadata,indent=2))
print(metadata)
