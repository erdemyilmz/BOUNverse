# Read-only source adapter: writes only frontend/public/infrastructure and QA evidence.
import json, hashlib, sys
from pathlib import Path
from shapely.geometry import LineString, Polygon
live='--archive' not in sys.argv
src=Path('data/processed') if live else Path('qa_review/iteration_07/inputs')
campus=Path('frontend/public/campus') if live else src/'campus'
c=json.loads((campus/'campus.json').read_text());s=json.loads((src/'scene.json').read_text());t=json.loads((src/'topo_features.geojson').read_text());r=json.loads((src/'terrain_refinement_report.json').read_text());reg=json.loads(Path('frontend/src/reconstructions/hamlin-washburn-region.json').read_text())
features={f['properties'].get('id'):f['properties'] for f in t['features'] if f['properties'].get('id')};boundary=Polygon(s['boundary']['xz']);areas=[];connections=[];deferred=[]
for a in s['areas']:
 if a['class'] not in ('paved','pitch') or not any(-60<x<280 and -80<z<185 for x,z in a['exterior']):continue
 f=features.get(a['id'],{});unknown=f.get('status')=='unresolved'
 areas.append(dict(id=a['id'],kind='court' if a['class']=='pitch' else 'courtyard',polygon=a['exterior'],holes=a['holes'],material='court' if a['class']=='pitch' else 'stone',**({'levelY':f['level_y']} if f.get('applied') else {}),**({'sport':'basketball'} if a['id']=='osm-way-162852693' else {}),enabled=not unknown,status=f.get('status','mapped'),source=a['osm'],evidence=f.get('evidence','Mapped paved surface; draped on the supplied refined terrain, not assumed level.')))
 if unknown:deferred.append(dict(id=a['id'],reason=f.get('reason')))
assets={a['id'] for a in c['assets']}
for p in c['paths']:
 if p['type']=='steps' and 'stairs-'+p['id'] in assets:
  f=features.get(p['id'],{});connections.append(dict(id='stair-'+p['id'],kind='staircase',sourcePathId=p['id'],assetId='stairs-'+p['id'],points=p['points'],width=p['width'],stepCount=f.get('step_count') or f.get('estimated_steps') or max(2,round(abs(p['points'][-1][1]-p['points'][0][1])/.16)),material='stone',collisionMode='ramp',status='estimated',source=p['id'],evidence='Existing mapped staircase and published step GLB; smooth independent collision. Landing positions remain unknown.'))
 # Only mapped pedestrian routes around the capture, never all photographic ground.
 if p['type'] in ('footway','path') and any(170<x<253 and 55<z<116 for x,y,z in p['points']):
  if p['id']=='osm-way-746783188':deferred.append(dict(id=p['id'],reason='Mapped footway drops about 12 m in 11 m; refined DEM is unresolved. Need verified stair/landing or ramp elevations before enabling a new walk surface.'));continue
  pts=[]
  for point in p['points']:
   x,y,z=point
   if 160<x<260 and 48<z<132:pts.append(point)
   elif len(pts)>1:break
  if len(pts)<2:continue
  steep=any(abs(b[1]-a[1])>0.78*((b[0]-a[0])**2+(b[2]-a[2])**2)**.5 for a,b in zip(pts,pts[1:]))
  if steep:deferred.append(dict(id=p['id'],reason='Profile exceeds verified walkable grade; needs refined connection elevations.'));continue
  connections.append(dict(id='walk-'+p['id'],kind='walkway',sourcePathId=p['id'],points=pts,width=p['width'],visible=False,material='stone',status='inferred',source=p['id'],evidence='Mapped real pedestrian path and exported profile; physical support under its existing visual ribbon.'))
points=[[p[0],p[1]-reg['ground']['cameraHeight'],p[2]] for p in reg['validViews']['path']]
connections.append(dict(id='recorded-passage',kind='walkway',points=points,width=1.8,material='cobblestone',priority=100,status='estimated',source='Accepted Atlas camera walk + camera height in georef.json',evidence='Continuous real camera walk through the passage, including two stair descents and the cafe approach. Width is a conservative runtime support envelope, not a surveyed path width.'))
for f in t['features']:
 p=f['properties']
 if p['kind'] in ('wall','level_change','elevator'):deferred.append(dict(id=p.get('id',p.get('osm')),kind=p['kind'],reason=p.get('evidence'),status=p['status']))
for f in t['features']:
 p=f['properties']
 if p['kind']=='video_observation' and 'railing' in p.get('observation',''):deferred.append(dict(id='rail-video-'+str(p['t_s']),reason='Railing existence observed, but no aligned line, height or openings supplied.'))
out=dict(version=1,binding=dict(origin=c['origin'],terrainUrl=c['terrain']['modelUrl'],terrainSha256=hashlib.sha256((campus/c['terrain']['modelUrl']).read_bytes()).hexdigest()),areas=areas,connections=connections,structures=[],playableBoundary=dict(polygon=s['boundary']['xz'],source=s['boundary']['osm']),deferred=deferred,provenance=dict(source='data/processed/topo_features.geojson + scene.json + accepted Atlas camera walk',note='Generated read-only; unknown dimensions are not invented.'))
Path('frontend/public/infrastructure/topography.json').write_text(json.dumps(out,indent=2),encoding='utf8')
if not live:Path('qa_review/iteration_07/inputs/adapter.json').write_text(json.dumps(out,indent=2),encoding='utf8')
print('Prepared',len(areas),'areas,',len(connections),'walk/step supports;',len(deferred),'explicit deferred records;','current sources' if live else 'archived QA sources')
