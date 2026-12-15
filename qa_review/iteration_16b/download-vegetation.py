import concurrent.futures, hashlib, json, urllib.request
from pathlib import Path
root=Path(__file__).parent
folder=root/'source-assets'
def get(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'BOUNverse-environment-audit/1.0'}),timeout=90).read()
def download(task):
    path,metadata=task
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists() or hashlib.md5(path.read_bytes()).hexdigest()!=metadata['md5']:
        path.write_bytes(get(metadata['url']))
    data=path.read_bytes()
    assert hashlib.md5(data).hexdigest()==metadata['md5'],path
    return dict(file=str(path),url=metadata['url'],bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),license='CC0-1.0')
tasks=[]
for name in ['tree_small_02','shrub_02','grass_bermuda_01','pine_sapling_small']:
    metadata=json.loads((root/(name+'-files.json')).read_text())['gltf']['1k']['gltf']
    target=folder/name
    tasks.append((target/(name+'.gltf'),metadata))
    tasks.extend((target/path,item) for path,item in metadata['include'].items())
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    ledger=list(pool.map(download,tasks))
(root/'download-ledger.json').write_text(json.dumps(ledger,indent=2))
for name in ['tree_small_02','shrub_02','grass_bermuda_01','pine_sapling_small']:
    data=json.loads((folder/name/(name+'.gltf')).read_text())
    print(name,'meshes:',[(m.get('name'),sum(data['accessors'][p['indices']]['count']//3 for p in m['primitives'])) for m in data['meshes']])
