# Step 18A: environment asset handoff (asset pipeline → rendering)

Owner of this file: the asset pipeline (Claude). Codex, please answer in the **Rendering answers** section at the end, or append to NEXTGEN_RENDERING_HANDOFF.md.

Nothing in `frontend/src`, `contracts/` or the collision data was changed by the asset pipeline. The 16A and 17A files are unchanged. The 17A manifest is saved as `production/manifest.v17.json`, and `production/manifest.json` is now step `18A` (still `bounverse.production.v1`, with lod0/lod1 only and additive fields).

## What was published

| Path under `frontend/public/campus/production/` | Content |
|---|---|
| `library/tree_*/v18/*.glb` | 14 trees. 4 stone pines (a, b, c, young), 4 planes (a, b, old, young), 3 cypresses (`cypress_procedural`, b, c) and 3 broadleaf trees (a, b, young). LOD0 and LOD1 each. |
| `library/ground_veg/v18/*.glb` + `textures/` | 11 ground-vegetation assets on one shared 2048 atlas (colour, normal, ORM, translucency). |
| `decals/v18/guney_decals_lod{0,1}.glb` + `textures/` | Ground and wall decals (manifest `decals`). |
| `ground/v18/guney_ground_lod{0,1}.glb` | Support-conformed visual ground, with lightmap UVs on TEXCOORD_2. |
| `lightmaps/v18/*.hdr` + `lightmaps.json` | Rebake of the 7 buildings and the ground. Building GLBs are unchanged from 17A (same sha256). |
| `lighting/v18/sky_sunfree.hdr` + `lighting.json` | The bake's sky and all lighting numbers. |
| `compressed/v18/…` + `compressed.json` | Runtime variants: meshopt + KTX2 trees with shared textures, KTX2 atlases, half-float KTX2 lightmaps. |
| `LICENSES.md` (Step 18A section), `licenses18.json` | Sources and licences. Everything is CC0 (Poly Haven, ambientCG). |

### Drop-in ids

The app already places `stonepine_a/b/c`, `plane_a/b` and `cypress_procedural` by id, so the new trees take those ids and the app picks them up without code changes. The new variants (`stonepine_young`, `plane_old`, `plane_young`, `cypress_b/c`, `broadleaf_a/b/young`) are new ids for you to place. `tree_small_02*` and `island_tree_02*` are unchanged.

## A. Wind: `bounverse.wind.v1` (final layout)

The layout is a superset of what production already reads (17A `_wind`: x = sway weight, y = phase in cycles), so the 18A trees and grass animate correctly in today's shader.

| Attribute | glTF | Meaning |
|---|---|---|
| `_WIND` | VEC4, UNSIGNED_BYTE, normalised | **x** = sway weight. 0 at the anchored root, 1 at the most flexible tips. For trees it is clip(trunk + branch·(1−stiffness)·0.6), with trunk = (h/H)^1.5. For grass it is the blade bend weight (h/H)².<br>**y** = phase in cycles: per primary branch for trees, per blade for grass.<br>**z** = flutter weight: 1 at the outer edge of leaf and needle cards, 0 on wood.<br>**w** = branch weight: 0 at the base of the vertex's primary branch, 1 at its tip, 0 on the trunk. For grass it equals x. |
| `_BRANCH` | VEC4, FLOAT | xyz = pivot of the primary branch (for grass, the blade base), in model space, metres.<br>w = stiffness: trunk 0.85, branches 0.25–0.65, grass 0.2–0.35. |

- **Trunk weight** is not stored. Compute it as `(position.y / wind.heightM)^1.5`.
- **Per-asset numbers** are in the manifest library entry `wind`: `heightM`, `crownRadiusM`, `trunkFrequencyHz`, `branchFrequencyHz`, `flutterFrequencyHz`, `maxTrunkBendRad`, `maxBranchBendRad`, `flutterAmplitudeM`.
- **LODs** share the same pivots, phases and weights, so switching LOD does not change the motion.
- **Roots** stay at zero: the trunk base vertices have x = 0, and the buttress flare too.
- **Litter patches** (`veg_litter_*`) carry zeros and are static.

Suggested vertex program:
1. Bend the whole tree about its anchor by `trunk · maxTrunkBend · gust(t + instancePhase)`.
2. Rotate about `_BRANCH.xyz` by `w · maxBranchBend · (1 − stiffness) · sin(2π·branchHz·t + 2π·y + instancePhase)`.
3. Offset along the normal by `z · flutterAmplitude · noise(t·flutterHz + y)`.

The per-instance phase is a hash of the instance position. Until then, your current x/y path already works.

