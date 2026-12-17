from pathlib import Path
import cv2,json,hashlib,subprocess,sys,re,math
from html.parser import HTMLParser
from urllib.parse import urlparse
q=Path(__file__).resolve().parent
sys.path.insert(0,str(q/'../iteration_19b/.tools'))
import imageio_ffmpeg
def load(file):return json.loads((q/file).read_text(encoding='utf-8-sig'))
def sha(file):
 with open(file,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
class Gallery(HTMLParser):
 def handle_starttag(self,tag,attrs):
  for a,v in attrs:
   if a not in ('href','src','poster') or v.startswith(('#','http')):continue
   p=Path(urlparse(v).path.lstrip('/')) if v.startswith('file:') else q/v
   assert p.is_file(),v
   if a in ('poster','src') and p.suffix in ['.jpg','.png']:
    img=cv2.imread(str(p),0)
    assert img is not None and img.std()>5,v
def shots(phase):
 r=load(phase+'.json')
 assert not r['errors'] and not r['consoleErrors'] and not r['failures']
 return {a['name']:a['state'] for a in r['captures']}
def delta(a,b):return max(abs(x-y) for x,y in zip(a['position']+a['rotation']+[a['fov']],b['position']+b['rotation']+[b['fov']]))
a,b=shots('legacy'),shots('finish')
assert all(delta(a[k]['camera'],b[k]['camera'])<.00001 for k in ['photo','evening','default','day','detail','return'])
assert delta(b['photo']['camera'],b['evening']['camera'])<.00001
assert delta(shots('review')['square']['camera'],shots('final')['square']['camera'])<.00001
assert b['evening']['environment']['production']['lightmaps']['applied']==0
lm=shots('final')['baked']['environment']['production']['lightmaps']
assert not lm['pending'] and not lm['error'] and len(lm['excluded'])==1 and lm['excluded'][0].startswith('guney-ground:')
assert load('architecture-20A.json')['manifest']==sha(q/'../../frontend/public/campus/production/manifest.json')
assert sha(q/'support20.json')=='468ac21d858e52e2d2642588afbeb5680e9af78bace5c1f5a9de6d25bfb77924'
assert all(len(load(k+'/walking-interactive.json')['walks'])==2 and load(k+'/walking-interactive.json')['pass'] for k in ['hall20','south','square20'])
r=load('hall20/walking-recorded.json')
assert r['pass'] and not r['media']['errors'] and not r['audio']['failed']
assert len(r['rotations'])==2 and all(abs(abs(v['final']-v['initial'])-math.tau)<.01 for v in r['rotations'])
out={}
for key in ['walk','rotation-1','rotation-2']:
 p=q/'hall20'/(key+'.mp4')
 cap=cv2.VideoCapture(str(p));n=int(cap.get(cv2.CAP_PROP_FRAME_COUNT));fps=cap.get(cv2.CAP_PROP_FPS)
 for i in [0,n//2,n-2]:
  cap.set(cv2.CAP_PROP_POS_FRAMES,i)
  ok,frame=cap.read();assert ok and frame.shape[:2]==(1440,2560) and frame.std()>5
 cap.release()
 info=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-i',str(p),'-map','0:a','-af','volumedetect','-f','null','-'],capture_output=True,check=True).stderr.decode()
 peak=float(re.search(r'max_volume: ([-\d.]+)',info)[1]);assert -75<peak<0
 out[key]={'duration':n/fps,'peakDB':peak,'sha256':sha(p),'bytes':p.stat().st_size}
Gallery().feed((q/'index.html').read_text(encoding='utf8'))
print(out)
(q/'verification.json').write_text(json.dumps(out,indent=2))

