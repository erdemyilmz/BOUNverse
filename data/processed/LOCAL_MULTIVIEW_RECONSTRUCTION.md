# Multi-view local reconstruction (Step 13A)

Date: 2026-12-14. Zero API cost: no paid requests, no credits, no cloud GPU. Everything ran on the RTX 4080 Laptop.

## Result in one paragraph

Two of the other campus videos could be registered into the calibrated campus frame:

- the summer walk kmAyQmmXuNQ (KM), 1454–1539 s;
- the winter walk HWS0S5J4CrM (HW), 1095–1139 s.

Pilot camera poses stayed fixed. Registration error was 0.45 px median.

With those frames added, the new local candidate **local_multiview** reconstructs the passage, the café-terrace stairs and the court end much better from new directions. On 13 independent photographs from those videos (never trained on), compared with the current local candidate:

| View type | Photos | Current local candidate | local_multiview | Gain |
|---|---|---|---|---|
| Oblique | 7 | 14.4 dB | 18.5 dB | +4.2 dB |
| Reverse | 1 | 15.3 dB | 18.1 dB | +2.8 dB |
| Forward-lateral (about 3 m off the walk) | 5 | 12.9 dB | 15.3 dB | +2.4 dB |

On the 13 pilot held-out photos it costs 0.12 dB (18.87 → 18.75 dB).

It is **not** a full fix for free movement:

- Reverse views on the lawn and from the basketball court still fall apart.
- The Atlas hybrid is still more coherent in the designed reverse views v03, v04 and turn-90.

The remaining blind spots are a footage limit. A ~4-minute targeted recording (§8) would close them.

Published as a separate experimental candidate. It replaces nothing.

- `frontend/public/campus/local_multiview/local_multiview_compact.spz`: 54.9 MB, SH 1.
- `frontend/public/campus/local_multiview/manifest.json` and `viewing_regions.json`.
- Full quality: `data/local_reconstruction/candidate_mv/local_multiview.spz`, 116.2 MB, SH 3.
- Same frame and transform as `local_pilot`: position `[168, -13, 75]`, no rotation or scale.

## 1. What the four videos cover

| Place | Footage, time | Season | Registered into campus frame? |
|---|---|---|---|
| Güney Meydan (lawn edge, walking east) | TM 385–452 s | spring | yes (pilot) |
| Güney Meydan from the middle of the lawn, looking all around | KM 1140–1454 s | summer | **no**, see §2 |
| Güney Meydan in snow | HW 620–810 s | winter, snow | not attempted: snow covers the ground and lawn |
| Hamlin–Washburn passage, walking towards the court | TM 448–500 s, KM 1454–1539 s | spring, summer | yes |
| Café terrace and passage stairs, many headings incl. reverse | HW 1080–1120 s | winter | yes (96 frames) |
| Basketball court end, looking back into the passage | HW 1132–1139 s | winter | yes |
| Basketball court from the stairs | KM 1530–1560 s | summer | yes up to 1539 s; later frames have too few features |
| Anderson Hall (BSC-050) | none identified | | no |
| Albert Long Hall (BSC-057) | possibly HW 760–790 s and KM lawn segment (unconfirmed) | | no |
| VVJPXdi_8Rc | 60 s, mostly interiors | | not useful |

Coverage map (facades by direction and video):

- `data/local_reconstruction/coverage/coverage_map.png`
- `data/local_reconstruction/coverage/coverage.json`

A facade edge counts as seen when all of these hold:

- its midpoint at about 3 m height is in the frame;
- it is within 60 m;
- the view is less than 75° from the facade normal;
- the sight line crosses no other footprint.

Facades seen by each video:

| Building | TM (spring) | KM (summer) | HW (winter) |
|---|---|---|---|
| Washburn Hall (BSC-018) | NW, SW | NW, SW | SE, SW |
| Hamlin Hall (BSC-021) | NE, NW | NE, NW | NE |
| Henrietta Washburn (BSC-041) | NW, SW | SW | SW |
| Dodge Hall (BSC-074) | SW | | |
| Rectorate (BSC-053) | NE | | |

The SE face of Washburn and the reverse look along the passage are new. They come only from the winter video.

## 2. Registration (`pipeline/local_reconstruction/register_extra.py`)

