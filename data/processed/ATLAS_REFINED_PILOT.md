# Refined Atlas pilot: Güney Meydan → Hamlin–Washburn passage (2026-12-14)

**Result.** A working refined candidate exists. The **hybrid** splat combines the new refined reconstruction (C2) from Güney Meydan up to the passage entry with the original Atlas splat, cleaned and re-aligned, inside the passage and court. It is packaged for an experimental photoreal mode in `frontend/public/campus/atlas_pilot/`, and nothing in the default campus changed.

On 13 held-out real frames, the refined reconstruction beats the original in Güney Meydan by about **+7.8 dB PSNR** (18.8 against 11.0) and is 4× sharper. Inside the sunlit passage and court, both refined runs diverged into floaters, so that segment still uses the original reconstruction. A third, diagnostic run was refused by Atlas with *402 CREDITS_UNAVAILABLE*.

Baseline snapshot: `data/snapshots/20261214T0800_before_atlas_refined_pilot/`. Its README has the restore steps.

## 1. Data used
| | |
|---|---|
| Video | TMsyf4WBJ9Q, 385–500 s (the calibrated walk; 310 COLMAP frames, 0.56–0.78 px median reprojection) |
| Training frames | 144, chosen for sharpness in 0.67 s windows. Re-extracted lossless and undistorted with the calibrated K (NCC ≥ 0.995 against the dense images) |
| Held out | 13 frames (389–496 s), never sent to Atlas, used only for validation |
| Other videos | Not mixed in. The other three walks were recorded on different days and in different light (seasonal foliage and sun angle differ), so their frames were not combined without a separate consistency study |
| Inferred | 32 atlasGenerate views (reverse and side) at real camera positions. All are tagged INFERRED. 9 of 32 pass a geometric and colour check against COLMAP points. None were used in any splat (see §5) |

## 2. Original request audit (2026-12-13)
- 32 frames from 448–500 s only, with Atlas-estimated poses and anisotropically resampled 1348×731 → 1280×720 images.
- Draft mode, with no masks, no regionOfInterest and no prompt.
- Resulting splat statistics: 25 % of splats with opacity < 0.04; half beyond 28 m and reaching ±370 m (sky shell); p99 axis 5.4 m.
- These explain the observed problems: sky shells, giant and elongated Gaussians, blur, and nothing usable outside the 52 s window.

## 3. What the refined pipeline does (`pipeline/atlas_refined/`)
1. **Cameras.** Calibrated COLMAP poses and intrinsics, converted to Atlas RUB in a metric, GIS-corrected world W (`geometry.py`).
2. **Depth.** Three images2PosedRGBD chunks of 48 frames, at 1280×720 with pose refinement (`depth.py`).
   - Atlas depth is re-warped onto the calibrated cameras using rotation averaging plus a rotation-aware warp.
   - It is rescaled per frame against COLMAP points. Agreement: p5/p50/p95 = 0.95 / 1.00 / 1.13, and 91.7 % within 10 %.
   - Cross-view floater check, and sky set to NaN.
3. **Masks.** v1 masks the sky. v2, added after C1, also masks the sun disk, the glare halo and pale sky that has no depth (`masks.py`).
4. **posedImages2Splats refined** at 2,000,000 splats, with two regionOfInterest boxes and a descriptive prompt (`splat_step.py`).
5. **Offline cleanup** (`clean.py`). Each rule removes only what the photographs contradict:
   - opacity < 0.02;
   - far field beyond 250 m;
   - sky carving: the splat projects into masked sky in ≥ 3 views and in ≥ 50 % of unoccluded views;
   - needles and giants: longest/middle axis > 40, or longest axis > 3 m near the walk. Flat surface disks are kept.
   - Free-space carving was tested and **rejected**: it removed real ground seen at grazing angles (dropped C1 by 1 dB).
6. **Hybrid composition** and a **terrain-conformed** variant (`hybrid.py`, `export.py`).

## 4. Runs and spending
| Run | What | Price | Outcome |
|---|---|---|---|
| 3 × images2PosedRGBD | Depth and poses, 144 frames | unpublished (logged $1.50 placeholder) | ok |
| draft32 | Convention check | $0.50 | Geometry aligned with photos |
| **C1** refined | 144 observed frames, v1 masks | $5.00 | Excellent to ~452 s; floaters in the passage and court |
| 2 × atlasGenerate | 32 inferred views | unpublished (logged $2.00 placeholder) | 9 of 32 consistent |
| **C2** refined | 144 observed frames, v2 masks | $5.00 | Slightly better than C1; the passage still diverged |
| C3 diagnostic | Passage with Atlas's own cameras | not charged | **402 CREDITS_UNAVAILABLE** |

