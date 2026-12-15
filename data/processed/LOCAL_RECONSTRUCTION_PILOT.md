# Local photorealistic reconstruction pilot (2026-12-14)

**Result.** A Gaussian splat trained locally with Brush on the RTX 4080 Laptop is better than every Atlas reconstruction on the held-out photographs, and it costs nothing per run. It sits on the same GIS registration. The trade-off is that it is weaker in reverse and strongly oblique views.

- Zone: Güney Meydan and the Hamlin–Washburn passage, the same pilot area as before.
- Held-out score: PSNR 18.9 dB / SSIM 0.70. Atlas C2 scores 15.7 / 0.53 and the final Atlas hybrid 15.9 / 0.50.
- Training time: about 26 min.
- No paid API calls, credits or cloud GPUs were used.

The splat is published as an experimental candidate at `frontend/public/campus/local_pilot/`. Nothing in the Atlas candidate, the architectural models, the terrain or Codex's source was changed.

Figures:
- [local_vs_atlas_heldout.jpg](local_vs_atlas_heldout.jpg): held-out photos with Atlas C2, the Atlas hybrid and the local splat.
- [local_vs_atlas_free_movement.jpg](local_vs_atlas_free_movement.jpg): close-ups, forward, reverse and oblique views, hybrid vs local.

## Hardware and software

| Item | Value |
|---|---|
| GPU | RTX 4080 Laptop, 12 GB, driver 610.91 (CUDA 13.3 runtime), WDDM |
| CUDA toolkit | 12.3 (installed; not needed by Brush, which uses wgpu/Vulkan/DX12) |
| CPU / RAM | i7-13700H / 24 GB |
| Free disk | about 13 GB. This is the main constraint: a 30k checkpoint PLY is 0.65–0.8 GB, so the scripts convert it to SPZ and delete the PLY. |
| Existing tools | COLMAP model of the segment (310 calibrated frames), the pilot's sky masks, depth maps and Spark renderer. No torch with CUDA, no colmap.exe on PATH. |

Everything installed stays inside the project and is isolated from the pipeline venv:

- `data/local_reconstruction/tools/brush_v0.3.0/brush_app.exe`: the official GitHub release, SHA-256 checked. It is a single binary with no install step.
- `data/local_reconstruction/tools/venv_masks/`: a Python 3.11 venv with torch 2.15 and torchvision 0.29, CPU builds (0.9 GB). It is used only to compute pedestrian and vehicle masks.

## Data used

- The 144 Atlas training frames: 1280×720, undistorted, with the v2 sky/glare masks.
- 125 more calibrated COLMAP frames from the dense workspace, cropped to the same 1280×720 grid. Only frames at least 0.667 s (one selection window) from every held-out frame were added. That is stricter than the 144-frame set, whose closest frame is 0.333 s from a held-out frame.
- The 13 held-out photographs were never written to any training dataset (`dataset.json` lists them under `held_out_excluded`).
- Poses: the calibrated COLMAP model, mapped into the pilot's georeferenced W frame (GIS control fit) and written as a COLMAP text model. Reprojection of the COLMAP observations is 0.5–1.1 px median. The splat is therefore trained directly in W and needs no post-alignment; W to campus is the same translation `[168, −13, 75]` as the Atlas hybrid.
- Initialisation: COLMAP sparse points with error under 2 px and track length of at least 2.

## Experiments

All runs are Brush v0.3.0 at 1280 px. Scores are on the same 13 held-out photographs, with the same Spark renderer and metric as the Atlas pilot: full-frame PSNR/SSIM. "No sky" scores only non-sky pixels.

| Run | Frames | Steps | Time | GPU peak* | Splats | SPZ | PSNR / SSIM | No-sky PSNR / SSIM |
|---|---|---|---|---|---|---|---|---|
| smoke | 144 | 2k | 38 s | 1.4 GB | 0.18 M | 6 MB | 16.61 / 0.611 | 17.04 / 0.516 |
| default, sky ignored | 144 | 10k | ~5 min | – | 1.39 M | 57 MB | 17.68 / 0.659 | 18.12 / 0.587 |
| default, sky ignored | 144 | 30k | 30 min | 5.8 GB | 2.77 M | 125 MB | 17.72 / 0.647 | 18.49 / 0.586 |
| **transparent sky** | 144 | 15k | 11 min | 6.7 GB | 3.38 M | 146 MB | 18.56 / 0.691 | 18.95 / 0.606 |
| sky + people ignored | 144 | 15k | 10 min | 6.2 GB | 3.02 M | 130 MB | 17.71 / 0.656 | 18.11 / 0.583 |
| … + SH degree 1 | 144 | 15k | 8.5 min | 3.4 GB | 3.10 M | 69 MB | 17.57 / 0.654 | 18.25 / 0.583 |
| … + max 1.5 M splats | 144 | 15k | 8.6 min | 3.7 GB | 1.50 M | 64 MB | 17.40 / 0.653 | 18.06 / 0.584 |
| … + Atlas-style cleanup | 144 | 15k | – | – | 2.66 M | 114 MB | 16.74 / 0.644 | 16.42 / 0.550 |
| transparent sky + clean plates | 144 | 30k | 30 min | 6.5 GB | 3.08 M | 139 MB | 18.13 / 0.682 | 18.38 / 0.596 |
| transparent sky + clean plates | **269** | 30k | **26 min** | 5.8 GB | 2.70 M | 120 MB | 18.76 / 0.703 | 19.30 / 0.623 |
| **↳ + floater removal (final, full)** | 269 | – | +2 min | – | 2.61 M | 116 MB | **18.87 / 0.699** | **19.35 / 0.617** |
| ↳ compact (SH 1, α > 0.02), published | 269 | – | – | – | 2.48 M | **55 MB** | 18.71 / 0.690 | 19.11 / 0.606 |