The pilot's `colmap.db` and model are only read. All work happens on a copy under `data/local_reconstruction/extra/colmap/`.

1. **Extract features.** SIFT, one OPENCV camera per video, with people and vehicles masked (Mask R-CNN).
2. **Match:**
   - sequentially inside each video;
   - every new frame against every 2nd pilot frame;
   - densely between segments of the same video.
3. **Register.** `image_registrator` alone placed only 109 KM and 18 HW frames: the ones that see pilot points. The incremental `mapper`, started from the calibrated model with `--Mapper.fix_existing_frames 1`, chains frames in through their own video. It registered 291 KM and 96 HW frames at 0.45 px median. Pilot camera centres moved by less than 1e-12 m.
4. **Estimated intrinsics:**

   | Video | Resolution | fx | Horizontal field of view |
   |---|---|---|---|
   | KM | 640×360 | 286 | about 96° |
   | HW | 1280×720 | 838 | about 75° |

**Why the summer lawn segment (KM 1140–1454 s) stays out.** On its own it reconstructs into 542 frames at 0.45 px. Two things stop it from being linked:

- A whip-pan at 1454 s leaves **0 verified matches** across the cut. I checked 4,104 pairs, including dense matching of 130 + 100 frames around it.
- It has only 4 weak pairs (≤16 inliers) with the pilot.

It looks at sides of the lawn the pilot never faced. It could still be georeferenced by hand from about 4 identified building corners against the GIS footprints. I did not do this blind.

## 3. Training data (`extra_dataset.py`)

**Frame selection**

- Keep frames with error < 2 px and at least 15 observations.
- De-duplicate by pose: 0.2 m and 5°.
- Every 12th kept frame is an independent validation view. Its ±2 neighbours are also excluded from training.
- Result: 95 extra training frames (KM 45 + 16 more after the looser de-duplication, HW 18 + more; see `dataset.json`) and 13 validation frames.

**Image preparation**

- **Undistortion.** OPENCV → PINHOLE with each video's own fx, fy, cx, cy, at native resolution (KM stays 640×360).
- **Masks** (0 = ignore), applied to the other videos only:
  - people and vehicles;
  - undistortion border;
  - bright, unsaturated pixels (overcast sky, snow, glare);
  - green vegetation, because summer ivy and leaves leaked into spring views.
- Pilot frames keep the transparent sky (RGBA) and clean plates from Step 12.
- **Exposure and white balance.** One gain per video: the median ratio of channel medians against renders of the current candidate. Only views within 30° of a pilot view are used. Gains were about 0.72–0.80 (HW) and about 0.78–0.81 (KM).
- **Init cloud.** 30,932 points triangulated from the new videos were added.
- Pilot images are hard-linked, so the extra dataset costs about 53 MB of new files.

## 4. Experiments (Brush v0.3.0, 1280 max resolution)

PSNR / SSIM is on the 13 pilot held-out photos. Independent other-video validation is masked PSNR (people, sky, snow excluded). Same renderer and harness as Step 12.

| Run | Pilot held-out | Other videos: forward / oblique / reverse | Note |
|---|---|---|---|
| b15k_269 (pilot only, 15k) | 19.19 / 0.700 | 12.84 / 14.19 / 15.11 | matched baseline |
| m15k_khw (+KM +HW, masks, colour gain) | 18.85 / 0.682 | **16.69 / 18.60 / 18.53** | 1030 s |
| m15k_khw_raw (no colour gain) | 18.87 / 0.681 | 16.64 / 16.90 / 16.76 | gain helps oblique and reverse |
| m15k_khw_g3 (faster growth, 3.8 M splats) | 18.83 / 0.682 | 16.23 / 18.86 / 18.08 | more splats do not help |
| m15k_khw_cp (clean plates instead of masks) | 18.85 / 0.681 | 16.39 / 18.56 / 19.08 | no gain on the pilot |
| m15k_khw_n30 (KM only when ≥30° from the walk) | 19.10 / 0.693 | 13.62 / 18.19 / 18.29 | keeps the pilot, loses the lateral gain |
| m30k_khw + carving | 18.82 / 0.685 | 16.10 / 18.58 / 18.24 | summer ivy leaks into spring views |
| **m30k_khw_v + carving (final)** | **18.75 / 0.686** | 15.32 / 18.53 / 18.10 | vegetation masked; season-consistent |
| current local candidate (f30k_269_clean) | 18.87 / 0.699 | 12.92 / 14.36 / 15.29 | Step 12 |

