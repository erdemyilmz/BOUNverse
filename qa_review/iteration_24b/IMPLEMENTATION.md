# Step 24B rendering audit and implementation

## Lighting and the court defect

The baseline Production daylight pipeline already separates a sun-suppressed HDR environment from the directional sun, uses Neutral/exposure 1 and disables hemisphere fill after HDR readiness. Its compatible baked-diffuse contract replaces sky diffuse rather than adding a second indirect term; authored AO is applied once, and Production bypasses global GTAO. Keep these decisions. The basketball/terrace defect did not justify a global colour, exposure, AO or shadow-strength adjustment.

The source ground GLBs carry normalized signed-byte normals. Runtime support-conforming and legacy paving grading call `computeVertexNormals()`. Accumulating area-weighted cross products in that integer attribute can overflow and reverse normals. A reproduction with an upward triangle of area 2–10 produces normal Y = −1; allocating a Float32 attribute before accumulation yields +1. `shading-normals.ts` corrects only runtime adapted ground shading. Positions, UVs, indices, source files and physical support are unchanged. Baseline shadow-disabled, neutral-material and normal-material captures, then the isolated correction, distinguish this from actual solar shadows and embedded photographic shading. Remaining slopes/creases are not flattened.

White court markings now use a rough lit material, rather than remaining bright white in darkness. The existing foundation contact treatment, sunlight and material reflection parameters stay; the controls did not support arbitrary stronger contact/AO. No new global post-processing or full-scene reflection pass was added.

## Atmosphere and water

`aerial24.ts` integrates exponential density along the camera-to-surface path, relative to the existing −101.118 m sea datum. Separate illustrative Rayleigh (8 km scale height) and aerosol (650 m) terms operate in linear light, with a short campus exemption and a restrained forward scattering term. Material hooks replace their original uniform fog contribution, avoiding double fog. Terrain, buildings, vegetation, geographic context and water share horizon colour, period and solar direction. These are motivated rendering coefficients, not measured Istanbul weather or a volumetric multiple-scattering solution. Analytic sky / sun-free cached PMREM remain in use; day HDR lighting stays unchanged.

Water retains the eight differently oriented, footprint-filtered normal bands, Fresnel dielectric response, sun highlights and source shore mask. The existing reflection is limited to sky/geographic context/vessels, throttled and preset-sized; local campus/grass are excluded. No full-resolution reflection or additional scene capture was introduced.

`wake24.ts` replaces straight boat-attached trails with bounded world-anchored foam parcels stamped at the actual simulated stern positions. Turning ships leave their previous trail behind. Parcels spread laterally with age, decay over 40 seconds, reject route-wrap jumps and obey 48/96/192/288 Low/Balanced/High/Ultra budgets. A small decaying geometric crest displaces the foam surface, and a localized hull/bow shader response remains. This is visual displacement/wake approximation, not a fluid simulation, bathymetric wave system or tessellated displaced ocean. Existing maritime routes, safety checks, traffic and physical water boundaries stay unchanged.

## Night and sampler constraints

Exposure remains 1. A bounded pool of two Low / four other local spotlights follows evidence-tagged fixtures and separately labelled inferred facade mounts near verified pedestrian anchors. The pool retains assignments with hysteresis and fades to zero before relocating a light. Only one High/Ultra practical casts a shadow. The night profile has an illustrative moon-direction key and a matching sky disc; the disc is excluded from PMREM capture. Neither lunar photometry nor actual campus lamp output has been measured. The lighting settings are plausible illustrative scenarios, with provenance exposed in snapshots; fixture metadata is requested from Claude.

The first night shader probe exposed the existing grass material's 16-fragment-sampler ceiling. `surface-pack24.ts` packs the **existing** grass AO red and roughness green into one runtime RGBA texture and aliases the GLSL AO sampler to roughness. Original data channels, scales and owned source textures remain. No publisher texture is edited. This recovers one sampler for the practical shadow without dropping grass detail. Reallocation disposes the initial GPU allocation before replacing image dimensions. Other source material maps and KTX2 ownership rules are preserved.