\*GPU peak is the training process alone (nvidia-smi total minus the 1.75 GB desktop baseline).

What we learned:

- **Sky.** When the sky is only ignored, the unconstrained sky fills with haze streaks. Training on RGBA images with the sky set transparent makes Brush learn an empty sky, so the renderer's sky shows through. This gave +0.8 dB and removed the haze.
- **Pedestrians.** People are in 125 of 144 frames (232 of 269) and leave ghost blobs in the splat. Brush 0.3 cannot use a transparent sky and an ignore mask on the same image, so the two are combined in two passes:
  1. Train a static model with sky and people ignored.
  2. Render it from every training camera as a clean plate.
  3. Paste the plate into the person and vehicle regions, with inpainting where the plate is empty.
  4. Train the transparent-sky model on those images.

  The ghosts disappear and held-out quality is unchanged. Masks come from Mask R-CNN on the CPU and take about 9 s per frame.
- **More frames.** Going from 144 to 269 frames gave +0.6 dB, +0.02 SSIM and the passage +1.1 dB. It also produced fewer splats and trained faster.
- **Iterations.** 10k steps already reach most of the PSNR; 30k mainly adds sharpness (render Laplacian 115 → 157). 15k is a good budget for experiments.
- **Spherical harmonics and density.** SH degree 1 or a 1.5 M splat cap halves the file and GPU memory for −0.15 to −0.3 dB.
- **Floater removal.** The Atlas cleaner removes low-opacity splats and clamps anisotropy, and on Brush output that costs about 1 dB. The gentler `floaters.py` removes only free-space, sky and giant splats, using the pilot's depth maps and sky masks. That gave +0.1 dB and fewer opaque splats in the walked corridor (49 → 26).
- **Depth supervision.** Brush 0.3 has no depth loss. The free-space carving above is how the pilot's depth maps are used instead.

## Comparison with Atlas (same cameras, renderer and metrics)

| | Atlas B original | Atlas C2 clean | Atlas hybrid v2 (final) | **Local (final)** |
|---|---|---|---|---|
| Held-out PSNR / SSIM, all 13 | 12.73 / 0.457 | 15.73 / 0.525 | 15.87 / 0.501 | **18.87 / 0.699** |
| Güney Meydan (7 frames) | 10.99 / 0.510 | 18.13 / 0.627 | 17.21 / 0.593 | **18.83 / 0.725** |
| Passage (6 frames) | 14.76 / 0.395 | 12.93 / 0.406 | 14.31 / 0.394 | **18.91 / 0.669** |
| Non-sky PSNR / SSIM | 12.56 / 0.322 | 15.77 / 0.403 | 15.57 / 0.367 | **19.35 / 0.617** |
| Render sharpness, Güney Meydan / passage (photo 657 / 1144) | 31 / 95 | 128 / 51 | 103 / 88 | 112 / **168** |
| Close-up Hamlin stone / Washburn entrance / Washburn front (sharpness) | 9 / 6 / 16 | 25 / 9 / 25 | 9 / 8 / 15 | **30 / 10 / 44** |
| Sideways 0 / 3 / 8 / 15 m (sharpness) | 66 / 49 / 18 / 13 | 103 / 77 / 27 / 35 | 105 / 87 / 14 / 20 | **149 / 102 / 48 / 39** |
| Turn 90° / 180° (sharpness) | 19 / 13 | 49 / 39 | 55 / **49** | 52 / 34 |
| Opaque splats inside the walked corridor (floaters) | 50 | 30,785 | 19,657 | **26** |
| Splats within 1 m of a camera | 158 | 13,445 | 6,960 | **246** |
| Wall offset from GIS footprints, median abs: Washburn / Hamlin | 0.53 / 0.28 m | 0.84 / 1.25 m | 0.53 / 0.33 m | **0.28 / 0.15 m** |
| Walked ground minus corrected terrain, p5/50/95 | −0.51 / −0.19 / 0.09 | −0.18 / 0.26 / 0.51 | −0.31 / 0.21 / 0.50 | **−0.18 / 0.005 / 0.39** |
| Cost | API credits | API credits | API credits | **$0, about 30 min of local GPU** |
| File | 9 MB | 33 MB | 23 MB | 116 MB full / **55 MB compact** |

Where the local splat is better:

