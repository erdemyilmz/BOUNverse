# Realism pass (v2): Albert Long, Anderson, Gates

## What changed
- **Walls are real geometry.** Window and door openings are cut out of the wall. Each has a stone reveal about 0.3 m deep, recessed glass, a painted frame and glazing bars, and a sill. Stone surrounds with rusticated edges stand proud of the wall, and arched heads get archivolts.
- **Relief.** Corners have quoins. Plinth, string courses and the cornice are profiled, and the cornice carries modillion brackets. Roofs have a fascia and gutter, a soffit, and ridge and hip caps, and are now clipped to the footprint (v1 roofs overhung their bounding box). Gables have rake trim and corbel steps. The Albert Long tower has clock dials. Anderson has its two arched bay niches with balconies and four chimneys.
- **PBR materials** (albedo, normal, roughness, ambient occlusion) are stored in `data/architecture/materials/`. All buildings share one texel density: 128 px/m for stone, in 2048 px tiles covering 16 m.
  - **Stone and trim** come from the 3840 px Commons photograph *Albert Long Hall Cultural Center* (Jwslubbock, CC BY-SA 3.0). The photo was converted from Adobe RGB to sRGB, the patch was rectified with a homography at the photo's own density (never upscaled), and the illumination gradient was removed. The tile was grown by image quilting from real pixels, so it adds no invented detail.
  - **Roof, frame and glass colours** were sampled from the same photographs.
- **Photos are now used for measurement, not wrapped over the walls.** Opening layouts on observed faces are measured on rectified video frames (grid overlays are in `data/architecture/realism/`) and checked against the Commons photos.
- **Lens distortion** in the HW video was measured from straight cornice lines. It bows less than 1 px over 650 px, so only the perspective correction is applied.

## Evidence status
- **Albert Long:** four faces are observed: the NE wing front, the tower front, the tower NE side and the SW gable front. The other walls are inferred and repeat the observed bay.
- **Anderson:** the front is observed. Its lower two floors are hidden by trees, so their heights follow v1. The other faces are inferred.
- **Gates:** every face is inferred. It is kept plain, with no quoins or brackets, because no source shows them.
- **Masonry texture on Anderson and Gates:** no photograph resolves their masonry. Both use the Albert Long masonry pattern, re-toned to each building's wall colour measured relative to Albert Long in the same video. This is marked estimated in `material.json`.
- `data/architecture/<BSC>/metadata.json` (key `detail`) lists every wall with its status and opening count.

## Unchanged
- Footprints, positions, base heights and colliders are unchanged. The collider GLBs are byte-identical to v1.
- Validation passes with 0 errors, and all 14 tests pass.
- The Hamlin–Washburn reconstruction files are unchanged (MD5 checked).

## Recoverable
- The v1 GLBs and metadata are in `data/architecture/<BSC>/runtime_v1/`.
- The v1 asset registry is in `data/architecture/_snapshots/architecture_assets_v1.json`.
- To rebuild v1, run `main.py architecture <BSC>`. To rebuild v2, run `python -m architecture.make_materials`, then `architecture.detail.build_detail('<BSC>')`.

## Cost
- $0. No paid AI generation was used, and the logged entry is in `data/architecture/spending_log.json`.

## Not done
- **Hamlin and Washburn.** In game, the Gaussian splat replaces the reconstructed mesh within 220 m, so a detailed mesh would not be seen unless the splat is turned off for those buildings. That switch is in the frontend code.
- **GLB size.** The models are now 5.5–9.8 MB each, against 0.6–0.9 MB in v1. Sharing one texture set across buildings would need a frontend change.
