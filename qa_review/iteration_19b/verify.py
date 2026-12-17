"""Verify comparisons, clips and QA after offline encoding. Read only the current checked-in publication."""
from pathlib import Path
import re,sys,hashlib,json,subprocess
from html.parser import HTMLParser
import cv2
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'.tools'))
import imageio_ffmpeg
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads((root/p).read_text())
class Links(HTMLParser):
 def handle_starttag(self,tag,attrs):
  for key,value in attrs:
   if key in ('href','src') and not value.startswith('#'):assert (root/value).is_file(),value
Links().feed((root/'comparison.html').read_text(encoding='utf8'))
report=read('showcase/walking-recorded.json')
assert report['pass'] and len(report['rotations'])==2
assert report['audio']['cafeSounds'] and report['audio']['birdCalls'] and all(report['audio']['steps'].values())
assert report['volume'][0][0]==report['volume'][1][1]==0
assert all(abs(abs(r['final']-r['initial'])-6.283185)<.01 for r in report['rotations'])
for key,value in read('final-provenance.json').items():assert sha(root/key)==value,key
assert read('after.json')['pass'] and read('preset-check.json')['pass']
assert not read('benchmark/report.json')['errors']
assert all(x[1] and x[2]==x[3] for x in read('metrics.json')['parity'])
assert all(line.endswith(' 0') for line in (root/'checks.log').read_text().splitlines())
assert len({x['sha256'] for x in read('geometry-proof.json')['geometry']})==1
verification={}
for title in ['walk','rotation-1','rotation-2']:
 f=root/'showcase'/(title+'.mp4')
 cap=cv2.VideoCapture(str(f));fps=cap.get(cv2.CAP_PROP_FPS);n=cap.get(cv2.CAP_PROP_FRAME_COUNT)
 for i in [0,n//2,n-2]:
  cap.set(cv2.CAP_PROP_POS_FRAMES,i)
  ok,frame=cap.read();assert ok and frame.shape[:2]==(1440,2560) and frame.std()>5
 cap.release()
 output=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-i',str(f),'-map','0:a','-af','volumedetect','-f','null','-'],capture_output=True,check=True).stderr.decode()
 peak=float(re.search(r'max_volume: ([-\d.]+)',output)[1]);assert -75<peak<0
 verification[title]={'duration':n/fps,'peakDB':peak,'sha256':sha(f),'bytes':f.stat().st_size}
verification['manifest']=sha(root/'../../frontend/public/campus/production/manifest.json')
print(verification)
(root/'verification.json').write_text(json.dumps(verification,indent=1))
