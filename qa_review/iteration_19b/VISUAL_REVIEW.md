> **Current 19B results with the published 19A assets** — [QA](PUBLISHED_QA.md) · [Visual review](PUBLISHED_REVIEW.md) · [Gallery](published.html). The earlier 18A pass below is retained for comparison.

# Güney Meydan visual review

[Open the 10 registered triplets and seven QHD pairs](comparison.html). Source frames are drawn from both registered walks in the publisher's local reference set. The [camera ledger](benchmark/report.json) records actual and requested positions, pitch, yaw and vertical FOV. These fields agree in 20 of 20 captures. The app omits source roll, ranging from −5.36° to +4.74°. Different seasons, illumination, video processing, small changes in framing and pedestrians prevent pixel-level ground truth. All daylight and bake comparisons use the same actual app. No source photographs were inserted into the scene.

## What the references show

- **r01–r04, lawn and path.** The turf now carries materially different dry, thin, lush and shaded patches through the geometry cutoff. The still-visible blue component and clumps against the ground are most evident looking down. A foreground tree obscures much of r01's open skyline. The reference has clipped hedges, a strongly directional sun, warmer paving and a more varied path border. r02 retains the bulky placeholder on the left. Keep registered trees in place pending better evidence.
- **r05–r07, square and Hamlin.** Broadleaf crowns are appreciably darker with fewer near-white highlights. Up close they still read as leaf cards. The spring recording has bare trees, shorter shrubs and broad cedar silhouettes. The low sun throws long shadows in the square. The game square is cool, comparatively uniform and interrupted by raised slab edges. The end-on bench still reads awkwardly. Its single mesh measures 1.165 × 0.889 × 0.497 m before scaling and the renderer applies yaw and a uniform height scale. This does not establish a rotated axis defect.
- **r08–r10, passage and terrace.** The railing-side hole is closed in both travel directions. The angled slab on the opposite side, upper cobbled fold and abruptly changing paving remain. The bake puts warmth into sections of the wall but introduces a dark stripe across r08. Café furniture anchors the foreground. Fence bars, missing tree mass, the green horizon and limited building detail remain conspicuous. The summer reference includes people and more visual clutter.

## Measured checks

[Normalized rectangles and 8-bit image channel measurements](visual-stats.json) include whatever occupies each region. These are display values, with no white balance or exposure fitting.

| Region | Photo | Daylight | Baked |
|---|---|---|---|
| r01 foreground lawn | 93, 99, 16 | 82, 105, 44 | 82, 105, 44 |
| r06 lower square | 157, 136, 116 | 147, 145, 148 | 154, 154, 160 |
| r08 right façade | 97, 89, 90 | 62, 67, 82 | 62, 64, 71 |

The matched QHD close lawn region changed from RGB 62/86/27 to 90/107/37. The backlit crown changed from 111/129/117 to 77/93/75. Wind was active in those pairs. [Held tests](ab.json) isolated two material controls with wind off. Removing the normal map or disabling transmission changed mean absolute RGB in the canopy region by about 1.0 and 1.5 codes respectively. Those two settings alone do not explain the much larger difference between stages. The new grade follows opaque texels in the 19A working files. Per-leaf transmittance, exact edge dilation and compact alpha mip coverage remain unverified.

The passage test narrowed PCF to 0.7 and separately reduced glass IBL intensity from 1.1 to 0.6. Mean absolute changes across the selected passage area were 0.19 and 0.004 codes. The 128 px local cubemap plus PMREM changed 0.37 codes and took 7.67 seconds to submit in a cold diagnostic including compilation. This is a single test with limited glazing in view. Keep the existing PCF and sky lighting. Preserve authored contact AO and direct shadows. Adding another global occlusion pass would count some contact darkness twice. Daylight remains preferred. The MSAA test reported four samples. The centered alpha ramp reduces bias at cutouts, but the experiment does not establish temporal stability or preservation of every mip. No temporal history filter was enabled.

## Priorities

1. **High** — correct folded paving and the sloped bank against stair 162852684 in the export. Supply ownership and boundary metadata. Keep the reviewed short-skirt fix scoped to the exact old hashes.
2. **High** — address missing foreground architecture, clipped hedges, broad cedars, café fence and distant tree line using registered assets. These have far greater scene impact than small glazing adjustments.
3. **High before promoting baked mode** — reconcile contact stripes and dark floors with corrected paving, rebake and repeat both LOD checks.
4. **Medium to high** — reduce repeated lawn clusters, crown edge sparkle and grass hue discontinuity. Compare calibrated source mip coverage and compact textures under continuous rotation.
5. **Medium** — reduce first-use stalls and the cost of starting exploration. The full route remains playable but frame delivery varies.
