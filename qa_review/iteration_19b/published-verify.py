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
Links().feed((root/'published.html').read_text(encoding='utf8'))
report=read('published/walking-recorded.json')
assert report['pass'] and len(report['rotations'])==2
assert report['audio']['cafeSounds'] and report['audio']['birdCalls'] and all(report['audio']['steps'].values())
assert report['volume'][0][0]==report['volume'][1][1]==0
assert all(abs(abs(r['final']-r['initial'])-6.283185)<.01 for r in report['rotations'])
assert sha(root/'../../frontend/public/campus/production/manifest.json')=='0b27722c7e5f0a58ad4d5cc8d5365d3aa667b5567394240970fba05200675df8'
assert read('shared-details.json')['pass'] and read('live/preset-check.json')['pass']
benchmark=read('shared/report.json')
assert not benchmark['errors'] and len(benchmark['shots'])==20
for run in benchmark['runs']:
 prod=run['s']['environment']['production']
 assert prod['ground']['ready'] and prod['setts']['loaded']
 assert not prod['loading']['compressionFallbacks']
 assert not any(a.get('error') for a in prod['library']['assets'])
assert len(read('binding-proof.json'))==126
assert all(r['unchanged'] for r in read('published-physical-parity.json'))
assert read('published-metrics.json')['interactive']['pass']
assert not report['media']['errors'] and not report['audio']['failed']
assert report['audio']['clips']==19
assert len(read('published-metrics.json')['parity'])==7
assert set((root/'checks19.log').read_text(encoding='utf-8-sig').splitlines())=={key+' 0' for key in ['interactive','recorded','unit','live-presets','live-geometry-proof','encode','browser','campus','splats']}
assert all(x[1] and x[2]==x[3] for x in read('published-metrics.json')['parity'])
assert all(line.endswith(' 0') for line in (root/'checks19.log').read_text(encoding='utf-8-sig').splitlines())
assert len({x['sha256'] for x in read('live/geometry-proof.json')['geometry']})==1
verification={}
for title in ['walk','rotation-1','rotation-2']:
 f=root/'published'/(title+'.mp4')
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
(root/'published-verification.json').write_text(json.dumps(verification,indent=1))
