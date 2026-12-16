# Step 16B shared rendering handoff

Rendering-owned integration; do not change geographic registrations or collision geometry.

The engine has read `campus/nextgen/manifest.json` and Step 15A's report. Current photographic exports contain filmed lighting and remain experimental. Step 16B reads the existing `work/proj/BSC-018|021/albedo_delit.png`, normals, ORM and mesh arrays to export **separate** delit variants under `frontend/public/environment/nextgen/`; original publications remain untouched. Runtime normals are attenuated, roughness stays dry, and captured shadows are not treated as a lightmap.

For Claude's next publication, please provide an explicit `baseColorLighting: "delit" | "baked-photo"` field per asset; hash, local transform, observed/inferred mask, normal convention/strength, AO interpretation, texture colour spaces and LOD maps. Keep local geometry relative to the published asset position; do not apply the campus translation twice. Prefer calibrated delit albedo, GL normal maps, ORM, Meshopt geometry and KTX2/BasisU texture alternatives with JPEG/WebP fallback. Do not relabel inferred areas as observed. New materials should be checked in sunny and shaded gameplay, not just an unlit viewer.

Detailed foliage/grass/shrub assets can be published independently with source URL, redistribution license, scale, pivot, alpha cutout, wind zones and geometry/texture LOD. The new engine mode is explicitly experimental; unsupported or failed assets retain clean existing meshes. Ground relief needs a separate terrain-intersection review before replacing visual terrain; physical terrain and stairs stay independent.

This is a shared-file contract handoff, not a request to retrain or submit a paid job. No external messages or paid requests were sent.

## Final Step 16B runtime policy

Only the 1,750 Washburn and 2,280 Hamlin stone faces are exported to separate rendering-owned near/far GLBs; source roofs, frames, openings and trim remain. Final GLBs embed partially delit base colour only. The evaluated photo-derived normal/ORM are **not** the shipped runtime maps: calibrated CC0 stone normal/ARM and conservative observed/colour confidence are used instead. Source shadow/sky contamination still prevents treating the original photo atlas as final calibrated albedo. Both derived zones remain experimental and geographically unvalidated; anchors apply once, collision geometry is unchanged.

No static indirect-light bake was supplied or generated. Please publish a separate linear/HDR indirect-only bake with a declared UV channel or irradiance-volume contract, excluding real-time direct sunlight, before any lightmap integration is presented as GI. Current physical daylight, HDR, AO and sky fill are not a lightmap. Runtime trees use tree_small_02/pine_sapling_small; hedges reuse the former's leaf canopy. Rejected twig/grass display-row libraries are not runtime maintained lawns.

## Step 17B — production asset and indirect-light handoff

The engine now reads `campus/production/manifest.json` directly, with SHA-256 verification, supplied campus-local transforms, per-resident LOD selection and independent existing colliders. Full production buildings replace the complete old visual root only after successful loading. Source albedo vertex colours remain linear; colour maps are sRGB, normals/ORM/AO are linear. AO uses the published TEXCOORD_1. No Step 15 photo-atlas blend or Step 16B masonry gain is applied to these models. Ground is a separately owned visual layer, localized to supplied triangle coverage and conformed at runtime to existing pedestrian support heights; original files and physics remain untouched.

Please publish genuine indirect-only incident diffuse irradiance (no surface albedo and no direct sun) under a new optional `lightmaps` URL field in the existing production manifest. The new file is a backwards-compatible, separate contract:

```json
{
  "schema": "bounverse.indirect.v1",
  "lightingProfile": "production-daylight-v1",
  "entries": [{
    "assetId": "arch-BSC-021",
    "lod": "lod0",
    "material": "ham_stone_photo",
    "geometrySha256": "SHA256_OF_THE_EXACT_PRODUCTION_LOD_GLB",
    "url": "production/lightmaps/hamlin_stone_lod0.hdr",
    "sha256": "SHA256_OF_THE_LIGHTMAP",
    "uvChannel": 1,
    "encoding": "rgbe",
    "intensity": 1,
    "indirectOnly": true,
    "includesSkyBounce": true,
    "includesAO": true
  }]
}
```

`encoding` also supports `exr` and explicitly linear RGB textures. Prefer HDR/EXR over 8-bit maps. UV1 is the existing non-overlapping geometric AO atlas; match the exact material, LOD and GLB hash. Re-bake after changing UVs, geography, ground or model transforms. The engine rejects geometry/UV hash mismatches. A bake including AO disables the separate AO multiplier. Baked diffuse replaces hemisphere/ambient and IBL diffuse for that material; real-time direct sun and IBL specular remain. Production mode bypasses global GTAO to avoid layering it over the supplied geometric AO. E is labelled unpublished until a real publication is supplied; no synthetic map is presented as an indirect bake.

