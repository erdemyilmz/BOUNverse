from PIL import Image
from pathlib import Path
root=Path('qa_review/iteration_06');(root/'inspection'/'after').mkdir(exist_ok=True)
for p in (root/'after').glob('*.png'):
 im=Image.open(p);im.thumbnail((1280,720));im.convert('RGB').save(root/'inspection'/'after'/p.name.replace('.png','.jpg'),quality=90)
