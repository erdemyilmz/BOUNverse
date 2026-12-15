# Local Gaussian-splat reconstruction (zero API cost)

This trains photographic splats on the local GPU with [Brush](https://github.com/ArthurBrussee/brush) (Apache-2.0).
The splats are trained directly in the pilot's georeferenced W frame, so they drop into the campus with the
same transform as the Atlas candidates. Results and comparisons: `data/processed/LOCAL_RECONSTRUCTION_PILOT.md`.

## One-time setup (everything stays in the project folder)

1. Download Brush into `data/local_reconstruction/tools/brush_v0.3.0/`. Get the Windows release from
   GitHub (`gh release download v0.3.0 -R ArthurBrussee/brush -p "brush-app-x86_64-pc-windows-msvc.zip*"`),
   check its SHA-256 and unzip it.
2. Create the mask venv. It is CPU only and uses about 0.9 GB:

   ```
   py -3.11 -m venv data/local_reconstruction/tools/venv_masks
   data/local_reconstruction/tools/venv_masks/Scripts/python -m pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision
   data/local_reconstruction/tools/venv_masks/Scripts/python -m pip install opencv-python-headless numpy
   ```

## Prerequisites for a zone

- A COLMAP calibration of the video segment, in `data/reconstructions/<group>/dense`, using the existing pipeline.
- A GIS control fit (`atlas_refined/control.py`, `alignment/control_points.json`) and a frame selection with
  held-out windows (`atlas_refined/select.py`), plus sky masks and depth maps (`atlas_refined/masks.py` and `depth.py`).
- **The 13 held-out frames must never be trained on.** `dataset.py` drops them, and it also drops any extra frame
  within one window of them.

`geometry.py` and `select.py` are currently bound to the pilot group `seg_TMsyf4WBJ9Q_385-500s`. For a new zone,
point `GROUP` at the new segment, or generalise these two files.

## Run

```
bash pipeline/local_reconstruction/reconstruct.sh NAME      # about 75 min on an RTX 4080 Laptop
cd pipeline && .venv/Scripts/python -m local_reconstruction.sheets OUT.jpg heldout NAME atlas_hybrid_v2
.venv/Scripts/python -m local_reconstruction.package         # publishes to frontend/public/campus/local_pilot/
```

The script runs these steps:

1. `dataset` (masked)
2. `person_masks` (CPU)
3. A 15k static model with sky and people ignored
4. `plates` (clean plates)
5. `dataset --alpha-sky --plate-dir`
6. A 30k final model
7. `floaters`
8. `evaluate` (held-out PSNR/SSIM, close-ups, sideways 0/3/8/15 m, turns, floaters, GIS wall and ground alignment)

## Settings that mattered

| Setting | Effect |
|---|---|
| Transparent sky (RGBA input) | +0.8 dB and no sky haze. |
| Clean plates for people and vehicles | Removes ghosts. A Brush image cannot have both an alpha target and an ignore mask, so the plates are pasted into the images instead. |
| All calibrated frames outside the held-out windows | +0.6 dB over the 144 frames. |
| 30k steps | Sharper than 10–15k. 15k is enough for experiments. |
| `--sh-degree 1` or `--max-splats 1500000` | About half the size and memory, −0.15 to −0.3 dB. |
| `floaters.py` | Use it instead of `atlas_refined/clean.py`, which costs about 1 dB on Brush output. |

Disk: a 30k PLY is 0.65–0.8 GB. `train.sh` converts it to SPZ and deletes the PLY. Evaluation stages each SPZ
temporarily in `frontend/public/campus/atlas_pilot/work/local_*.spz`; delete those copies afterwards.

## Adding footage from other videos (multi-view, Step 13A)

Frames from other videos go into the *same* calibrated COLMAP model, with the pilot poses held fixed. The
georeference therefore carries over unchanged. Report: `data/processed/LOCAL_MULTIVIEW_RECONSTRUCTION.md`.

1. **Extract a segment** (no re-encoding of the source; 2–3 fps is enough):
   ```
   ffmpeg -ss <start> -i data/videos/<id>.mp4 -t <dur> -vf fps=3 -q:v 2 data/local_reconstruction/extra/frames/<DIR>/<DIR>_%04d.jpg
   ```
2. **Mask people and vehicles** (CPU, resumable):
   ```
   data/local_reconstruction/tools/venv_masks/Scripts/python.exe pipeline/local_reconstruction/person_masks.py \
       data/local_reconstruction/extra/frames/<DIR> data/local_reconstruction/extra/masks_transient/<DIR>
   ```
3. **Register.** `python -m local_reconstruction.register_extra <REG> DIR1,DIR2 extend`
   - `extend` runs the incremental mapper from the calibrated model with `--Mapper.fix_existing_frames 1`.
   - `register` only places frames that see pilot points.
   - It works on a copy of the pilot database, so the original is never written.
   - Check `registration_extend.json`, then run `python -m local_reconstruction.extra_cams <REG>` for per-frame position, heading and error.
   - A segment that does not chain in has no feature path to the pilot. Do not force it: use control points or new footage.
4. **Map coverage.** `python -m local_reconstruction.coverage <REG>` writes `coverage/coverage.json` and `coverage_map.png`, showing which facades are seen from which direction and by which video.
5. **Build the dataset.** `python -m local_reconstruction.extra_dataset <NAME> <BASE_DATASET> <REG> --normalise <reference.spz> [--plates <masked_model.spz>] [--novel-deg 30] [--no-veg]`
   - It undistorts to pinhole and masks people, sky, snow, glare and (by default) green vegetation.
   - It applies one exposure gain per video.
   - It writes independent validation frames to `extra/validation/<NAME>/`; those frames are never used for training, plates or colour fits.
   - Base images are hard-linked.
6. **Train, carve and evaluate:**
   ```
   train.sh <NAME> <EXP> 30000
   floaters IN OUT --reg=<REG>
   evaluate LABEL=OUT
   ```
   `evaluate` includes `extraval` and `route`.
7. **Publish.** `python -m local_reconstruction.package_mv` publishes a separate candidate (`frontend/public/campus/local_multiview/`) with direction-dependent `viewing_regions.json`.

`reconstruct.sh` runs the whole chain. Environment variables:

| Variable | Meaning |
|---|---|
| `FRAMES` | `train` or `train+dense` |
| `STATIC_STEPS`, `FINAL_STEPS` | training steps for the static and final models |
| `EXTRA_REG` | registration name; adds the multi-view stage |
| `EVAL` | evaluation sets to run |

Validation run on the small set:

```
FRAMES=train STATIC_STEPS=2000 FINAL_STEPS=3000 EXTRA_REG=km_hw EVAL=heldout,extraval bash reconstruct.sh rs_small
```

Lessons from the 15k ablations:

- A per-video colour gain helps a lot on oblique and reverse views.
- More splats do not help.
- Low-resolution forward views of surfaces the pilot already sees cost about 0.3 dB there. `--novel-deg 30` avoids that, but gives up the lateral gain.
- Seasonal vegetation must be masked, or summer ivy appears on spring facades.

**Storage.** `reconstruct.sh` checks free disk before it starts and deletes the `_raw` and `_tm` datasets as soon as they are used. `train.sh` deletes the PLY after converting it to SPZ. The COLMAP database of a registration (about 1 GB) is the largest intermediate. Keep it only while you plan to add more footage.
