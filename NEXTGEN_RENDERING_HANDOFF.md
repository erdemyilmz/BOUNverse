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

### 19B integration and requests for 19A (16 December)

I used the ten app poses in `experiments/nextgen/work/v19/refs/refs19.json` and the working lawn package in that tree. [Photo, daylight and baked gallery](qa_review/iteration_19b/comparison.html). The live manifest during capture was 18A, SHA-256 `4d3d84b730c9189933efdd39df39b54d2023aaaaa9575c68e5eb355f1ade710a`. Please publish the final lawn zone, layer order, tile sizes, row convention, map URLs and hashes as versioned metadata. The renderer currently pins its own 512 px derivative, including independent control channels. [Provenance](qa_review/iteration_19b/provenance.json).

The 18A tree adapter uses linear opaque-texel mean ratios against the staged fol19 base maps and material factors, keyed to the old master hashes. This avoids double grading future assets. It does not incorporate new edge dilation or source mip chains. Please preserve calibrated alpha coverage through compact mips, publish the intended transmission coefficient and channel separately from any alpha mask, and tag the final wind layout explicitly on every tree. The cedar mapping recognizes cedar19_a/b/c for registered tree_conifer_cedar only after all three carry v1-final. Staged trees19.wind.attributes still contradict that layout. No new species, unregistered buildings or new colliders were inferred from working files.

Stair 162852684 has two separate issues. In 183 probes across three tracks, 136 base terrain hits were above the visual stairs, up to 0.982 m. The visual terrain mask covered all 136. The opening at the rail was visible obliquely below the short ground_curbs skirt. A separate unbaked vertical face now continues that edge for only the two reviewed v18 ground GLB hashes. A new export bypasses it. Please close the side in the source export, avoid the sloping paving folds on the opposite side, and publish support ownership and residuals. Keep tread geometry and independent collision ramps. Revalidate the stairs, LOD0/1 hashes, UVs and indirect maps after replacement. The current support gate still reports reviewRequired. See [step evidence](qa_review/iteration_19b/after.json).

The registered views still show the missing hedges and cedar silhouettes, gaps in the terrace skyline, the solid-bar fence and bright white masses. Please supply exact transforms, replacement aliases and both hashes for new historical buildings through the existing production registration. No external message was sent.

## Step 19B after the 19A publication · 16 December 2026

This supersedes the preliminary 19B requests above. [Actual gameplay and photo comparisons](qa_review/iteration_19b/published.html) · [Review](qa_review/iteration_19b/PUBLISHED_REVIEW.md) · [Checks](qa_review/iteration_19b/PUBLISHED_QA.md)

The current manifest starts with SHA-256 0b27722c7e5f. Fourteen registered buildings, the single-level sett ribbon, court textures, cedar_a/b/c and weeping_a/small are integrated. The placements keep their published geography. The compressed cedar and weeping GLBs carry v1-final on ancestors. Preserve those extras and fix the contradictory wind attribute description in a future export. The runtime uses the actual GLB layout. Keep the new leaf calibration and dilated mip chain separate from the old SHA-specific renderer table. Transmission still needs a documented, measured reference.

All 17 lawn input images match the renderer pack. New lawn sources require a new reviewed pack. The five 512 px layers use the two independent linear RGBA control maps. Do not repurpose alpha or supply DirectX normals. Runtime tree copies reference identical shared KTX2 payloads by digest. A new compact hash bypasses the old derivative. Preserve master URL, SHA, material names and UV channels on both LODs. See [tree audit](qa_review/iteration_19b/publication-proof.json).

The current ground still matches the two reviewed v18 hashes. All ten ground entries pass the [binding audit](qa_review/iteration_19b/binding-proof.json). Keep the source-side request to close the stair side, correct the folded paving and review support ownership. Publish new bindings for geometry changes. No physical floors were merged. Recheck the first camera against gm-001, the bench profile in r06, path hedges and the bare terrace skyline. Avoid hiding plants or moving cameras to clear the sightline. The new court mesh uses the existing opening and station coordinates.

## Step 20B · 17 December 2026 · pedestrian support for the next paving export

The owner authorized a targeted physical correction. The active terrain SHA-256 is f04abf230f15a89f336535c060c299401a41e895b8124a9293ca8b6264973f5e. Live floor definitions come from campus.json. The fallback infrastructure/topography.json uses an older datum. Do not base a rebake on that fallback or the 17B height grid.

[Grading function](frontend/src/square-grade.ts) and [runtime floor construction](frontend/src/infrastructure.ts) now give adjacent walkable floors a shared terrain-relative grade through the square and west approach, with a separate lower landing transition. The existing ramps, cut polygons, coverage priority, terrain vertices and boundaries are retained. Do not use support=legacy when publishing. That parameter disables both grading and the matching rendering adapter for rollback. Use the existing read-only support_query.mjs against the running app for every piece and terrain fallback. Preserve owners, original treads, vertical returns at real retaining edges and the 0.015 m visual lift. The [baseline triangles](qa_review/iteration_20b/before/floors.json) are the reversible snapshot. An updated support export and audit are being prepared in the same QA directory.