- Held-out photographs everywhere, and above all in the passage, where Atlas C2 fills the frame with floaters.
- Real stone texture, windows and railings on Hamlin and Washburn; Atlas is smoother.
- Clean sky with no pedestrian ghosts.
- Geometry closer to the GIS walls and to the corrected ground.
- Sideways moves up to 15 m along the walk.

Where it is worse:

- **Reverse and strongly oblique views off the walk:** v03 oblique entry, v04 reverse from the court, v05 side of Hamlin, v09 elevated view. The video only ever looks forward, so those directions have no photographic support. Brush leaves large smeared splats there, while the Atlas hybrid's B_clean part is more plausible.
- The "hole share" column in `eval/metrics.json` counts background-coloured pixels. With a transparent sky that includes the sky itself, so it is not a hole measure for the local runs.

**Recommendation.**

- Use the local splat for the forward-facing viewing region: verified 3 m and supported 8 m around the walk, headings within about 90° of the walking direction.
- Keep the Atlas hybrid as the comparison and for the reverse views until the zone has been filmed in both directions.
- A second, reverse walk would fix the weakness for free.

## Files

- **Code** (`pipeline/local_reconstruction/`):
  - `dataset.py`: COLMAP text export in W, masks, transparent sky, plates, held-out guard and pose check.
  - `person_masks.py`, `plates.py`
  - `run_brush.sh`, `train.sh`: training with a GPU trace and timing.
  - `convert.py`: PLY to SPZ.
  - `floaters.py`, `evaluate.py`, `sheets.py`, `package.py`
  - `reconstruct.sh`: the whole process end to end.
  - `README.md`
- **Data** (`data/local_reconstruction/`):
  - `datasets/`, `experiments/<run>/` (SPZ, `brush.log`, `gpu_trace.csv`, `timing.json`), `masks_transient/`, `plates/`
  - `eval/` (renders and `metrics.json` for every run and the three Atlas references)
  - `candidate/` (`local_pilot.spz` full, `local_pilot_compact.spz`, `manifest.json`)
- **Published:** `frontend/public/campus/local_pilot/local_pilot_compact.spz` and `manifest.json`. Same frame and transform as `atlas_pilot/hybrid*.spz`; `status: experimental`.

## Licences, for eventual public deployment

| Component | Licence | Use here |
|---|---|---|
| Brush (ArthurBrussee/brush) | Apache-2.0 | Training tool. Nothing of it ships in the splat. |
| gsplat, Nerfstudio | Apache-2.0 | Not needed; see below. |
| SuperSplat (PlayCanvas) | MIT | Optional manual editor for SPZ/PLY. |
| Spark renderer, SPZ format | MIT | Already used by the frontend. |
| torchvision Mask R-CNN | BSD-3 code; COCO-trained weights | Offline masks only. The weights do not ship. |
| Original Inria 3DGS code | Non-commercial | **Avoided** on purpose. Brush and gsplat are independent implementations. |
| ReconSplat (visinf/reconsplat) | Apache-2.0 code; Stage-2 weights derive from Stable Diffusion 2.1 (CreativeML Open RAIL++-M use restrictions) | Not run yet. Novel views from it would have to be marked inferred, as with Atlas. |

The trained splat is derived only from the project's own video frames.

## gsplat, Nerfstudio and ReconSplat

- **gsplat and Nerfstudio** were evaluated on paper but not installed. Brush already beats every Atlas variant on every on-path metric. Installing them would need a CUDA build of torch (about 5 GB) and a gsplat CUDA kernel build with MSVC and CUDA 12.3, which the 13 GB of free disk cannot safely hold next to the experiments. Their extra features would address the remaining issues: depth loss, appearance embeddings for exposure changes, and MCMC densification against floaters. They are the next step if more disk is freed.
- **ReconSplat** generates unobserved views, which is exactly the reverse-view weakness. It needs the same CUDA torch stack and its weights carry the SD 2.1 use restrictions, so it is deferred until there is disk space. Its output would have to be tagged as inferred.

## Repeating this for another zone at zero API cost

See [`pipeline/local_reconstruction/README.md`](../../pipeline/local_reconstruction/README.md). In short:

1. Calibrate the segment with COLMAP and register it to GIS control. This is the pilot's existing process.
2. Run `local_reconstruction/reconstruct.sh NAME`, about 75 min unattended.
3. Inspect the sheets in `eval/` and package the result.

The script chains exactly the steps used for the final run, with one difference: the final run's clean plates came from the 144-frame static model. The script has not been run end to end as one command; each step was run individually here.

## Open points

1. Reverse and oblique views (above).
2. The 13 held-out photographs include people, sun glare and lens flare, which no static reconstruction can reproduce. Absolute PSNR is therefore modest for every method; compare methods relative to each other.
3. The extra 125 frames use the simpler v1 sky mask (no glare or depth refinement).
4. The 55 MB compact file is still large for the web. A 1.5 M splat cap (64 MB at SH 3, or about 30 MB at SH 1) would be the next size step, at about −0.3 dB.
5. Codex has not integrated the local candidate. Switching the experimental mode to it, or offering it alongside Atlas, is Codex's call.
