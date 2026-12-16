from pathlib import Path
from PIL import Image, ImageDraw
root=Path(__file__).resolve().parent/'publication17'
files=sorted((root/'video-review').glob('frame-*.png'))
for page in range((len(files)+19)//20):
 chunk=files[page*20:(page+1)*20];out=Image.new('RGB',(1920,290*((len(chunk)+3)//4)),'#14191e');d=ImageDraw.Draw(out)
 for i,p in enumerate(chunk):
  im=Image.open(p);im.thumbnail((480,270));x=i%4*480;y=i//4*290;out.paste(im,(x,y+20));d.text((x+4,y+4),f'{p.name} — approx {(page*20+i)*5}s',fill='white')
 out.save(root/f'video-review-{page+1}.jpg',quality=92)
print(len(files),'sampled frames')
