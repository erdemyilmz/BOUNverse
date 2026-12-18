# Rendering evidence • 22B

## Black fragments in S5

[Original pairing](atlas-v18.png) · [One-variable correction](atlas-v20.png) · [Reproducer](atlas.mjs) · [Render log](pair.log)

The view label r07_hamlin_approach describes the route. From (178.078, −12.407, 64.591) the yaw of −1.58686 radians points east at **Washburn, BSC-018**. The standalone atlas job paired its v20 LOD0 master with a v18 irradiance atlas. Running the publisher renderer at this exact orientation and field of view with the isolated v20 mesh reproduced the checkerboard of dark windows, blocks and wall faces. Changing the HDR path alone to v20 removed it. The comparison file job_base.json was a working publisher input and may change. The two exact paths are recorded in pair.log. The initial atlas.log records a diagnostic URL typo corrected before the two successful renders.

Gameplay already used the right geometry, TEXCOORD_2 and hash-bound irradiance through the v21 index. Actual Hamlin in that publication uses v17 geometry and a v18 map. Do not replace it solely because of the version numbers. No change to the publisher's job or building materials was necessary.

## Lighting experiments

[Same-angle captures](index.html#materials) · [Browser state](strait.json)

The primary camera faces Hamlin from the square in a second series. Using 1600 × 900 captures, the crop x 650–1179 and y 270–641 covers the shaded wall. Each comparison resets the preceding override. Wind remains active. These are visual sensitivity checks on the 21A baseline before exchanging distant context, not estimates of real radiance.

* Glass with its roughness multiplier reduced to 0.42 made a small difference in this pose. Its mean absolute change across the crop was 0.07 levels per 8-bit channel. The transmitted view into rooms is still limited by the opaque panes, dark modeled reveals and texture content. No simulated room depths were added.
* Slate at 0.68 changed isolated highlights by up to 35 levels and the crop by 0.12 on average. Silhouette, dormer depth and repetition remain geometry issues. The supplied historic photograph has a different aspect and illumination.
* A 45% increase in the stone material environment intensity had no measurable effect here. Scene fill at 1.4 lifted the crop by about eight levels. Reducing direct sun to 2.35 had very little effect in shade. The daylight benchmark retains sky intensity 1.15, direct 2.8 and neutral exposure.
* Turning off shadow maps and hiding the instanced library had little effect within the chosen wall crop. Outside the crop, tree shade and foreground objects change. Hiding the library also hides props. This does not isolate individual leaves. The existing calibrated foliage, anchored wind, authored occlusion and direct contact shadows remain active. The indirect bake changed the crop by 7.5 levels on average. It includes AO and remains experimental. An independent AO-only image was not available. No global GTAO was added.
* Increasing fog density to 0.00065 had little effect on this nearby façade. The distant context uses height-dependent air and water uses distance attenuation. The sky and global daylight profile remain unchanged.

## Geographic water and skyline

[Source inventory](../../frontend/public/environment/strait22/sources.json) · [Adapter](pack.py) · [Runtime](../../frontend/src/strait22.ts)

The renderer-owned pack reads data/bosphorus/environment22.json without writing to publisher paths. The adapter verifies the 22A publication descriptor and every raw instance stream against the master. It uses the source GLBs before meshopt compression and downsamples the JPEG land cover into six pages. This avoids separate requests for hundreds of KTX2 files but loses some fine texture detail. The runtime checks the descriptor hash against the active campus manifest. Crowns nearer than 150 m are excluded by instance centre. It selects terrain using the published distance thresholds around (150, 80), merges 352 chunks into six pages and includes 30 water tiles, land-cover JPEGs, eight landmark entries, 54,811 crowns and 94,752 structure components. A roof and wall can represent one building. Source shapes and heights include inferences. The snapshot uses fixed campus distance bands. It does not dynamically retessellate the opposite shore around an offshore camera. The campus sea mesh retains the local part of the shoreline at −101.118 m. The extra overlap file contributes only to shoreline adjacency. External geometry has no collision ownership.

An outer-edge distance field at 16 m spacing modulates the inshore tint. The earlier DSM mask remains available for the legacy horizon. This is a shore proximity effect without measured bathymetry. Several world-space wave directions use different rates and phase variation. The renderer attenuates detail by distance and pixel footprint. Three's dielectric BRDF with IOR 1.333 supplies Fresnel response, sky reflections and direct glints. Evening reduces the diffuse component under the separate night lighting. There is no live planar reflection of buildings. The water still exhibits repeated wave bands from some angles, and distant buildings remain simplified.

The runtime checks the pack SHA and sea datum, prepares land-cover pages incrementally and swaps context only when all layers are ready. The previous distant context remains available for fallback. Append &legacyHorizon=1 to a production URL to use it. Earlier pack attempts are in intermediate. They are excluded from the deployed asset tree. The complete pack is 19,674,564 bytes. The six 1024² atlas textures cost roughly 32 MiB with mipmaps, plus a 4 MiB shoreline texture, geometry, instance and staging memory. No publisher scripts or reconstructions were executed.

## Distant instance cost on the draft snapshot

The final runtime welds repeated positions only on the untextured, flat-shaded crowns, walls and caps. An [automated check](../../frontend/src/strait22.test.ts) expands the index and checks every original triangle in order to within 0.000001 local units. The cone includes the bottom centre vertex. The initial test incorrectly expected five vertices and was corrected to six. The original unit log is retained.

Across 142,711 instances the position count multiplied by instance count fell from 5,173,304 to 1,290,252 before culling. This measures potential vertex work. It is neither allocated vertex memory nor measured GPU time. Triangle count, object transforms, colours and coverage are unchanged.

[Original geometry probe](unindexed.json) · [Indexed probe](indexed.json) · [Procedure](probe.mjs)

Each three-second RAF window at the inspection pose used the full scene, then the scene with just these instance batches hidden twice, then the full scene again. The probe left the water and terrain in place. The developer camera was held. Rounded frames per second were as follows.

| Pose | Geometry | Visible | Hidden | Hidden | Visible |
|---|---|---:|---:|---:|---:|
| Campus | Original | 170 | 198 | 239 | 225 |
| Campus | Indexed | 145 | 195 | 212 | 187 |
| Strait | Original | 282 | 347 | 352 | 340 |
| Strait | Indexed | 290 | 348 | 360 | 346 |

The offshore view shows a small gain, while campus was slower even with the batches hidden. The windows varied enough that the vertex reduction alone cannot establish an FPS improvement. The measurements use headless Chromium RAF, with no monitor refresh cap implied. Normal gameplay always retains the geographic instances once loaded.
