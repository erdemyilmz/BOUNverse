# Step 17B visual review — actual gameplay

Use [comparison.html](comparison.html). The original A–D phase uses the actual 16A collection; latest D/E uses the same seven-building 17A collection with the bake off/on. All views are actual browser gameplay at QHD, including complete rotations and close-ups.

## Visible improvements

- Complete production façades, roofs, frames, trim and openings replace the old models; the implementation is no longer a masonry-only derivative overlay. Detailed normal/roughness maps, original UV scale and vertex colour variation survive loading.
- The latest source adds façade/roof weathering and inferred window interior atlases. Windows read less uniformly black, while explicit glass retains HDR reflections. Generic interior imagery is not claimed as observed rooms or full interior geometry.
- Real building lightmaps add occlusion and indirect shading around recesses, cornices and wall intersections. Shaded façades become darker after duplicate diffuse environment fill is removed. The engine does not increase exposure to conceal that change.
- Licensed branching trees, new umbrella and plane appearance variants, actual hedge/shrub models and observed-location café/bench/lamp replacements improve silhouettes and ground-level detail. Grass blades, soil and fallen leaves add pedestrian-scale detail while excluding routes and courts.
- Full-column masking of replaced legacy plants removes floating conifer tips. Existing conifer positions use the supplied cypress appearance as a proxy; furniture masking remains spatially bounded.
- Production paving/stone/court textures replace flat materials. Source floor winding and limited support-height alignment are corrected on resident copies. The former cyan opening at approximately (120.9,55.5) now shows terrain; it was a paving-polygon hole whose terrain had been cut away. The fix restores visual triangles without changing collision-cut indices.
- HDR daylight, dry paving response and a consistent sky give better material separation. Ultra adds finer shadows, longer/detailed vegetation and a 4K version of the same sky. OSM footprints and woodland areas replace the regular distant city grid with more geographically grounded scenery.

## Remaining limits, ranked

| Severity | Category | Finding |
|---|---|---|
| High for final fidelity | Ground / source agreement | The supplied floor mesh needs up to about 1.066 m of runtime alignment to existing physical support. Some floor-to-stair transitions still show folded/sloping paving and abrupt seams, particularly in the passage close-up. The generic floor grid is not a substitute for an export cut around the actual stairs/landings. Existing routes remain traversable, but these views do not meet the modern-game visual target. |
| High before promoting bake | Indirect illumination | Ground maps are deliberately excluded after runtime geometry changes. Building wall-foot bounce is provisional where the exported bake's ground differs from the displayed ground. Source sky/sun bake settings also differ slightly from runtime calibration. Exact geometry and numeric lighting metadata need to agree before bake mode becomes the default. |
| Medium | Materials / coverage | Stone remains tiled, and some roofs/trim are uniform. The source report observes about 25% of Hamlin/Washburn masonry, 9% of Albert Long and 0% of Anderson. The newer neighbouring buildings have inferred heights/storeys and mixed observed/inferred materials. This is not a fully photographed or surveyed digital twin. |
| Medium | Windows | Interior atlases are simplified stand-ins with no true room geometry or parallax. Reflections use the HDR environment rather than real-time neighbouring buildings. Some openings remain dark by design. |
| Medium | Vegetation | Alpha-card crowns and repeated source variants remain visible, especially underneath umbrella canopies and at extreme proximity. Wind is subtle generic foliage sway; exported per-branch wind attributes are not yet consumed. No exact planted species is asserted. |
| Medium | Court / boundaries | The existing tall thin-bar enclosure dominates some Bosphorus views. Geometry and colliders are preserved. Pavement repetition and simplified court-edge transitions remain apparent. |
| Medium | Distant scenery | OSM footprint locations improve urban structure, but inferred heights/roofs, small tree cards and coarse 60 m terrain remain approximate. Water lacks real-time planar shore reflections or underwater simulation. |
| Medium | Streaming / performance | Warm rendering has ample headroom, but first-use geometry/texture/HDR uploads and encoding can still produce frame spikes. Recorded and unrecorded traces are separated, and no >500 ms frames are censored. |
| Low | Ultra | Thin alpha-card silhouettes can shimmer. Ultra consumes more shadow/texture memory and remains optional; it does not provide ray tracing or path-traced GI. |

The integration is substantively better in material detail, asset coverage and contact lighting, but the environment is not yet uniformly comparable to a high-end contemporary game. Ground/stair export agreement and the remaining inferred/simplified assets matter more than additional bloom, saturation or blur. No such effects were added to disguise these limits.

Final recording review sampled 52 frames at approximately five-second intervals across the unedited 4:20 capture, in addition to the matched full-resolution stills. Floating legacy conifer tips are absent in these samples. The passage and court approach still expose folded pavement, sharp elevation joins and a few small cyan openings at floor edges; these belong to the high-priority ground/source agreement issue above. Initial loading/setup is visible before traversal. [Recording review sheets](publication17/video-review-1.jpg), [passage/court](publication17/video-review-2.jpg), [return and stairs](publication17/video-review-3.jpg).
