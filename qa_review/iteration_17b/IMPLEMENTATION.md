> This document describes the initial 16A integration. The current 17A extension and genuine building bake results are in QA_REPORT.md and the root NEXTGEN_RENDERING_HANDOFF.md. Ground lightmaps remain excluded after runtime deformation.

# Step 17B production integration

15 December 2026, Europe/Istanbul. This implementation reads the actual `campus/production/manifest.json`, rather than substituting Step 16B masonry derivatives. The asset inventory is 60 GLBs / 186,539,508 bytes: four buildings, one ground publication and 25 library entries, each with two LODs. Full SHA-256, size and GLB-v2 validation is recorded in `asset-audit.json`.

## Ownership and loading

`ProductionWorld` owns only visuals. It applies each building's published position/rotation/scale once; absolute-campus ground stays at the origin. A failed or unready replacement retains the original architectural visual. Detailed Gates Hall and unrelated buildings remain in the existing renderer. Original Rapier colliders, staircase ramps, terrain and boundaries are never constructed or changed by this owner.

Fetch/decode concurrency is two. Building LOD uses distance plus six-metre hysteresis, with different quality distances. Ground has its own LOD and release policy. Only selected local library variants are fetched; unused remote LODs are disposed after their grace period. Production does not load the old Step 16B masonry texture atlases. Turning around does not change the world representation. Moving beyond production coverage restores existing visuals.

Production-only structure batching merges copied fence/railing/infrastructure geometry into 32-metre spatial chunks; source meshes, buffers, materials and physics survive unchanged. Visibility is reversible on mode exit. Shader/material ownership is separate from the original NextGen furniture adapter: this avoids duplicate wood shader declarations during repeated mode changes.

## Ground and pedestrians

The publication includes all 14 listed staircase visuals. Its normal floor vertices are sampled against the existing pedestrian support surfaces, with a limited reversible vertical correction. Authored steps remain visible over the existing collision ramps. Coverage suppression uses actual horizontal floor/stair triangles, with an eroded mask; physical terrain never disappears. Sports-court markings remain visible with a small visual depth offset.

The source LOD0 concrete mesh contains downward-wound and zero-area triangles. `production-ground.ts` repairs horizontal floor indices on resident copies and recomputes normals. Exact runtime repair counts, alignment changes and unresolved vertices are in capture state. Source GLBs are not rewritten. These corrections require the existing physical terrain, and are not an assertion that the publication's original ground is universally correct.

## Environment placement

All 25 library entries are registered and integrity checked. Fifteen types receive evidence-supported placements; the rest remain available for future explicit placement, not randomly scattered. Library dimensions were inspected before instancing. Some supplied files contain display rows or composite objects, so grass/shrub rows use a runtime single-module crop with original UVs. Native bounds and selected bands are exposed in diagnostics.

The existing 78-item Güney Meydan placement file is copied without edits under the rendering-owned environment directory. It retains observed/calibrated/estimated provenance and route clearance nudges. Existing tree positions, café sets, benches, lamps and shrub beds drive replacements. Conifers/umbrella appearances without suitable equivalents retain existing visuals. Sparse ground accents only occur on confirmed lawn. Furniture replacements use a local asset-ready/distance ownership rule, preserving clean legacy fallback elsewhere. Unsuitable long modular benches and the rusty can/lid composite are not forced onto ordinary bench/bin positions. Standalone rocks and planters are not scattered without evidence.

Dense curved grass blades supplement the actual library vegetation. A spatial broad phase excludes paths, courts, buildings and pedestrian surfaces. Near/far vegetation is instanced and distance/frustum culled, with subtle configurable wind. Soil patches and fallen leaves reuse the existing licensed detail system.

## Lighting and materials

Production preserves the published sRGB albedo, linear vertex colour, normals, roughness and UV1 geometric AO. It does not reuse Step 16B confidence masks or apply a blanket albedo gain. Explicitly named glass/glazing materials receive physical dielectric reflections; dark openings are not automatically converted to glass. Texture anisotropy is 2 / 8 / 16 / 16 for Low / Balanced / High / Ultra.

C is full production under the prior engine lighting. D uses Neutral tone mapping at exposure 1; sun-suppressed HDR diffuse/reflection lighting plus a separate matched directional sun, a neutral sky/ground fill and restrained atmospheric density. The original HDR sky/background remains independent and unmodified. D floors enforce dry roughness rather than bright wet-looking highlights. C retains source material response. Production bypasses screen-space GTAO because the source already supplies building-plus-terrain geometric AO.

REPORT16's neutral screenshots use RoomEnvironment studio illumination without the outdoor sun. They establish material intent but are not an outdoor exposure reference. The app's prior AgX mapping, cool sky contribution and simultaneous HDR sun/directional sun can flatten/shift those same materials. D changes illumination distribution and tone mapping; it does not simply increase exposure or saturation.

Ultra is optional. It uses an 8192 shadow map where supported, finer contact footprint, longer detailed vegetation distances, denser grass and closer retention of building LOD0. Only Ultra production requests the free 4K version of the same CC0 HDR sky. Low and Balanced retain their smaller shadow/vegetation budgets. First-use HDR decode and PMREM generation can still cause a stall; see actual interactive frame-time tails rather than only warm FPS.

## Genuine indirect illumination

`production-lightmaps.ts` implements the strict `bounverse.indirect.v1` contract appended to `NEXTGEN_RENDERING_HANDOFF.md`. It verifies exact GLB/UV and texture hashes, material/LOD names, linear irradiance and UV channel. HDR/EXR are supported. Baked diffuse replaces ambient/hemisphere/IBL diffuse; direct sunlight and IBL specular remain. A bake containing AO disables the separate AO multiplier. Wrong geometry/lighting profiles, direct-light bakes and sRGB irradiance are rejected.

E is never presented as a completed bake while the publication is absent. A future `manifest.lightmaps` reference is loaded on demand; selecting E refreshes the manifest, so a genuine later publication needs no renderer rewrite. Re-bake after any geometry or UV changes. No paid or fabricated bake is submitted.

## Distant context and licensing

Production water uses dielectric Fresnel, the existing HDR and derivative-limited multi-scale wave normals. The original terrain/collision world is untouched. Opposite-shore visual buildings follow 4,287 OpenStreetMap footprints fitted to the existing distant Copernicus terrain. Heights/roofs/colours and 2,526 canopy locations are generally inferred. This is approximate visual scenery, not a digital twin or navigable opposite shore. The original OSM extract, query/date/hash and ODbL credit accompany the derivative. Existing westward context remains outside mapped coverage.

Sources and licenses: `frontend/public/environment/production/SOURCES.md`, the unchanged production `LICENSES.md`, `scenery-source.json` and `sky-ledger.json`. Project photographic/building assets are not relabelled CC0. No paid assets, APIs or cloud GPU services were used.

## Continuous-traversal performance correction

Initial high warm FPS hid repeated traversal hitches: local visibility changes rebuilt floor/prop clipping materials. Production now keeps per-root mask materials resident, updates stable bounding/height uniforms, and releases only masks belonging to an unloaded root. A coverage-enabled uniform restores original visible ground when production ground is released. The old successful route trace is retained under attempts/material-rebuild-hitches for timing comparison; it is not the final benchmark. A/B baseline screenshots remain frozen because their code is unchanged; C/D are recaptured after this production-only optimization.
