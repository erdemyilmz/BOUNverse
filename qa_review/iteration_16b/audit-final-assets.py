import json,hashlib,struct
from pathlib import Path
root=Path(__file__).parent
initial=json.loads((root/'source-preservation.json').read_text(encoding='utf8'))
preservation=[dict(file=x['file'],unchanged=hashlib.sha256(Path(x['file']).read_bytes()).hexdigest()==x['sha256']) for x in initial]
registry=json.loads(Path('frontend/public/environment/nextgen/mesh-zones.json').read_text(encoding='utf8'))
active=[]
plant_manifest=json.loads(Path('frontend/public/environment/nextgen/vegetation/manifest.json').read_text())
for record in plant_manifest:
    if record['id'] not in ['tree_small_02','pine_sapling_small']:continue
    active.append(dict(id=record['id'],url=record['url'],sha256=record['sha256'],tier=record['tier']))
for zone in registry['zones']:
    for level in zone['levels']:active.append(dict(id=zone['id'],url='/'+level['url'],sha256=level['sha256'],validated=zone['validated'],experimental=zone['experimental']))
for asset in active:
    file=Path('frontend/public'+asset['url']);data=file.read_bytes();asset['bytes']=len(data);asset['hashMatch']=hashlib.sha256(data).hexdigest()==asset['sha256'];asset['glbVersion']=struct.unpack('<I',data[4:8])[0]
    document=json.loads(data[20:20+struct.unpack('<I',data[12:16])[0]])
    asset['extensions']=document.get('extensionsUsed',[]);asset['triangles']=sum(document['accessors'][p['indices']]['count']//3 for mesh in document['meshes'] for p in mesh['primitives'])
    asset['imageTypes']=sorted({i.get('mimeType','external') for i in document.get('images',[])})
maps=[]
for name in ['stone_wall_02','wood_table_001','brown_mud_03']:
    metadata=json.loads((root/(name+'-files.json')).read_text())
    for role,key in [('color','Diffuse'),('normal','nor_gl'),('arm','arm')]:
        file=Path('frontend/public/environment/nextgen/materials')/name/(role+'.jpg');data=file.read_bytes();source=metadata[key]['1k']['jpg']
        maps.append(dict(file=str(file),source=source['url'],sourcePage='https://polyhaven.com/a/'+name,license='CC0-1.0',md5Match=hashlib.md5(data).hexdigest()==source['md5'],sha256=hashlib.sha256(data).hexdigest(),bytes=len(data)))
result=dict(originalPublicationsUnchanged=all(x['unchanged'] for x in preservation),sourceFiles=preservation,activeAssets=active,pbrSources=maps,
            allActiveHashesMatch=all(x['hashMatch'] for x in active),allPbrMd5Match=all(x['md5Match'] for x in maps),
            compression='Meshopt geometry and WebP transfer textures. No measured GPU compression or KTX2 payload claim.',
            evaluatedButNotRuntime=['shrub_02','searsia_lucida','grass_bermuda_01'])
(root/'asset-audit.json').write_text(json.dumps(result,indent=2),encoding='utf8')
assert result['originalPublicationsUnchanged'] and result['allActiveHashesMatch'] and result['allPbrMd5Match']
print('Original campus/NextGen publications unchanged; active GLB hashes and PBR source MD5 checks pass')
