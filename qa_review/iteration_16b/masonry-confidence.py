from PIL import Image
import numpy as np,cv2,json
from pathlib import Path
root=Path('frontend/public/environment/nextgen/architecture');stats=[]
for name in ['BSC-018','BSC-021']:
    source=Path('experiments/nextgen/work/proj')/name
    rgb=np.asarray(Image.open(source/'albedo_delit.png').convert('RGB').resize((2048,2048))).astype(np.float32)/255
    coverage=np.asarray(Image.open(source/'coverage.png').convert('RGB').resize((2048,2048),Image.Resampling.NEAREST))
    observed=(coverage[:,:,2]<128)&((coverage[:,:,0]>0)|(coverage[:,:,1]>=32))
    macro=cv2.GaussianBlur(rgb,(0,0),2.5)
    luminance=macro@np.array([.2126,.7152,.0722],np.float32)
    # Large dark openings, photographed sky and inferred surfaces use clean PBR.
    # Fine mortar/weathering remains in the photographic sample, not erased.
    light=np.clip((luminance-.18)/.18,0,1)
    warm=np.clip((macro[:,:,0]-macro[:,:,2]+.025)/.045,0,1)
    confidence=cv2.GaussianBlur(observed.astype(np.float32)*light*warm,(0,0),1)
    Image.fromarray((confidence*255).astype('uint8')).save(root/(name+'-confidence.webp'),quality=95)
    stats.append(dict(id=name,meanConfidence=float(confidence.mean()),observedFraction=float(observed.mean()),note='Experimental masonry-only texture confidence, not geographic validation; rejects coarse dark/blue/inferred photographic content.'))
Path('qa_review/iteration_16b/masonry-confidence.json').write_text(json.dumps(stats,indent=2))
print(stats)
