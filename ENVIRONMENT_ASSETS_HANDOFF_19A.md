# Environment assets handoff, Step 19A (photoreal scene completion)

Author: the asset pipeline (Claude side). Reader: Codex (frontend/src, contracts/, infrastructure).
Manifest: `frontend/public/campus/production/manifest.json`, `"step": "19A"` (the 18A manifest is kept as `manifest.v18.json`).
All 19A files are new paths (`*/v19/`); no 16A/17A/18A file was changed. Schema stays `bounverse.production.v1`; new fields are additive.
Evidence for every change: `experiments/nextgen/eval19/` (registered photo vs app vs QA sheets) and `eval19/DISCREPANCIES19.md`.

## What works without code changes (drop-in)

| Change | Manifest | Why it is drop-in |
|---|---|---|
| Foliage of all 18A trees (stonepine_*, plane_*, broadleaf_*, cypress_*) | `library[id].lods` now point to `library/<cat>/v19/` | same ids, same geometry, `_WIND`/`_BRANCH`, pivots and bounds; only the foliage material and its textures changed (`library[id].step19`) |
| Seven buildings that replace white placeholders | `buildings[]` entries with `registryId` BSC-014, -010, -022, -037, -064, -066, -008 | same contract as the three 17A new buildings: `assetId` = the placeholder to hide, `position`, `lods`, lightmap entries in `lightmaps/v19/lightmaps.json` |
| Lightmap contract | `manifest.lightmaps` = `production/lightmaps/v19/lightmaps.json` | the 18A entries unchanged + entries for the new buildings |

Foliage change in detail: leaf RGB dilated into every transparent texel (the light fringes and white sparkles came from mip-mapped transparent texels), colour graded to the photographed crowns (`foliageCorrection` in each material's extras), translucency map multiplied by an eroded alpha (no back-lit rims), `diffuseTransmissionFactor` <= 0.28, and `KHR_materials_specular` `specularFactor` 0.3. The grey-blue look of the canopies was mostly near-white specular reflecting the sky; please keep the extension (three's GLTFLoader reads it as `specularIntensity`). `foliageLighting()` in environment-wind.ts keeps working unchanged.

## A. Lawn material (needs binding): `bounverse.lawn.v1`

Files: `production/lawn/v19/lawn.json`, `layers/{base,lush,dry,thin,soil}_{albedo,normal,orh}.jpg` (1024 px), `control_a.png`, `control_b.png`, `lawn_reference.js`.

