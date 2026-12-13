# Environmental rendering, iteration 06

Rendering ownership: frontend/src/environment-*.ts, frontend/public/environment/, and the offline authoring tools under frontend/scripts/ and frontend/tools/. Campus data, geographical transforms and reconstruction source files are inputs only.

## Materials

All PBR maps are served locally. Albedo/leaf images use sRGB; OpenGL normals, roughness and AO use linear data. Dry-surface roughness retains the source variation with a calibrated matte range (lawn 0.82–1.0, asphalt/concrete 0.8–1.0, stone/cobble 0.68–1.0) to avoid broad HDR sun glints. Ground and paving use dominant-axis world projection measured in metres, not stretched per-mesh UVs. This also textures zero-UV source stair meshes without moving their vertices. GLBs that omit normals receive an in-memory normal attribute; position/index buffers and colliders are untouched.

| Surface | Asset | Repeat size | Maps |
| --- | --- | --- | --- |
| Lawn | ambientCG Grass004 | 1.4 × 1.4 m | Color, OpenGL normal, roughness, AO |
| Lawn macro variation | Poly Haven aerial_grass_rock | 15 × 15 m | Color contribution at 12%, plus broad low-amplitude tint variation |
| Cobblestone | Poly Haven cobblestone_floor_01 | 1.5 × 1.5 m | Albedo, OpenGL normal, packed AO/roughness/metallic |
| Stone pavement | Poly Haven stone_tiles_02 | 2 × 2 m | Same PBR set |
| Asphalt | Poly Haven asphalt_02 | 3 × 3 m | Same PBR set |
| Concrete | Poly Haven concrete_floor_02 | 2 × 2 m | Same PBR set |

Existing path types select finishes: roads/service → asphalt; footways/steps → stone; path/track → cobblestone; pedestrian/concrete → concrete. These are configurable rendering defaults, not surveyed surface identifications. No path route, width, stair mesh or footprint is changed. The published landcover texture remains the spatial mask; its green classes receive lawn detail and its hard surfaces receive stone/asphalt detail. The source texture is never rewritten.

## Vegetation

The original sphere/cylinder crowns, cone LODs and empty 190 m levels are removed. Six locally authored GLBs use EZ-Tree 1.1.0's MIT branching geometry and licensed alpha foliage: two broadleaf, two flattened umbrella-pine-like and two conifer appearances. They are reusable tree models, not photographic reconstructions. Botanical names used by the generator identify source presets/textures only. Unknown campus records receive deterministic appearance variety; no actual species identification is claimed.

All supplied plant positions remain exact. Existing independent 1.5 m-half-height, 0.28 m-radius trunk colliders are retained, including the existing shrub collision policy. Visual orientation, tint and scale vary deterministically by ID. No new trees or scatter positions are added.

Instanced batches share geometry/materials per model and LOD. Near models have branching trunks plus alpha-tested leaves (9,760–15,532 triangles). Mid models keep the branch skeleton and canopy boundary/tip cards while thinning interior foliage. Distant models use eight azimuth views plus a canopy view, baked from the same models; no cone substitution. Screen-door bands partition pixel coverage during LOD transitions. Canopy impostors support aerial inspection. Far visibility fades into atmospheric haze between 620 and 760 m instead of abruptly disappearing at 190 m. Billboard silhouettes are view-sampled approximations and cannot reproduce full geometry parallax.

Authoring is offline and optional at runtime: from frontend run `node scripts/build-environment-trees.mjs`, then use `qa_review/iteration_06/bake-impostors.mjs` with the existing Vite server. The shipped runtime loads the generated GLBs/atlases and does not import the tree-generator library.

## Lighting and presets

A CC0 Poly Haven partly cloudy HDR sky supplies the visible sky and PMREM image-based illumination. A warm directional sun and restrained hemisphere fill produce directional/ambient separation; fog provides perspective at a lower density than the original heavy haze. The sun uses an approximate 48-degree daylight elevation, not a claim about campus date/time or exact captured weather.

| Preset | DPR cap | Shadows | Shadow size / half-width | Full / mid tree distance | Anisotropy | Contact AO |
| --- | ---: | --- | --- | --- | ---: | --- |
| Low | 1 | Off | 1024 / 40 m configured | 24 / 85 m | 2 | Off |
| Balanced | 1.5 | PCF soft | 2048 / 55 m | 42 / 130 m | 8 | On |
| High | 2 | PCF soft | 4096 / 85 m | 65 / 190 m | 16 | On |

`qualitySettings` and `EnvironmentLighting.setQuality` are the sole policy for startup and settings changes. This fixes QA-13: initial Balanced and reselected Balanced now use identical shadow sizes/frusta. The target is snapped in texel-sized steps to reduce shadow crawling. Nearby model/alpha foliage cast normal directional contact shadows; far impostors do not cast shadows. Material AO maps supply micro-occlusion. A subtle footprint/trunk proximity raster modulates ground indirect light near contacts; it is an approximation, not screen-space/global-illumination AO.

The renderer stays on its existing forward path. No scene override depth pass, SSAO composer or tone-curve post-effect is applied to the Gaussian Splat. This avoids treating transparent Gaussians as ordinary opaque depth geometry. Shared exposure and neutral daylight surroundings improve consistency, but baked SH0 photographic appearance cannot be relit and still differs from procedural lighting.

## Compatibility and ownership

Native SPZ decoding, accepted transforms, region bounds/view validity, reversible outlier filtering, ground confidence clipping and clean fallback policy are preserved. The reconstruction material wrapper composes the original material callback so environment PBR and localized reconstruction ground suppression work together. No source SPZ/GLB edits, schema changes, paid API calls or additional captures are involved.

Material/texture caches are rendering-owned and disposed when a world is replaced. Streamed stair materials share the cache and are not destroyed when an individual stair chunk unloads. Vegetation models share textures and use instanced draw batches. Environment state and renderer draw/triangle/resource counters are available in the existing diagnostic `getState().environment`.

Source URLs, authors, licenses and download hashes are recorded in [the asset manifest](../frontend/public/environment/sources.json); redistribution notices are in frontend/public/environment/licenses/. See [iteration 06 QA](../qa_review/iteration_06/REPORT.md) for matched images, all-preset measurements and remaining limits.

