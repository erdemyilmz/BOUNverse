"""Encode retained CDP frames by timestamp, and mux the captured Web Audio master.
Run after route timing. No interpolation, synthetic camera or substituted soundtrack."""
import sys,json,subprocess,math
from pathlib import Path
sys.path.insert(0,'../iteration_19b/.tools')
import imageio_ffmpeg
ff=imageio_ffmpeg.get_ffmpeg_exe()
folder=Path(sys.argv[1] if len(sys.argv)>1 else 'final')
out=folder/'walking-recorded'
report=json.loads((folder/'walking-recorded.json').read_text())
frames=json.loads((out/'media-frames.json').read_text())
start=report['audioStart'];duration=frames[-1]['t']-start
assert 0<duration<600 and abs(start-frames[0]['t'])<3
fps=15
process=subprocess.Popen([ff,'-hide_banner','-loglevel','error','-n','-f','image2pipe','-framerate',str(fps),'-vcodec','mjpeg','-i','pipe:0','-i',str(out/'mix.webm'),'-map','0:v','-map','1:a','-c:v','libx264','-threads','6','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-b:a','144k','-movflags','+faststart',str(folder/'walk.mp4')],stdin=subprocess.PIPE)
index=0;distinct=set()
for n in range(math.ceil(duration*fps)):
 while index+1<len(frames) and frames[index+1]['t']<=start+n/fps:index+=1
 distinct.add(index)
 process.stdin.write((out/'raw-frames'/frames[index]['file']).read_bytes())
process.stdin.close();assert process.wait()==0
ledger={'duration':duration,'encodedFps':fps,'captured':len(frames),'distinctUsed':len(distinct),'distinctPerSecond':len(distinct)/duration,'firstFrameOffset':frames[0]['t']-start,'rotations':[]}
for i,r in enumerate(report['rotations']):
 t=r['start']/1000-start;length=(r['end']-r['start'])/1000
 ledger['rotations'].append([t,length,r['final']-r['initial']])
 subprocess.run([ff,'-v','error','-n','-ss',str(t-.25),'-i',str(folder/'walk.mp4'),'-t',str(length+.6),'-c:v','libx264','-preset','veryfast','-crf','18','-threads','6','-c:a','aac','-movflags','+faststart',str(folder/('rotation-'+str(i+1)+'.mp4'))],check=True)
print(ledger)
(folder/'encoding.json').write_text(json.dumps(ledger,indent=2))