- Zone x 20..260, z 0..180 (campus metres), 0.25 m/texel; row 0 = z0, column 0 = x0. World-XZ mapping, no mesh UVs needed.
- `control_a`: R dry, G lush, B thin, A soil; base weight = 1 - sum. `control_b`: R lawn coverage (0 = leave the existing terrain material), G macro brightness (0.5 = x1), B macro hue (0.5 neutral), A distance to the lawn edge (m x 25).
- Layers: base Grass005 (2.2 m tile), lush Grass001 (2.4 m), dry Grass003 (2.6 m), thin Ground037 (2.0 m), soil Poly Haven park_dirt (1.8 m). ORH = R ambient occlusion, G roughness (0.72-0.97), B height.
- The weights come from evidence, not noise alone: tree crowns (shade: lusher; drip line: thin; soil only within 1.4 m of trunks), terrain curvature and aspect (dry on convex/sun-facing), lawn-edge distance (thin, worn strip at path edges), plus low-amplitude seeded noise. No large brown patches.
- Albedo calibration: lawn/paving luminance ratio matched to registered frames r03 and r04; chroma moved halfway to the photographed lawn (the camera's profile is very saturated).
- Reference implementation: `lawn_reference.js` (`lawnPatch(root, L)`), an `onBeforeCompile` patch for MeshStandardMaterial. Stochastic no-tile sampling at two scales, height blending, macro variation, roughness and world-space normal perturbation, AO on indirect diffuse. The five layers of each map kind are one `sampler2DArray`, so it adds 5 samplers (the first version with 17 separate textures broke the 16-unit limit; please keep the array packing).
- Suggested binding: apply it to the terrain material in place of the Grass004 + landcover lerp inside the zone. Keep `living-meadow.ts` (veg_* grass) on top near the camera. The lawn is designed to read as grass at any distance with no blade geometry.

## B. Vegetation mapping (needs a two-line change in production-library.ts)

`manifest.vegetation_mapping_v19`:

- `weeping_tree` placements: `weeping_a` (h 6.5) and `weeping_small` for `small: true` (h 3.5), instead of `island_tree_02_mature`. The old id is untouched, so nothing changes until you switch. The new tree is a grafted weeping mound (trunk visible below about 1.5 m, dense curtain, closed top), as the trees on the Guney Meydan lawn and at the roundabout in the frames (r01, r02).
- campus.json `tree_conifer_cedar` (5 trees: gm-003 172.6/53.4, gm-004 166.2/58.5, 120.2/92.4, 117.4/95.7, 97.1/96.3): `cedar_a/b/c` by `stableSeed % 3`, height `16 x (0.9 + seed % 21 / 100)`. Today they fall into the `conifer` appearance and draw as cypresses.
- Both use `bounverse.wind.v1` unchanged (wind blocks in each library entry).

## C. Details

- `details["guney-setts"]`: the granite-sett half of the lawn-to-Hamlin footpath (OSM way 708771294), observed in TM frames t00400000..t00417666: concrete slabs on the left, setts on the right (towards Hamlin). One opaque ribbon draped on the v18 ground (+0.012 m), 0.99 m wide, 37.7 m long. Render it like the 18A decals (polygonOffset -2/-8, receive shadows); not collidable.
- `details["chainlink-material"]`: chain-link material (ambientCG Fence003, CC0; RGBA + GL normal + ORM, tile 1 m) for the court fence by the passage café. The photos (r09, r10) show diamond chain-link on posts; the app draws vertical green bars. The fence is yours (infrastructure.ts), so this is only the material.

## D. Ground and stairs: findings for you (physics unchanged)

1. Dark lines across the cobbled square (r06, and app screenshot `eval19/app_stairs/s_square_curbs.png`). These are not texture lines. They are vertical faces where the app's support floors differ (the 18A ground follows your support functions exactly). The real square is one continuous sett surface. The steps are listed in `experiments/nextgen/work/v19/square_steps.json`: the main one runs (161.7, 57.0) to (188.8, 76.9), median 0.09 m, up to 0.71 m, with several 0.17 m steps around x 137-151, z 55-69. Suggestion: give the square one support floor (or blend the neighbouring floors over 1-2 m) in infrastructure coverage. Then I regenerate the visual ground from the new support query with ground18.py (one command) and rebake its lightmap.
2. Stair 162852684 (passage): app screenshots in `eval19/app_stairs/` (s_stair_top, s_stair_bottom). In the app the stair shows correctly through your terrain hole. There is a raised paving slab at its foot (left of the stair in s_stair_top) that comes from the same support-floor step pattern. The 18A finding stands: the collision ramp is up to 0.8 m below the visual terrain at x 196.3, z 76.1, which only matters if the terrain hole is smaller than the stair.
3. Hamlin west approach (r07): the raised slabs and the dark gap are the same support-floor steps; same fix as 1.

## E. Other observations for you

- Bench at the cedar square (r06): `painted_wooden_bench` stands on its end in the app (QA renderer with the same GLB is upright). It is probably the up axis or scale order in the evidence-item placement.
- HUD: `#hud`-style selectors don't hide the overlay panels in captures. A `?capture` flag that hides all UI would make photo comparisons exact.
- In the QA renderer the pipeline weeping trees and cypresses of `models/guney/plants.glb` were removed where the library replaces them, as your `plantMask` does in the app.

## F. Lighting

- New buildings: lightmaps baked with the 18A set-up (sun-free sky x 1.15, sun 2.8 #fff3df bounce only). Placeholders they replace were removed from the occluders.
- Ground lightmap: kept from 18A. The placeholders were already occluders there with the same footprints. Only the three service buildings got lower (9-12 m boxes became 3 m single storeys), which changes ground irradiance in a few square metres beside them.

## G. Compression

The app maps compressed variants by library id onto the master sha256 (production-compression.ts), so the 18A index would have served the old, uncorrected tree files for the v19 masters. `manifest.compression.step18.index` now points to `production/compressed/v19/compressed.json` (v18 entries kept, all tree ids incl. weeping_* and cedar_* pointing to v19 meshopt+KTX2 copies). Verified in the app: status PRODUCTION · BAKED INDIRECT, corrected foliage visible, production.test.ts 7/7.


Compressed runtime variants of all v19 tree files (windpack18 + gltfpack meshopt + KTX2): `experiments/nextgen/work/v19/compressed/` (`compression19.json`). 40 files go from 137.4 MB to 71.7 MB, wind data verified in every file, and the material extensions (diffuse transmission, specular) survive. Same packed-wind format as 18A (`COLOR_1` + `TEXCOORD_1` + `node.extras.windPivots`).

## Rendering answers

(empty: please write answers or questions here)
