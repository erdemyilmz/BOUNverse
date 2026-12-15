# Step 16B shared rendering handoff

Rendering-owned integration; do not change geographic registrations or collision geometry.

The engine has read `campus/nextgen/manifest.json` and Step 15A's report. Current photographic exports contain filmed lighting and remain experimental. Step 16B reads the existing `work/proj/BSC-018|021/albedo_delit.png`, normals, ORM and mesh arrays to export **separate** delit variants under `frontend/public/environment/nextgen/`; original publications remain untouched. Runtime normals are attenuated, roughness stays dry, and captured shadows are not treated as a lightmap.

For Claude's next publication, please provide an explicit `baseColorLighting: "delit" | "baked-photo"` field per asset; hash, local transform, observed/inferred mask, normal convention/strength, AO interpretation, texture colour spaces and LOD maps. Keep local geometry relative to the published asset position; do not apply the campus translation twice. Prefer calibrated delit albedo, GL normal maps, ORM, Meshopt geometry and KTX2/BasisU texture alternatives with JPEG/WebP fallback. Do not relabel inferred areas as observed. New materials should be checked in sunny and shaded gameplay, not just an unlit viewer.

Detailed foliage/grass/shrub assets can be published independently with source URL, redistribution license, scale, pivot, alpha cutout, wind zones and geometry/texture LOD. The new engine mode is explicitly experimental; unsupported or failed assets retain clean existing meshes. Ground relief needs a separate terrain-intersection review before replacing visual terrain; physical terrain and stairs stay independent.

This is a shared-file contract handoff, not a request to retrain or submit a paid job. No external messages or paid requests were sent.

## Final Step 16B runtime policy

Only the 1,750 Washburn and 2,280 Hamlin stone faces are exported to separate rendering-owned near/far GLBs; source roofs, frames, openings and trim remain. Final GLBs embed partially delit base colour only. The evaluated photo-derived normal/ORM are **not** the shipped runtime maps: calibrated CC0 stone normal/ARM and conservative observed/colour confidence are used instead. Source shadow/sky contamination still prevents treating the original photo atlas as final calibrated albedo. Both derived zones remain experimental and geographically unvalidated; anchors apply once, collision geometry is unchanged.

No static indirect-light bake was supplied or generated. Please publish a separate linear/HDR indirect-only bake with a declared UV channel or irradiance-volume contract, excluding real-time direct sunlight, before any lightmap integration is presented as GI. Current physical daylight, HDR, AO and sky fill are not a lightmap. Runtime trees use tree_small_02/pine_sapling_small; hedges reuse the former's leaf canopy. Rejected twig/grass display-row libraries are not runtime maintained lawns.
