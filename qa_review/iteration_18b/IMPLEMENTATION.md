# Step 18B implementation

The final application uses the actual 18A publication. Earlier v17 and partially integrated phases are archived under phases/ and are not final acceptance evidence. Read QA_REPORT.md for final measurements and VISUAL_REVIEW.md for subjective limits.

## Wind and foliage

EnvironmentWind owns shared campus-space direction, strength, enabled state, time and travelling gust uniforms. Native v1-final rigs use four-component sway/phase/flutter/branch weights and model-space pivot/stiffness. Trunk/branch rotations also rotate normals. Colour, custom depth and custom distance materials use the same source and shared wind uniforms. Roots stay anchored; no leaf CPU simulation is added. Profile height/frequency/amplitude uniforms allow species and LODs to share programs. Older assets retain a height-weighted fallback.

Packed COLOR_1/TEXCOORD_1 attributes are restored after node position dequantization. Wind pivots can reside on ancestor nodes and are already model metres. Quantized position/normal attributes expand to float before transforms, preventing integer truncation and wrap. Native tree trunk origins remain at zero instead of bounding-box recentering.

The custom thin-leaf adapter consumes the published linear-alpha transmission texture and colour factor, conserves frontal diffuse energy and uses already-shadowed direct lights. The installed GLTFLoader lacks native KHR_materials_diffuse_transmission support. A reversible preview gain 0.35 scales the publication's near-opaque transmission coefficients; it is an explicit provisional calibration, not a physical measurement. Source factor and effective gain are recorded separately. Bark/wood are excluded from foliage shading. No exposure/saturation trick or source texture rewrite is used.

## Vegetation and microdetail

Fourteen native tree appearances are registered at existing campus locations with separate near/far LODs and hysteresis. No exact species identification is claimed from generic dataset types. The new low shrub replaces registered shrubs. Placement/culling uses existing geographic positions and support heights, with no new colliders.

LivingMeadow uses deterministic 10 m lawn tiles, existing landcover/path/building exclusions, curved sparse distant geometry and stochastic LOD/density transitions. Near lawn uses the actual photo-textured short-grass asset. Ten ground-plant assets add edge/dry grass, clover, sparse weeds, cover and three litters. These are contextual renderer dressing, not surveyed individual plants. Source alpha/normal/roughness maps remain active. Fine lawn receives shadows but does not cast individual shadow maps.

823 authored dirt/moss/litter/wear decals stream regionally with two LODs and shared textures. They replace the previous overlapping microdetail layer after loading. Their authored positions remain unchanged; no arbitrary furniture or obstructions are added.

## Ground and lighting

The 18A floor/curb/embedded stair meshes remain unmodified. Runtime validation samples paving vertices slightly inside their owning triangles, records residuals and explicitly distinguishes usable coverage from complete alignment. Current source floor/step triangles generate the localized visual terrain mask; physics remains active independently. Curbs and visible steps are not flattened to collision ramps.

Production daylight uses sun-suppressed HDR IBL 1.15, direct sunlight 2.8, Neutral exposure 1, and hemisphere zero once HDR is ready. Reference/legacy modes retain their profiles. Distant-only height haze and shared-wind water micro-normals add atmosphere; no moving cloud shadow is faked over a fixed HDR sky.

Optional v18 irradiance binds using exact source geometry/master hashes and UV2. Linear HDR KTX2 preserves the supplied dynamic range. Baked diffuse replaces runtime sky/fill, includes AO once, and retains real-time sun/specular. Corrected source geometry permits ground binding, but residual support errors and dark contact patches keep the bake optional rather than default.

## Loading, ownership and preservation

ProductionCompression validates the optional index, selects SHA-bound compact LODs, configures Meshopt workers and a shared KTX2 pool. Decoded Sources are cached per URL; GLTFs own texture clones with proper roles and disposal. Native GLB masters remain fallback. Runtime hashes loaded GLBs and lightmaps; the protected-file audit covers external textures as well.

Texture preparation is serialized across animation frames; colour/shadow programs are precompiled. Library/building LODs have hysteresis; motion forecasts can prefetch upcoming building LOD buffers under a 48 MB compressed-buffer budget. Decoded/GPU memory is separately observed, not misreported as that buffer budget. No collection-wide startup preload is added.

All source assets and geographical/physical geometry remain intact. Complete collider snapshots verify parity across visual/wind states. Decoder/source license notes are in frontend/public/environment/production/SOURCES.md; exact shared contract findings are in NEXTGEN_RENDERING_HANDOFF.md. No paid asset, API or cloud GPU service was used.