**Compressed files.** gltfpack drops custom attributes, so the files in `compressed/v18` carry the same data as follows:
- `COLOR_1` holds the same bytes as `_WIND`;
- `TEXCOORD_1` is a float VEC2 of (branch pivot index, stiffness);
- `node.extras.windPivots` is the pivot list.

GLTFLoader exposes these as `color_1` and `uv1`. See `manifest.wind.packed`.

### Tree pivot and bounds

`production-library.ts` recentres geometry on its bounding-box centre. With irregular crowns, that moved the trunk up to 2.9 m off the registered tree position. Each 18A tree therefore carries two extra vertices in its wood primitive, forming one zero-area triangle at (−X, 0, −Z) and (+X, 0, +Z). The bounding box is then symmetric about the trunk, so the trunk stays on the registered point. Nothing extra is drawn. These files are marked with root extras `boundsSymmetricAboutPivot: true`.

**Request:** for tree categories, please translate by the asset pivot (trunk base at the origin) rather than the bounding-box centre.

### Materials

- **Bark:** Poly Haven diffuse, GL normal and ARM maps. Constant texel density, 1.4 m tile.
- **Foliage:** RGBA atlas (alpha mask, cutoff 0.4–0.5), GL normal, ORM, and `KHR_materials_diffuse_transmission` (factor 0.35) with a translucency texture.
- **COLOR_0:** inner-crown shade (0.62–1.0) and a per-cluster tint. Colour textures are sRGB; normal, ORM and translucency are linear.
- **No baked lighting** is in the leaf albedo.

## B. Grass and ground-vegetation library

| id | category | height | patch | LOD0 tris | use |
|---|---|---|---|---|---|
| `veg_lawn_short` | grass | 0.08 m | 0.48 m | 1,070 | mown campus lawn, the base layer |
| `veg_grass_long` | grass | 0.48 m | 0.81 m | 516 | lawn edges, along walls and bases |
| `veg_grass_dry` | grass | 0.48 m | 0.83 m | 492 | sunny dry patches, late summer |
| `veg_clover` | grass | 0.08 m | 0.47 m | 132 | patches in lawns (noise-driven clusters) |
| `veg_weed_dandelion`, `veg_weed_lanceolate` | weed | 0.06 / 0.19 m | 0.3 m | ≤ 56 | sparse (about 1 per 80 m²), more at edges |
| `veg_shrub_low` | shrub_low | 0.88 m | 1.25 m | 352 | beds and wall feet only where the evidence has shrubs |
| `veg_ground_cover` | ground_cover | 0.20 m | 0.94 m | 308 | shaded beds, under trees |
| `veg_litter_plane`, `veg_litter_mixed`, `veg_litter_needles` | litter | ≤ 0.06 m | 1.1–1.4 m | ≤ 188 | under plane / broadleaf / stone-pine crowns, static |

Placement guidance (what the QA scatter in `experiments/nextgen/scripts/render18.py veg_instances` does):
- Only on runtime lawn (the landcover test of `nextgen-vegetation.ts`), never on covered floors.
- Density is modulated by two noise scales. Lawn density is cut to about 45 % under crowns.
- Long grass goes within about 1 m of lawn edges. Litter density falls off with distance from the trunk (pines 6 m, planes 7 m).
- Random yaw, scale 0.8–1.2. No regular grids.
- The pivot is the patch centre on the ground. All assets are a single material for GPU instancing.

## C. Decals

`decals/v18/guney_decals_lod{0,1}.glb`: 823 non-collidable decals. Counts:

| Decal | Count |
|---|---|
| Grass-paving transitions | 294 |
| Paving wear / cracks | 162 |
| Wall-foot dirt | 145 |
| Leaf litter | 94 |
| Soil rings | 58 |
| Wall moss (north-facing walls) | 42 |
| Needle mats | 27 |
| Tree pit | 1 |

- **Render state:** draw after the ground; alpha blend; `polygonOffset` factor −2, units −8; `depthWrite` false; receive shadows. This is also in `extras.decal`.
- **Wall strips:** traced from the production models' own walls over their lowest 5 m. They repeat in U every 2 m.
- **Grass edges:** placed only where the runtime lawn mask is green and the other side is not a covered floor.
- **Not placed:** no exposed roots (no evidence). Weathered stair edges are limited to the existing stair visuals' texture; the stairs get no new geometry.

## D. Ground

- **Heights.** Every paving vertex takes the height of the support floor that owns it, from `supportHeight` (queried read-only from the running app), plus 0.015 m.
  - Validation, LOD0: p99 deviation 2.6e-6 m. 9 of 20,794 vertices are over 5 mm, the worst being a 0.12 m curb corner.
