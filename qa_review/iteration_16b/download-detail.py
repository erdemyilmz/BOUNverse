import json,hashlib,urllib.request
from pathlib import Path
root=Path(__file__).parent
header={'User-Agent':'BOUNverse-environment-audit/1.0'}
def get(url):return urllib.request.urlopen(urllib.request.Request(url,headers=header),timeout=90).read()
ledger=[]
for name in ['wood_table_001','brown_mud_03']:
    data=json.loads((root/(name+'-files.json')).read_text())
    folder=Path('frontend/public/environment/nextgen/materials')/name;folder.mkdir(parents=True,exist_ok=True)
    for role,key in [('color','Diffuse'),('normal','nor_gl'),('arm','arm')]:
        m=data[key]['1k']['jpg'];b=get(m['url']);assert hashlib.md5(b).hexdigest()==m['md5'];path=folder/(role+'.jpg');path.write_bytes(b)
        ledger.append(dict(file=str(path),url=m['url'],sha256=hashlib.sha256(b).hexdigest(),license='CC0-1.0'))
name='searsia_lucida';data=json.loads(get('https://api.polyhaven.com/files/'+name));(root/(name+'-files.json')).write_text(json.dumps(data))
m=data['gltf']['1k']['gltf'];folder=root/'source-assets'/name;folder.mkdir(parents=True,exist_ok=True)
for rel,item in [(name+'.gltf',m),*m['include'].items()]:
    b=get(item['url']);assert hashlib.md5(b).hexdigest()==item['md5'];p=folder/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    ledger.append(dict(file=str(p),url=item['url'],sha256=hashlib.sha256(b).hexdigest(),license='CC0-1.0'))
(root/'detail-download-ledger.json').write_text(json.dumps(ledger,indent=2))
print('Verified material and dense shrub sources downloaded')
