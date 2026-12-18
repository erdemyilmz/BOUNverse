import json,struct,sys
def stat(p):
    b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n])
    bv=j.get('bufferViews',[]); img=sum(bv[i['bufferView']]['byteLength'] for i in j.get('images',[]) if 'bufferView' in i)
    mimes={}
    for i in j.get('images',[]): mimes[i.get('mimeType')]=mimes.get(i.get('mimeType'),0)+1
    return len(b), img, mimes
for p in sys.argv[1:]:
    t,i,m=stat(p); print(f'{t/1e6:7.2f} MB  images {i/1e6:7.2f}  geometry {(t-i)/1e6:6.2f}  {m}  {p[-60:]}')