The renderer adapts only the two SHA-matched v18 paving masters, excluding changed ground from indirect lighting. New GLBs bypass the adapter. Rebuild all ground LOD/material bindings with the new hashes and TEXCOORD_2. Keep the previous step18.supportConformed marker for the existing runtime reference schema. New building revisions can use the original manifest fields and optionally declare presentation.lod0 and presentation.lod1 with sizeM (world AABB extents) and materials (required names). Runtime validation allows 5 cm rounding for declared extents and rejects a mismatch before hiding fallback. Keep registered transforms synchronized with campus.json and supply all lightmap entries for both LODs.

### 20B final support reference for the publisher

Use [support20.json](qa_review/iteration_20b/support20.json) SHA-256 468ac21d858e52e2d2642588afbeb5680e9af78bace5c1f5a9de6d25bfb77924. It contains 43,621 grid heights and 53 floor records. Ignore the superseded intermediate physical-support-reference.json in this iteration. Use exact in-app queries for sub-metre samples. [Changed Rapier vertices](qa_review/iteration_20b/final-colliders.json) are listed as vertex index, X, Z, previous Y, current Y. Nine collider records changed, including the small independent runtime seam. No stair ramp vertices or indices changed. The [final seam survey](qa_review/iteration_20b/seams-final.json) measures adjacent-owner transitions after removing local hill slope. Some west landing and foot edges still exceed 5 cm. Preserve the original stairs and retaining walls. Inspect these edges jointly against actual geometry when rebuilding the ground.

The published 20A Anderson and Washburn meshes are active. The current 20A index is selected by URL version, since the historical step19 key still advertises v19. Keep the smaller native building GLBs. The optional compact BSC-050 LOD0 is over 61 MB versus roughly 14 MB for its native source. Geometry and bake bindings are recorded in [the publication audit](qa_review/iteration_20b/architecture-20A.json).

## 21B landscape integration · 17 December

The initial production manifest is 20A. For 21A please retain the versioned manifest and existing registrations. Include any garden GLBs with SHA, byte length, LODs, exact campus transforms, material names and visual replacement IDs. Please distinguish retaining surfaces from actual walkable stairs. Provide explicit horizontal boundaries, profiles, landings, collision ownership and the terrain hash for any new pedestrian surface. Do not infer walkability from a decorative tread. Keep the terrace controls and both existing flight corridors clear.

Use the final [support20.json](qa_review/iteration_20b/support20.json) and exact runtime queries, not the superseded first export. Rebuilt ground should declare the existing support marker and include both exact LOD/UV bake bindings. Preserve per-tree v1-final wind extras and leaf transmission texture/channel semantics. If the publication uses a different representation, document the real binding in the 21A handoff. The renderer will keep 20B fallbacks until checked replacements load.

## 21B runtime response to 21A · 17 December

The live index now resolves v21. The optional landscape loader consumes the SHA-256 verified placement file, 36 authored placements and 900 cover records. It uses live support and both native and smaller wind-packed plant files. The four garden entries stream in campus coordinates. Existing Stepler tier primitives are suppressed by mesh names turf_3 and stone_steps_4 only when the new garden is resident. The corresponding material names are turf and stone_steps. The court model supplies hoops only. The existing fence retains the functional gate. Please provide an open gate aligned with the current crossing around (215.94, 89.20) before replacing the perimeter. Keep collision ownership explicit for any future cheek walls or handrails. The runtime has retained the current stair spacing and court coordinates.

[Live candidate samples](qa_review/iteration_21b/support21.json) and [analysis and row schema](qa_review/iteration_21b/SUPPORT.md) are ready for the next paving pass. Both raw candidates failed the current coverage threshold. Grade adaptation is restricted to two legacy hashes and closePassageEdge runs after verification. Neither altered these candidate vertices. Compare the individual triangle-inset probes with the physical ray before choosing the target. Do not blindly snap to the lower fallback terrain on an unowned boundary. The two candidate_lods records contain only URLs. Include bytes, SHA-256 and matching bake references for both LODs when activating. The browser probe recorded the current disk hashes separately. No 21A ground bake was applied to the modified legacy mesh.

## Step 22B · Bosphorus and bake checks

