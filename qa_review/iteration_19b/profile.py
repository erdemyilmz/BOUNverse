import json,struct,numpy as np
b=open("frontend/public/campus/production/ground/v18/guney_ground_lod0.glb","rb").read()
l=struct.unpack_from("<I",b,12)[0];j=json.loads(b[20:20+l])
def get(i):
 a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];return np.frombuffer(b,offset=28+l+v.get('byteOffset',0)+a.get('byteOffset',0),count=a['count']*(3 if a['type']=='VEC3' else 1),dtype={5126:'f',5123:'H',5125:'I'}[a['componentType']])
def faces(m):
 p=m['primitives'][0];v=get(p['attributes']['POSITION']).reshape(-1,3);return v[get(p['indices']).reshape(-1,3,3)] if False else v[get(p['indices']).reshape(-1,3)] if 'indices' in p else v.reshape(-1,3,3)
for m in j['meshes']:
 if '_detail' in m['name'] or not ('ground' in m['name'] or '162852684' in m['name']):continue
 f=faces(m).reshape(-1,3); x,y,z=f.T;u=(x-186.727)*.76+(z-68.592)*.65;v=(x-186.727)*.65-(z-68.592)*.76
 a=np.unique(np.round(np.stack([u,v,y],1)[(u>2)&(u<17)&(v>1.16)&(v<1.36)],2),axis=0)
 print(m['name'],len(a),a[::max(1,len(a)//10)])