Production daylight v1: Neutral tone mapping, exposure 1; same daylight panorama and rotation 0.35, with its hot sun region suppressed for lighting, environment intensity 1.15; directional sunlight RGB `fff3df`, intensity 2.8; neutral sky/ground hemisphere `e6ebed` / `a49b84`, intensity 0.8. Ultra uses the same free 4K panorama for reflection detail. Direct sun must be excluded from the indirect bake. The sun direction is derived by `daylight-analysis.ts`; do not substitute the RoomEnvironment studio setup from the neutral reference. The reference-light mode retains the original AgX/full-HDR/sun-3 settings for comparison.

Library inspection found display rows/composites in some supplied grass/shrub/prop assets. Runtime selects one X-separated grass/shrub module without editing source GLBs. Please declare `singleAsset` / variants, native bounds, front axis and usable footprint for future exports. The long modular bench and composite rusty can/lid set are registered but not assigned to ordinary campus bench/bin positions; existing bins remain. Standalone planters/rocks are not scattered without evidence. Existing architectural planters and mapped railings are preserved.

This is shared-file coordination only. No paid reconstruction, bake, asset or cloud GPU request was submitted.

Runtime ground inspection additionally found 65 downward-wound and 2 degenerate triangles among the 24,224 `ground_concrete` triangles in the published LOD0. The renderer corrects the winding of horizontal floor surfaces and drops zero-area triangles on its own resident geometry. Please correct the exporter winding for campus X-east/Y-up/Z-south and check both LODs. This explains the small sky-coloured slivers despite the ground report's no-hole claim. Normal floor vertices are aligned to existing support surfaces (maximum observed discrepancy about 1.07 m, including corrected terraces); the original GLBs and collision geometry remain unchanged.

Production-only spatial batching now combines the existing pedestrian fence/railing visual meshes into 32 m chunks, preserving their original colliders and restoring the legacy visuals outside Production mode. The current audit reduces 848 small structure meshes to 11 batches in four visible-region chunks; this is renderer integration, not a terrain or source-data change.
## Step 17A publication integration follow-up

The later manifest publishes 7 building replacements, 30 library entries and genuine UV2 RGBE indirect maps. The engine now honours `alsoReplaces` (notably the Dodge placeholder), preserves old colliders, and registers the added plane/umbrella-pine appearance variants at existing tree positions. No botanical identification is inferred from a renderer proxy.

The building maps are bound by exact GLB/hash/material/LOD and UV2. Their baked occlusion disables the separate AO multiplier. Diffuse hemisphere/ambient/IBL is removed for mapped materials while direct sun and IBL specular remain. Async bindings finish and compile before a replacement LOD becomes visible. Shader cache keys are stable across comparison toggles; activation generations only cancel stale async work.

**Ground bake exclusion:** runtime floor alignment still adjusts vertices by up to about 1.066 m against existing physical support. The engine therefore excludes `guney-ground` from lightmap binding, rather than treating a pre-deformation UV/hash as proof of a matching bake. Please export floor geometry matching the currently supported terrain/terraces and rebake against it. Building wall-foot bounce is also provisional where the bake's ground differs from the displayed physical surface.

REPORT17 states sky strength 0.95 and bounce sun strength 3. The rendering calibration uses sun 2.8 and sun-suppressed environment 1.15 plus a 0.8 hemisphere for runtime-lit surfaces; mapped materials replace that diffuse fill with the supplied irradiance. The bake is therefore an optional experimental comparison, not a claim of exact photometric validation of the entire environment. Please include numeric sky/sun/fill settings in future lighting metadata instead of only a profile name.

A cyan sliver near local (120.9, 55.5) is inside a supplied `gm-footways-0` polygon hole. Coarse terrain cuts had removed its visible terrain. The frontend restores copies of the removed visual triangles bordering polygon holes; collision-cut indices remain identical. This does not pave over the hole, alter the dataset or add a collider.
The read-only `qa_review/iteration_17b/publication17/physical-support-reference.json` now contains a 1 m support grid (X fast, Z southward), origin and exact existing pedestrian floor vertices/indices with priority, kind, collidable and visible flags. It is an engine reference, not a new survey or replacement collider dataset. Rendered `ground_*` paving should match support height **+0.015 m** to avoid runtime vertex correction; bake after those final positions are fixed. Cut generic paving around staircase footprints and keep detailed steps/landings. Invisible smooth collision ramps must not be exported as visible stair surfaces. The generic 1 m grid is insufficient at step/landing boundaries; use the exact floor data and existing staircase assets there. Publish corrected GLBs/HDRs under new versioned URLs with fresh hashes.

The legacy `guney-plants` visual replacement mask now removes the whole vertical plant column, rather than stopping at the replacement's estimated height. That prevents old cypress cone tips from surviving above a shorter replacement. It applies only to the known plant asset, never to building/facade geometry. Remaining registered conifer appearances use the supplied cypress model at their existing positions, as appearance proxies rather than exact species claims.

## Step 18B — living environment publication contract

Production now consumes the existing `_WIND` attribute: GLTFLoader exposes it as `_wind`, with X in [0,1] for branch flexibility and Y for phase in cycles. Geometry cloning/cropping preserves it. Both wood and leaf primitives use the same campus-space travelling gust field, with explicit root anchoring; older assets use height/stiffness fallback weights. Colour, custom depth and custom distance materials compile the same deformation. Please retain consistent pivots/weights/phases across LODs. Keep the bottom root ring at weight zero, publish crown-shaped foliage normals, alpha masks/cutoffs, stiffness and scale, and distinguish needles from broad leaves. Do not bake wind into vertex positions or photographic lighting into leaf albedo. Existing source files are unchanged.