**Reading the table**

- The extra views cost the pilot's own passage photos about 0.3–0.4 dB. The low-resolution, differently lit forward KM frames soften surfaces the pilot already sees sharply. Güney Meydan gets slightly better (18.83 → 18.97).
- Vegetation masking costs a little on the forward validation photos. Those photos contain summer leaves the model no longer reproduces, so this is expected. I kept the masking because it removes visible summer ivy from the spring facades (sheet in §6).

**Floater carving (`floaters.py --reg=km_hw`)**

It adds keypoint rays from every camera of the extended registration as free-space evidence. It removed 26,209 more splats on top of the Step 12 rules:

- 70,312 by free space;
- 4,479 by sky;
- 6,846 giants.

## 5. Final candidate vs current local candidate

| | Current local (full) | local_multiview (full) | local_multiview (compact) |
|---|---|---|---|
| Pilot held-out PSNR / SSIM | 18.87 / 0.699 | 18.75 / 0.686 | 18.59 / 0.677 |
| Güney Meydan / passage PSNR | 18.83 / 18.91 | 18.97 / 18.50 | |
| Other videos: forward-lateral PSNR (n=5) | 12.92 | 15.32 | 15.41 |
| Other videos: oblique PSNR (n=7) | 14.36 | 18.53 | 18.20 |
| Other videos: reverse PSNR (n=1) | 15.29 | 18.10 | 18.13 |
| Sweep sharpness, side 0 / 3 / 8 / 15 m | 149 / 102 / 48 / 39 | 143 / 99 / 53 / 39 | 120 / 86 / 48 / 36 |
| Sweep sharpness, turn 90 / 180 | 52 / 34 | 46 / 30 | 43 / 31 |
| Walking route sharpness, fwd / rev / fwd+3 m / rev+3 m | 141 / 43 / 98 / 39 | 134 / 42 / 93 / 36 | 116 / 41 / 83 / 36 |
| Route frame-to-frame change, fwd / rev | 26.7 / 21.1 | 27.0 / 20.8 | 25.5 / 20.5 |
| Opaque splats in walked tube | 26 | 27 | 27 |
| Splats within 1 m of cameras | 246 (6 opaque) | 1,979 (18 opaque) | 1,705 |
| Wall offset vs GIS, Washburn / Hamlin (median abs) | 0.275 / 0.153 m | 0.233 / 0.151 m | same |
| Ground − terrain, median | 0.005 m | 0.001 m | same |
| Splats / file | 2.61 M / 116.0 MB | 2.61 M / 116.2 MB | 2.45 M / 54.9 MB |
| Training time | 1,582 s | 2,483 s | |
| Peak GPU (total incl. desktop) | 7.5 GB | 7.9 GB | |

Notes on the table:

- **Splats within 1 m of cameras.** The increase is low-opacity haze on the café stairs, where the winter cameras stand. Only 18 of these splats are opaque.
- **Sharpness and frame change.** These score unconstrained views as well, so they show artefacts as "detail". Use the sheets for judgement.

**Direction coverage** (`viewing_regions.json`, 8 heading sectors per 2 m path point)

| | Pilot only | Multi-view |
|---|---|---|
| Path points | 54 | 67 |
| Verified sectors | 58 | 97 |
| Supported sectors | 12 | 48 |
| Pilot path points with ≥3 verified headings | 0 | 3 (café stairs) |

## 6. Visual comparison (matched cameras)

- **`data/processed/local_multiview_independent_validation.jpg`**: the photo from the other video (dimmed where not scored) next to the current and multi-view candidates.
  - Clear gains: the Washburn facade seen steeply from below, the café terrace from the stairs, the ivy corner, and the far end of the passage.
- **`data/processed/local_multiview_free_movement.jpg`**: designed views, sweeps and walking-route frames for the current local candidate, multi-view and Atlas hybrid v2.
  - Better: Hamlin stone close-up (v02), turn-90 at 483 s, side 8 m at 439 s.
  - About the same: reverse walking route, lawn reverse.
  - Still worse than the Atlas hybrid: v03 (oblique passage entry), v04 (reverse from court) and turn-90 at 466 s. Those viewpoints lie outside any footage I could register.
