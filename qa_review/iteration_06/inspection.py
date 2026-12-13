from PIL import Image
from pathlib import Path
root=Path('qa_review/iteration_06');(root/'inspection').mkdir(exist_ok=True)
for name in ['03-guney-meydan-native-ground.png','05-anderson-hall-ground.png','07-hamlin-washburn-native-ground.png','13-northwest-hill-vegetation.png']:
 p=root/'presets'/('medium-'+name)
 if not p.exists():p=root/'preview'/name
 im=Image.open(p);im.thumbnail((1280,720));im.convert('RGB').save(root/'inspection'/name.replace('.png','.jpg'),quality=90)