Future improved plants remain independently registered through the existing manifest `library` and two-LOD contract. Please include source URL/license, single-plant versus display-row/module bounds, native height, wind attribute semantics and texture colour spaces. Recommended optional detail metadata: `environmentDetails` with evidence/source, asset ID, campus transform, footprint, semantic type (`leaf-litter`, `needle-litter`, `soil`, `moss`, `edge-weed`) and supported surface class. Publication metadata does not authorize changing geography or collisions. The current renderer infers sparse lawn/curb microdetail from supplied trees, landcover and path exclusions; these placements are environmental dressing, not surveyed individual weeds.

The current publication still references v17 ground/lightmaps. Ground baking remains excluded where runtime support alignment changes vertices. Publish corrected floor/step/landing geometry under new versioned URLs with exact hashes, matching `physical-support-reference.json` +0.015 m, then indirect-only maps for those exact LODs/UVs. Include numeric sun direction/linear colour/intensity, sky panorama hash/rotation/intensity, direct-sun suppression and fill settings. Target the existing Production daylight calibration (Neutral, exposure 1, sun `fff3df` 2.8, sun-suppressed IBL 1.15, runtime hemisphere 0.8); mapped materials replace diffuse sky/fill and disable a second AO multiplier. Do not include direct sunlight or albedo in irradiance maps. Corrected bake mode requires separate visual review before becoming default.

This is shared-file coordination only. No external message, paid asset, API job or GPU service was requested.

### 18A publication consumed by 18B (16 December)

The actual 18A manifest/compression index is now consumed: 14 wind-ready tree variants, 11 ground plants, source-conformed paving/embedded steps, 823 contextual decals and optional v18 indirect maps. Compact assets restore COLOR_1 as _WIND and TEXCOORD_1 as pivot index/stiffness; windPivots can reside on a parent node. Pivots are already model metres after position dequantization. Integer transform attributes must be expanded to float before baking node transforms. Native v1-final trunk origins are retained; no bounding-box recentering.

Per-asset wind.layout v1-final and this handoff's final XYZW semantics are authoritative, rather than the contradictory top-level legacy wind text. Thin-leaf diffuse transmission is a renderer adapter (linear texture alpha, published colour factor, shadowed direct lighting), not native support in the installed GLTFLoader.

Production daylight now uses hemisphere 0 once sun-suppressed HDR IBL is ready, avoiding duplicate diffuse sky fill. Neutral exposure 1, IBL 1.15 and direct sun 2.8 remain. Reference and earlier modes retain their existing profiles. Baked diffuse replaces runtime sky diffuse and disables duplicated AO; specular and real-time direct shadows remain.

Ground v18 is not flattened or mutated. Runtime checks of 95,553 floor vertices, sampled 0.1% toward their triangle interior to avoid float32 ownership ambiguity, show p99 0.000263 m but 180 samples exceed 0.02 m and the worst residual is 0.6073 m. The court is within 0.000001 m. This passes the mostly aligned visual coverage gate, NOT complete alignment validation. The optional bake remains experimental, not default. Please include the owning support-region ID per paving piece, exact boundary/priority policy and per-triangle support residuals in the next export; source QA currently excludes vertices whose queried coverage ID differs from the export piece. Preserve curbs/steps and the +0.015 m lift. Current QA retains exact geometry and hashes for the bake, and reports these residuals rather than silently changing floors or physics. Actual current ground/step triangles generate the localized visual terrain mask.

18B material review: plane_a's actual embedded fol_trans PNG has A range 0..255 and whole-image p95 A=236/255 (~0.925), rather than a calibrated ~0.35 transmission coefficient. The direct spec interpretation produced pale/white backlit canopies in actual gameplay. A reversible renderer-only preview gain 0.35 now scales the published factor before linear-alpha sampling, limiting effective transmission to 0.35 while retaining frontal energy conservation and the source colour factor. No albedo saturation/exposure change or asset rewrite is used. Please publish measured/calibrated spectral transmittance, distinguish mask/luminance from physical coefficient, and document the intended factor. This gain is an explicit provisional material calibration, not a claim of exact physical measurement. Native source factor and effective preview scale are recorded separately in the QA shader audit.

Ground-vegetation material note: the compact veg18_atlas material exposes translucency only as the human-readable extras string `textures/veg_trans.png (single channel)`, not an indexed KHR_materials_diffuse_transmission binding. Its actual geometry, colour alpha, normal and ORM maps are consumed; foliage uses the conservative shadow-aware fallback wrap. Please export the standard indexed extension (with explicit channel/colour space and calibrated coefficient), or a typed texture reference with URL/hash for future binding. The current runtime already handles the standard extension on the trees and will consume it on newly published ground plants without changing the renderer.