- **`data/local_reconstruction/eval/peek_veg.jpg`**: the season leak (summer ivy on a spring facade) and its removal.

## 7. Storage

Disk: about 13 GB free at the start, 13 GB free at the end (low point 8.4 GB during the experiments).

**New data**

| Item | Size |
|---|---|
| Extracted frames | 78 MB |
| Masks | 6 MB |
| COLMAP workspace | 1.9 GB (`km_all/database.db` 1.1 GB, kept for future registrations) |
| Extra dataset images | ~53 MB (pilot images hard-linked) |
| Each experiment SPZ | ~120–130 MB |
| Candidate | 116 + 55 MB (55 MB again in `frontend/public`) |

**Removed after verified conversion or use (all regenerable)**

- `pilot144`, `pilot144_tm`, `pilot144_alpha` and `dense269_raw` datasets;
- a 655 MB PLY that had already been converted;
- the duplicate `km_hw` database;
- two ablation SPZs;
- the temporary staging copies under `frontend/public/campus/atlas_pilot/work/local_*`.

Nothing original was deleted: videos, calibrated datasets, earlier candidates and Atlas assets are all still in place.

**Estimate before you start.** `reconstruct.sh` now prints a peak-disk estimate and refuses to start without 1 GB of headroom. The estimate is about 2.4 GB for 144 frames and about 3.6 GB for 269 frames, plus about 0.7 GB for the transient PLY at 30k steps.

## 8. Smallest recording that would fix the remaining blind spots

About 4 minutes on any phone, same season and time of day as the pilot (spring, sunny late morning). Landscape orientation, 1080p or 4K at 30 fps, one fixed lens with no zoom, walking pace, as few people as possible.

1. **Reverse walk of the passage.** Start at the basketball-court end (campus local ≈ (216, −2, 96)), walk back through the passage to the lawn corner (≈ (168, −10, 65)), facing the direction of travel. About 90 m, about 90 s. This gives the reverse views v04 and route rev.
2. **Three slow 360° turns**, about 15 s each:
   - at the court end;
   - on the café stairs (≈ (204, −2, 86));
   - at the passage–lawn corner.
   These give turn-90 and turn-180 and the oblique passage entry.
3. **One pass 8 m out on the lawn**, parallel to the pilot walk, walking west (back towards the start). About 60 m. This gives reverse and lateral views of the lawn.

The pipeline would register these exactly like the KM and HW frames. The pilot poses do not move.

## 9. Reproducing and extending to other zones

See `pipeline/local_reconstruction/README.md`. In short:

```
python -m local_reconstruction.register_extra <REG> DIR1,DIR2 extend      # after extracting frames + masks
python -m local_reconstruction.coverage <REG>
FRAMES=train+dense EXTRA_REG=<REG> bash pipeline/local_reconstruction/reconstruct.sh <NAME>
python -m local_reconstruction.package_mv
```

`reconstruct.sh` was validated end to end on the 144-frame set with short schedules and the multi-view stage:

```
FRAMES=train STATIC_STEPS=2000 FINAL_STEPS=3000 EXTRA_REG=km_hw EVAL=heldout,extraval bash reconstruct.sh rs_small
```

It ran every step (disk check, masks, static model, plates, transparent-sky dataset, multi-view dataset, final model, floater carving, evaluation) in 263 s with exit code 0. The disk check estimated a 2.0 GB peak; the run used about 0.6 GB, and the regenerable outputs were then deleted. At 3k steps the scores are 17.46 dB held-out and 13.7 / 15.0 / 17.2 dB forward / oblique / reverse, as expected for a smoke test. Log: `data/local_reconstruction/reconstruct_rs_small.log`.

## 10. Licences

| Component | Licence |
|---|---|
| Brush | Apache-2.0 |
| COLMAP | BSD-3-Clause |
| Spark | MIT |
| SPZ | MIT |
| torchvision (masks only, not shipped) | BSD-3-Clause |

No new model weights were added. The splat contains only data derived from the project videos.
