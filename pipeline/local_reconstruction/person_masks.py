"""Transient-object masks (people, bicycles, cars, dogs...) for the training frames, computed locally on the CPU
with torchvision's Mask R-CNN (BSD-3 code; COCO-trained weights). Runs in the isolated venv
data/local_reconstruction/tools/venv_masks (torch CPU), not the pipeline venv.
Output: data/local_reconstruction/masks_transient/<stem>.png, 255 = keep, 0 = ignore (dilated by 9 px).
usage: venv_masks/Scripts/python.exe person_masks.py FRAMES_DIR OUT_DIR"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
import torchvision

TRANSIENT = {1: "person", 2: "bicycle", 3: "car", 4: "motorcycle", 6: "bus", 8: "truck", 16: "bird", 17: "cat", 18: "dog",
             25: "umbrella", 27: "backpack", 31: "handbag"}

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
torch.set_num_threads(8)
model = torchvision.models.detection.maskrcnn_resnet50_fpn_v2(weights="DEFAULT").eval()

rep = json.loads((out / "report.json").read_text()) if (out / "report.json").exists() else {}
for f in sorted(list(src.glob("*.png")) + list(src.glob("*.jpg"))):
    if (out / (f.stem + ".png")).exists() and f.stem in rep:
        continue
    im = cv2.imread(str(f))[..., ::-1].copy()
    with torch.no_grad():
        r = model([torch.from_numpy(im).permute(2, 0, 1).float() / 255])[0]
    keep = np.full(im.shape[:2], 255, np.uint8)
    found = []
    for lab, sc, m in zip(r["labels"].tolist(), r["scores"].tolist(), r["masks"]):
        if lab in TRANSIENT and sc > 0.5:
            mm = (m[0].numpy() > 0.4).astype(np.uint8)
            keep[cv2.dilate(mm, np.ones((19, 19), np.uint8)) > 0] = 0
            found.append([TRANSIENT[lab], round(sc, 3)])
    cv2.imwrite(str(out / (f.stem + ".png")), keep)
    rep[f.stem] = {"objects": found, "ignored_share": round(float((keep == 0).mean()), 4)}
    print(f.stem, found, flush=True)
(out / "report.json").write_text(json.dumps(rep, indent=1))
