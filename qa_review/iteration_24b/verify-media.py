"""Decode actual gameplay media, check its audio, and build review sheets from retained frames."""
import sys,json,subprocess,re
from pathlib import Path
from PIL import Image,ImageDraw
sys.path.insert(0,str(Path('qa_review/iteration_19b/.tools').resolve()))
import imageio_ffmpeg
ff=imageio_ffmpeg.get_ffmpeg_exe();root=Path('qa_review/iteration_24b');report=[]
for phase in ['video-day-final','video-night-final','video-sunset-final']:
 p=root/phase;r=json.loads((p/'walking-recorded.json').read_text());e=json.loads((p/'encoding.json').read_text());frames=json.loads((p/'walking-recorded/media-frames.json').read_text())
 check=subprocess.run([ff,'-hide_banner','-i',str(p/'walk.mp4'),'-af','volumedetect','-f','null','-'],capture_output=True,text=True)
 (p/'decode-check.log').write_text(check.stderr)
 mean=re.search(r'mean_volume: ([\-\w.]+) dB',check.stderr);peak=re.search(r'max_volume: ([\-\w.]+) dB',check.stderr)
 row=dict(phase=phase,decodeExit=check.returncode,meanDb=mean[1] if mean else None,maxDb=peak[1] if peak else None,bytes=(p/'walk.mp4').stat().st_size,encoding=e,routePass=r['pass'],frames=r['media']['frames'],captureErrors=r['media']['errors'])
 row['pass']=check.returncode==0 and bool(mean) and mean[1]!='-inf' and r['pass'] and not row['captureErrors'];report.append(row)
 times=[e['duration']*i/19 for i in range(20)];times+= [(a+b/2)for a,b,_ in e['rotations']];times=sorted(set(round(t,2)for t in times));cols=4;sheet=Image.new('RGB',(1920,290*((len(times)+cols-1)//cols)));d=ImageDraw.Draw(sheet)
 for i,t in enumerate(times):
  f=min(frames,key=lambda f:abs(f['t']-r['audioStart']-t));im=Image.open(p/'walking-recorded/raw-frames'/f['file']).convert('RGB').resize((480,270));x=i%cols*480;y=i//cols*290;sheet.paste(im,(x,y));d.text((x+4,y+271),f'{phase} {t:.1f}s {f["file"]}',fill='white')
 sheet.save(p/'video-review.jpg',quality=91)
(root/'media-verification.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2));assert all(r['pass']for r in report)