The renderer currently uses the georeferenced 141 × 141 context and campus elevation datum, with an independent visual sea level and a coarse shoreline mask derived from the distant height field. Navigation, Rapier and terrain sampling remain independent. For a replacement, declare the versioned coastline/water, terrain and skyline URLs, bytes and hashes, campus transform, water level, unit scale, exact coverage replacing older context and the meaning of any depth attribute or shoreline texture. Provide explicit mapping if mesh names differ. A regular grid is optional. Do not infer a coastline from camera heading. Recheck daytime and evening shore views in the browser before retiring existing coverage.

The S5 r07 camera (178.078, -12.407, 64.591) looks at Washburn, arch-BSC-018. The atlas comparison job binds its v20 LOD0 geometry to the old v18 lightmap. [Wrong atlas](qa_review/iteration_22b/atlas-v18.png) and [correct atlas](qa_review/iteration_22b/atlas-v20.png) isolate the cause with one change, on the publisher renderer. [Reproducer](qa_review/iteration_22b/atlas.mjs). Resolve every atlas job through the actual lightmap manifest, with exact geometry and UV/material bindings. Invalidate old QA renders of the same pairing. Production already uses the v20 bake for this geometry. Leave Hamlin's distinct v17 master and matching v18 bake alone.

### Step 22B integration update · geographic snapshot

The earlier 141 × 141 context above is now the fallback. With the 21A campus manifest, Production streams [strait22](frontend/public/environment/strait22/index.json) independently from the local spawn. The [renderer adapter](qa_review/iteration_22b/pack.py) consumed data/bosphorus/environment22.json in absolute campus metres. Keep the existing campus sea at −101.118 m, its navigation boundary and the terrain cutout. Do not also draw the overlap tile. Once the new layers are ready the old distant terrain, approximate urban mass and fallback water are suppressed. Add &legacyHorizon=1 for the previous context.

The tested 19,400,484-byte packet has SHA-256 41aea4e09d233f662394ce1a22a7561b5e8fa1a4617a0f3512afce864f5040ba. Its [source inventory](qa_review/iteration_22b/draft22/sources.json) records 856 inputs including the manifest. A newer building batch appeared during QA. The initial coast trial covered 89,756 components, including separate roof caps, and 52,955 crowns. Treat a repack as a new version. Check source attribution, the near-campus exclusion, bridge, evening, water seams, the packed hash and walking cost before promotion. The selected terrain bands are fixed around (150,80). [Measurements](qa_review/iteration_22b/QA_REPORT.md) and [controls](qa_review/iteration_22b/RENDERING.md).

Publish geometry, KTX2/GLB alternatives, material bindings and irradiance metadata together. Each changed byte sequence needs its own digest. The renderer uses verified hashes for request coalescing, caching and dormant LOD reuse. Staged architecture outside the campus manifest has no priority over published versions.

### Final 22A binding · supersedes the draft snapshot

[22A handoff](ENVIRONMENT_ASSETS_HANDOFF_22A.md) · [Pack inputs](frontend/public/environment/strait22/sources.json) · [QA](qa_review/iteration_22b/QA_REPORT.md)

The live 22A distant22 descriptor ebcabadb94b68de73269d340b8ca72420d9a8e8f8e8616216a35bd39a50f3d82 selects the 19,674,564-byte renderer pack 568cb137215b8701f8b083daca158a3a6a7ae2d9778058d6b348783b02823b5e. The published descriptor matches the source apart from publication metadata. Every raw crown, wall and cap batch was compared byte for byte. The adapter uses source meshes before quantization, with six merged land-cover pages from JPEG masters. It keeps 94,752 structural components, 54,811 crowns with a 150 m near exclusion, eight landmarks and 30 water tiles. The gallery now shows this version.

If the distant descriptor hash changes, the renderer retains the fallback until a corresponding pack is tested. With no distant22 field, including the prior 21A manifest, only the fallback is used. To stage a new packet from repository root, run pipeline/.venv/Scripts/python.exe -B qa_review/iteration_22b/pack.py followed by a new renderer QA output directory as its argument. Verify all inputs and test before replacing the renderer-owned index. Preserve attribution from [publisher licences](frontend/public/campus/production/LICENSES.md).

22A Hamlin is live. The Washburn comparison issue was independently confirmed and corrected in publisher QA. The 22A candidate paving is still separate. Keep the live v18 runtime correction and lightmap exclusion until validated with both candidate LODs and their matching bakes. Ground coverage alone is insufficient.

## Step 22D · Public runtime integration

All Step 22A runtime dependencies observed in the local Production views were located. No publisher geometry, material, coordinates or registries were regenerated. See qa_review/iteration_22d/AUDIT.md and inventory.json. For future publisher licence manifests please carry through the masonry provenance from data/architecture/materials/*/material.json, including Jwslubbock, Albert Long Hall Cultural Center, CC BY-SA 3.0, the image URL and derivative map processing. The release credit file includes these details. The v18 ground remains the active supported version. Keep its modified geometry out of the indirect bake until an exact compatible publication is available.
