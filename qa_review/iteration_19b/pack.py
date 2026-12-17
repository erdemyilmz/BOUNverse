"""Renderer derivatives only. Run from iteration_19b with imageio-ffmpeg installed."""
from pathlib import Path
import sys,hashlib,subprocess,zipfile,json,gzip,shutil
sys.path.insert(0,'.tools')
import imageio_ffmpeg
ff=imageio_ffmpeg.get_ffmpeg_exe()
base=Path('../../frontend/public/environment')
src=Path('../../experiments/nextgen/work/v19/lawn')
out=base/'lawn19'
out.mkdir(exist_ok=True)
files={}
def record(path):
 files[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
def convert(path,*options):
 record(path)
 return subprocess.check_output([ff,'-v','error','-y','-i',str(path),*options])
shutil.copyfile(src/'lawn.json',out/'lawn.json')
record(src/'lawn.json')
for i,key in enumerate(['base','dry','lush','thin','soil']):
 for suffix in ['albedo','normal','orh']:
  p=src/'layers'/f'{key}_{suffix}.jpg'
  convert(p,'-vf','scale=512:512:flags=lanczos','-q:v','3',str(out/p.name))
control=b''.join(convert(src/f'control_{key}.png','-vf','scale=512:512:flags=area','-pix_fmt','rgba','-f','rawvideo','-') for key in 'ab')
(out/'controls.gz').write_bytes(gzip.compress(control,mtime=0))
audio=base/'audio'
record(Path('steps.7z'))
for p in Path('Fantozzi-footsteps/ogg').glob('*.ogg'):
 record(p)
 shutil.copyfile(p,audio/p.name)
record(Path('accessory.zip'))
with zipfile.ZipFile('accessory.zip') as z:
 for i in range(1,4):
  p=Path(z.extract(f'sfx/wood-bowl-drop-metal-spoon-0{i}.wav'))
  convert(p,'-af','loudnorm=I=-20:TP=-3:LRA=7','-ac','1','-ar','32000','-c:a','libvorbis',str(audio/f'cafe{i}.ogg'))
for name,source,filters in [('birds','birds','highpass=f=1750'),('city','city','highpass=f=65,lowpass=f=750,lowpass=f=740')]:
 convert(Path(source+('.mp3' if source=='city' else '.wav')),'-t','28' if source!='wind' else '21','-af',filters+',loudnorm=I=-21:TP=-4:LRA=6','-ar','32000','-ac','1','-c:a','libvorbis','-q:a','4',str(audio/f'{name}.ogg'))
convert(Path('leaves.mp3'),'-ss','2','-t','30','-af','highpass=f=90,lowpass=f=8400,loudnorm=I=-22:TP=-4:LRA=6','-ar','32000','-ac','1','-c:a','libvorbis','-q:a','4',str(audio/'wind.ogg'))
convert(Path('grass.mp3'),'-ar','32000','-ac','1','-c:a','libvorbis',str(audio/'grass.ogg'))
for folder in [audio,out]:
 for p in folder.iterdir():record(p)
Path('provenance.json').write_text(json.dumps(files,indent=2))