- **Known charges: $10.50.** With the placeholders, the logged total is $14.00.
- The real total is on the Atlas billing page, because the five unpriced calls show no cost in the API.
- The 402 response means the account's credits or spend limit ran out, so the unpriced calls may have cost more than the placeholders. **Please check Atlas billing.**
- Log: `data/atlas_refined/spending_log.json`.

## 5. Quality (13 held-out real frames, identical cameras)
PSNR (dB) / SSIM / render sharpness (Laplacian variance). Photo sharpness is 657 in Güney Meydan and 1144 in the passage.

| | Güney Meydan (8 frames) | Passage and court (5 frames) |
|---|---|---|
| A architectural models | 10.8 / 0.50 / 353 | 10.0 / 0.32 / 399 |
| B original Atlas | 11.0 / 0.51 / 31 | **14.8 / 0.40 / 96** |
| C2 refined (observed only) | **18.8 / 0.62 / 129** | 13.0 / 0.41 / 50 |
| **C hybrid** (delivered) | 16.8 / 0.58 / 100 | 14.3 / 0.39 / 88 |
| C hybrid, terrain-conformed | 14.9 / 0.52 / 117 | 13.2 / 0.37 / 82 |

- The conformed variant scores lower on real cameras by design, because it is bent to sit on the physics terrain (§6).
- B is unusable before 448 s because it has no coverage there.
- **Free movement** (`renders/FINAL_free_movement_sweep.jpg`, 4 anchors). The camera is moved 0 / 3 / 8 / 15 m sideways from the walk, and turned 90° and 180°.

  | | On walk | 3 m | 8 m | 15 m | 90° turn | 180° turn |
  |---|---|---|---|---|---|---|
  | C hybrid | 106 | 87 | 14 | 20 | 55 | 48 |
  | B original | 66 | 49 | 18 | 13 | 18 | 13 |

  Turned views are about 3× sharper than the original, but softer than forward views. Beyond about 8 m from the walk, both reconstructions break up. That is why `viewing_regions.json` limits the camera.
- **Inferred views.** They look photographic, but 23 of 32 contradict the real geometry: depth disagrees with COLMAP points, or the reverse views invent occluders (passage reverse views put surfaces at 15–65 % of the true depth).
  - With the credits gone, the planned C3 (observed plus the 9 consistent inferred views) could not run, so supplemented and observed-only versions are not compared with a splat.
  - The inferred frames, their depth and the per-frame check are exported under `candidate/inferred_views/` and in `sources.json`. Every one is marked INFERRED.

Sheets:
- `data/atlas_refined/renders/FINAL_validation_photo_A_B_C.jpg` (real photo | A | B | C, with metrics)
- `FINAL_designed_A_B_C.jpg`: 10 designed views (frontal, close-up, oblique, reverse, side, elevated, and the previously failing ones)
- `FINAL_free_movement_sweep.jpg`
- `generated_inferred_sheet.jpg`
- `overlay_sheet.jpg`: conformed hybrid over the live terrain and props

**Original problems:**
- Fixed in Güney Meydan: blurry stonework, sky shells (from masks and ROI), giant or elongated Gaussians (p99 axis 5.4 m → 0.39 m), far floaters, and ground (continuous along the walk).
- Partly fixed: side and rear views.
- Not fixed: the passage and court interior, which still comes from the original reconstruction.
- Distorted vegetation: bare trees are much better in C2. Hedges more than 8 m off the walk still smear.

**Why the passage failed.** Both refined runs fail there on *training* views too. The causes I ruled out:
- depth error (passage depth agrees with COLMAP to ±4 % at p10/p90);
- exposure changes (per-frame gain varies no more than in the square);
- sun glare alone (C2 masked it with little gain).

The leading hypothesis is that the refinement assumes square pixels. Atlas's own cameras for this chunk are isotropic (fx = fy = 580), while the calibrated camera is fx 605 / fy 575. That error matters most for close walls at the frame edges, which is exactly the passage. C3 was built to test this ($5, same frames, Atlas's own cameras). It is ready to resubmit as is (idempotency key `bounverse-pilot-splats_refined48_court_atlasposes`).