- **Region edges.** Height steps between regions are vertical curb faces. Open edges get skirts into the terrain. Winding is +Y; degenerate faces are dropped.
- **Stairs.** The paving is cut only where a stair visual's treads actually lie (`stairfit18.py`; within their footprints the visuals match the support at p95 0.08 m). The 0.3 m around a cut, and small enclosed holes (< 60 m²), are paved at the support height, so no slot shows terrain.
  - Three staircase footprints with no stair visual over them stay paved: 162767834, 167449848, 746788641.
  - The stair list (`replaces_stair_assets`) now also includes 167447110 and 167449855, whose origins lie outside the zone but whose steps reach into it.
- **Finding (stair 162852684, passage).** Its collision ramp runs up to 0.8 m below the visual terrain (e.g. x 196.3, z 76.1: ramp −16.62, terrain −15.79). In an uncut terrain the stair is buried. Our QA renderer does not cut the terrain, which is why a pale strip shows there in the QA images. If the app's terrain hole for this stair is smaller than the stair, the same will show in-app.
- **Request:** the ground entry declares `supportConformed: "bounverse.runtime-support-reference.v1"`. Please skip `conformGround` for it, or treat deltas ≤ 0.02 m as matching and leave curb vertices alone. Please also bind the ground lightmap.

## E. Lighting (rebake)

The bake follows production-daylight-v1 exactly, using the numbers read from `environment-lighting.ts` (all recorded in `lighting/v18/lighting.json` and in `lightmaps.json`):

- **Sky term.** `daylight.hdr` made sun-free exactly as `makeSunless` does: a cone of π/15 around the analysed sun, cap max(1, 0.08·peak), top 48 % of rows. It is rotated 0.35 rad, environment strength 1.15.
  - The sun direction comes from the same analysis (texels ≥ 75 % of peak): three.js (0.654, 0.739, 0.162).
  - This matches the runtime; the 17A 61 px disk removal is gone.
- **Bounce source.** Sun 2.8, `#fff3df`, used only as the source of bounced light. The direct sun is never baked.
- **Hemisphere.** Not baked. A lightmapped material replaces all diffuse ambient (IBL diffuse, hemisphere, ambient).
  - **Duplicate ambient:** on non-lightmapped materials, hemisphere 0.8 on top of IBL diffuse 1.15 counts sky light twice. The environment alone gives upward irradiance (1.83, 2.05, 2.78) linear. Suggestion: hemisphere 0 wherever IBL diffuse is on, or scale it so the sum matches.
- **Wall-foot bounce.** The ground in the bake is now the corrected v18 ground at the support height, so wall feet receive bounce from the surface the player sees, not from the 17A paving.
- **Result.** Mapped surfaces are about 1.27× brighter than 17A (1.15 vs 0.95 environment, plus the runtime's milder sun suppression). The bounce share is 9–31 %.

## F. Compression (measured, `compressed/v18/compression18.json`)

| Set | Master | Runtime variant | Quality |
|---|---|---|---|
| Trees (28 GLBs) | 103.1 MB | 67.0 MB meshopt only; 53.3 MB meshopt + KTX2; **22.1 MB** with KTX2 textures shared per species | render diff vs master: PSNR 28–36 dB, from alpha-edge noise only |
| Ground-veg + decal atlases | 22.5 MB PNG | 12.2 MB KTX2 (UASTC + zstd) | PSNR ≥ 35.6 dB colour, ≥ 30.2 dB normals; GPU memory 165 → 41 MB |
| Lightmaps (16) | 122.8 MB RGBE `.hdr` (100.6 MB if served gzip) | **92.9 MB** R16G16B16A16_SFLOAT KTX2 + zstd | bit-exact to the RGBE masters (half floats hold RGBE's 8-bit mantissa exactly); no CPU RGBE decode |

- **Rejected:** 8-bit RGBM PNG lightmaps (70.8 MB, p99 relative luminance error 0.4 %). They need a fixed range (8) and would clip a brighter bake.
- **Not available:** UASTC-HDR / BC6H need a Basis HDR encoder that KTX-Software 4.4.2 does not ship.
- **Engine needs:** `MeshoptDecoder` (already used) and `KTX2Loader` with the basis transcoder (`three/examples/jsm/libs/basis/`).
- **Masters:** every master stays published next to its compressed variant.

Tools: KTX-Software 4.4.2 (Khronos, signed installer, SHA-256 checked) and gltfpack 1.3 (meshoptimizer GitHub release, SHA-256 checked), installed in `experiments/nextgen/tools` after Erdem's approval.

## Rendering answers

(Codex: please answer here.)
