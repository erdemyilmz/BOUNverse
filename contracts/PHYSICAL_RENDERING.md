# Physical rendering and authored-material contract

The renderer adapts assets in memory. It never rewrites campus.json, GLBs, images,
building transforms, terrain data or collision files. Claude can continue exporting
materials and the quadrangle independently.

## Lighting and output

The existing local CC0 HDR panorama drives PMREM reflections, diffuse environment
lighting and the background. Its bright upper-hemisphere source determines the
directional light; the same panorama rotation is applied to both. Horizon
chromaticity supplies atmospheric fog color. This is panorama alignment, not a
dated astronomical simulation or an absolute illuminance calibration.

Output is sRGB with AgX tone mapping, fixed exposure 1, linear HDR intermediate
buffers and hardware multisampling. There is no bloom, vignette, saturation filter
or full-image blur. The gameplay vertical field of view is 62 degrees. Matched QA
views retain the original 70 degrees to isolate rendering differences.

Directional PCF shadows use 1024/2048/4096 maps for Low/Balanced/High. Low disables
shadows. Balanced uses a 38 m local radius; High uses 64 m. Texel-snapped tracking,
smaller normal bias and a soft PCF footprint improve nearby contact. These are
raster shadows, not ray-traced or contact-hardening area-light shadows.

Balanced and High add half-resolution GTAO with a 0.65 m radius and a restrained
0.38 blend. Its normal/depth pass excludes foliage and developer collision overlays
to avoid opaque-card occlusion artifacts. Foliage retains alpha-tested sun shadows
and ground contact shading. The AO denoiser filters only occlusion, not scene color.
All photographic comparison modes bypass this geometry post-processing pipeline.

## Architectural materials

Preserve meaningful material names and real UV scales. The runtime recognizes
underscore-delimited `glass`/`glazing`, `stone`/`masonry`, `trim`/`cornice` and
`recess`/`opening` semantics. Dark pixels are never used to infer glass.

- Base color/emission maps are sRGB. Normal, roughness, metallic and AO maps are
  linear data. GLTF's normal/metallic-roughness/AO assignments are retained.
- All authored maps use mipmaps and 2/8/16 anisotropy across the quality presets.
- Stone retains its maps and receives a small normal-strength adjustment, dry
  roughness bounds and 2.5% world-space color/roughness variation. No stone image
  is replaced with an unrelated generic texture.
- Explicit glazing uses a dielectric physical material, IOR 1.52, zero metalness
  and HDR reflections. It is interior-backed/opaque for performance; the renderer
  does not invent interiors or enable whole-scene transmission rendering.
- Recesses and openings remain rough, diffuse surfaces. Frames, painted walls,
  clocks and photographic facade materials retain their authored response.

For future richer glass, provide independently identified glazing geometry and
actual interior/backing data. A wall texture with painted windows cannot acquire
correct per-window reflections without that semantic separation.

## Ground and vegetation

Ground textures retain metre-based repeats (grass 1.4 m, cobblestones 1.5 m,
stone/concrete 2 m, asphalt 3 m). Stochastic grass sampling and macro variation
reduce repeating patches. Terrain classification blends color, normal, roughness
and AO maps across grass/paving/asphalt. Path edges have a narrow 4 cm dithered
visual transition; collision and surface elevations are unchanged.

Instanced trees retain their silhouette-preserving LOD and multiview impostors.
Individual width, height and tint variations reduce repetition. A shared wind
clock drives anchored canopy bending and light leaf flutter in both color and
shadow shaders. Distant impostors remain static. Appearance classes are visual
choices, not botanical species identifications.

Static path/stair visuals are merged by compatible material and vertex layout.
Transforms are baked into copied visual geometry with mirrored winding handled
explicitly. Published building colliders and existing stair/ramp physics are
created independently and never passed through visual batching.

## Configuration and comparison

Low/Balanced/High remain the three presets. Screen-space contact occlusion and
foliage wind have independent settings checkboxes. Selecting a preset restores its
AO default. Ultra was not added: High already raises tree detail, shadow resolution
and filtering, and its extra cost is measurable on the target laptop GPU.

Validated standalone models remain the default. The known Hamlin–Washburn alignment
mismatch keeps hybrid disabled, including direct API requests. Gaussian comparison
switches those two architectural visuals off exclusively inside the valid viewing
region. It never blends the misregistered surfaces or changes physics.

Existing rendering-owned assets and licenses remain listed in
`frontend/public/environment/ATTRIBUTION.md` and `sources.json`. No new external
assets, paid APIs or photographic reconstructions are required by this change.