## 6. Geography and physics
- **Scale (the "19 %").**
  - Three building corners (Washburn W and S, Hamlin N) and four facade lines were fitted against the official **GIS** footprints.
  - Result: scale 1.151 relative to the old georef, corner residuals 4–6 cm (rms 4.6 cm), leave-one-out 0.11–0.16 m (scales 1.148–1.157).
  - Facade angles agree within 0.06–1.4°, except the Hamlin NW face (8.5°).
  - The same fit against **OSM** footprints gives scale 1.190 with 0.7–1.0 m residuals and 2.1–2.9 m leave-one-out.
  - Conclusion: the old mismatch came mainly from the OSM footprints, which are about 20 % too large (Hamlin covers 1,284 m² in OSM against 1,047 m² in GIS).
  - Independent cues agree: quad footway ICP 1.179, and camera height 1.19 m.
  - Caveat: three corners leave only 2 degrees of freedom of redundancy. The face angles and the leave-one-out are the real check.
- **Alignment.** Splats are in W. W → campus local is a pure translation `[168, -13, 75]` (`transform.json`, with both fits and residuals).
- **Ground.** Along the walk the reconstructed ground sits a steady 1.2–1.5 m below the camera. Compared with the refined terrain:
  - −1.0 to +0.3 m in the passage;
  - **+2.5 to +4.4 m in Güney Meydan**, where the terrain dips 5 m under the square. The video shows a level square with no steps, so the **terrain is probably wrong there**.

  I did not change the terrain. Instead:
  - `ground_field.json` gives the offset field (2 m grid, from 18,871 ground points);
  - `hybrid_conformed` bends the splat onto today's terrain so that what you see matches what you walk on.

  Fixing the terrain instead (adding the field) would be the better long-term choice.
- **Colliders.** The colliders use OSM footprints, so the GIS-aligned splat facades sit off the collider faces. Median offsets (`physics_refs.json`), positive = splat outside:

  | Face | Median offset | Note |
  |---|---|---|
  | Washburn passage face | −0.19 m | |
  | Washburn NW face | +0.15 m | |
  | Hamlin passage face | −1.08 m | |
  | Hamlin NW face | −3.6 m | Inside the collider footprint |

  The player will collide about 1 m before reaching Hamlin's visible wall in the passage.
- **Textures.** `candidate/textures/` holds four rectified facade textures at 4 cm per texel, built as a weighted median of the frontal, unoccluded *photographs* (not the splat), with coverage masks and plane coordinates. The Hamlin NW and Washburn passage faces are the cleanest.

## 7. Package (`data/atlas_refined/candidate/`, web copy in `frontend/public/campus/atlas_pilot/`)
- `candidate.json` / `manifest.json`: variants, the default (`hybrid_conformed`), the fallback (the architectural models), and the render rules.
  - Inside the viewing regions, hide visual terrain, paths, props and the two architectural models.
  - **Keep every collider.**
- `hybrid_conformed.spz` and `hybrid.spz` (1.40 M splats, 23 MB each). `refined_c2_observed.spz` is in the candidate folder only.
- `original/`: the 2026-12-13 Atlas splat and the raw C1 and C2 outputs. Atlas requests and responses are in `data/atlas_refined/ops/`.
- `transform.json`, `viewing_regions.json` (verified 3 m, supported 8 m, degraded 15 m corridors, plus observed headings), `bounds.json`, `physics_refs.json`, `sources.json` (observed, held-out and inferred frames, operations, depth report), `ground_field.json`, `textures/`, `inferred_views/`.

## 8. Limitations
- Pedestrians in frames are not masked, so faint ghosts can remain where people stood.
- Clouds are partly kept.
- SH degree 0, so there is no view-dependent shading.
- The court beyond the fence is the original draft quality.
- The terrain-conformed variant visibly bends Güney Meydan near its edges.
- Atlas prices for three operation types are unknown, so the real spend must be read from Atlas billing.

---
**Update 2026-12-14:** the ground and collider discrepancies reported above were resolved in [TERRAIN_COLLIDER_ALIGNMENT.md](TERRAIN_COLLIDER_ALIGNMENT.md). The terrain was corrected to the photographed ground, Hamlin and Washburn moved to the GIS footprints, and candidate v2 was published. The final hybrid is C2 around Güney Meydan plus the cleaned original reconstruction in the passage; C1 is not used.