Unlit lawn and some facades remain dark; local lights do not imply full-campus night coverage. Source textures with embedded shadows, missing interior geometry and absent verified fixture assets remain limitations. Avoid a global exposure increase to hide them.

## Vegetation and spatial performance

The Step 23 publication was already materially batched: selected published LODs, 4 km material cells, 1 km crown cells, canonical texture/UV normalization and shared materials. Step 24 adds a coarse bounded cell hierarchy ahead of existing per-mesh frustum tests. Its union includes both gameplay and the last water reflection camera plus 250 m overscan. This is frustum culling, not an occlusion system or general offshore adaptive streaming. One canonical city texture upload per RAF moves upload work into progressive preparation; source scenery remains visible until the replacement is ready.

Native instanced campus trees retain the resident LOD until its requested replacement is ready, then use a stable world-anchored 0.8 s coverage transition. Colour, depth and distance passes share transition/time/root information and existing wind deformation. Shadow coverage falls away over the existing preset-dependent near caster range. Instance matrices are rewritten only when group membership/transition identity changes. Existing geometry, root/pivot decoding, transmission calibration, culling and residency/disposal remain.

The optional `impostor24.ts` consumer accepts an explicit albedo atlas/physical size/root/frame/alpha contract, interpolates adjacent azimuths and shares observer/billboard/wind transforms across colour/depth/distance passes. It generates no atlas or replacement vegetation. Without the actual 24A publication this remains a prepared integration path, not a claim that woodland silhouettes have been replaced. Existing v23 crowns stay active.

`getRenderDiagnostics()` is developer-only resource accounting: unique geometry/instance buffers and material/custom-uniform texture storage estimates, renderer calls/triangles/programs and the water target estimate. Browser heap is sampled separately. These figures are **not** driver VRAM telemetry; padding, targets/caches and actual upload residency differ.

## Ownership, future assets and rollback

The owner confirmed provisional `frontend/public/campus/production/distant/v24/`, with expected `ENVIRONMENT_HANDOFF_24A.md`, `VEGETATION_HANDOFF_24A.md`, `PERFORMANCE_ASSETS_24A.md` and `GEOGRAPHIC_EVIDENCE_24A.md`. Until the actual manifest and handoffs exist, the renderer-owned `environment/24/registry.json` remains unpublished/activation false. A future pin must validate bytes/hash and undergo contract review. Directory existence alone never activates a publication or disables v23 fallback.

Shared handoff requests cover immutable asset hashes, explicit mesh/impostor/material categories, v1-final wind/root metadata, evidence-tagged fixtures and exact geometry/UV/bake compatibility. No new replacement environment assets, paid services, source reconstruction work or publisher file edits belong to this integration. Night emission and wake geometry are reversible runtime rendering, independent of colliders.

`legacyRendering24=1` restores Step 23 rendering paths for controlled comparison. Public `pages` builds do not activate Step 24. Existing gameplay, modes, presets, Rapier support, boundaries and deployment inputs are preserved. This work is local and uncommitted; do not bulk-stage, reset or discard the shared dirty tree.

## Final 24A integration supersedes the earlier pending-publication notes

The actual package became available under production/env/v24 during continuation on 21 December. Read QA_REPORT.md and the final section of NEXTGEN_RENDERING_HANDOFF.md for the implemented/verified state. environment24-assets/vegetation/buildings/props/terrain.ts plus environment24.ts implement independent ready-before-replace layers, verified loading/sharing, bounded cell batches, rooted wind/LOD, actual furniture/emitter poses, safe terrain coats and clean v23 fallbacks. The final evidence is final24/, walk-final24/, mode-final24.json and video-*-final/. No source-generation command or original asset was edited/run. The two extra integration regressions cover model-space pivot restoration after dequantization and shader-callback restoration after material cloning; the final unit count is 107.
