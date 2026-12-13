# BOUNverse rendering realism — iteration 08

Completed 2026-12-14, Europe/Istanbul. The five validated architectural models remain
the normal representation. The existing local development server was used throughout.
No Claude-owned asset, campus.json or geographic dataset was overwritten.

## Audit of the running application

The GLBs already contained stone normal, roughness and AO maps. Missing maps were
not the primary problem. Architectural textures retained their default anisotropy,
the directional source did not follow the HDR panorama's sun, ambient light and
environment light were not balanced, and nearby window/foundation details had little
contact occlusion. Grass classification changed terrain color while leaving grass
normal/roughness response on paved terrain. Foliage was static; distant impostors
used a different tone-mapping path. Repeated paths and individual step meshes also
created a large CPU draw-call cost. The five detailed models were already efficiently
batched; the major savings came from pedestrian visuals.

Before measurements and browser material inspection are in [before.json](before.json).
The original embedded material inventory is in [material-inventory.json](inputs/material-inventory.json).

## Implemented improvements

**Lighting and atmosphere.** The existing high-dynamic-range CC0 sky now supplies
the sun direction, environment reflections, diffuse fill and horizon fog chromaticity.
Extracted source elevation is approximately 47.6°. Directional sunlight,
reduced redundant hemisphere fill and consistent panorama rotation make shadows
and reflections agree. Exposure stays fixed at 1 with AgX tone mapping and explicit
sRGB output. Smaller local shadow coverage, reduced normal bias, stable tracking
and softened PCF improve nearby detail. The panorama remains sharp; no bloom,
vignette, saturation treatment or full-image blur was added.

**Architectural materials.** Every authored map and UV is retained. Color maps use
sRGB; normal/roughness/metallic/AO maps remain linear data. Filtering now follows
the graphics preset. Explicit stone/trim materials get restrained normal response,
dry roughness bounds and 2.5% world-space variation. Explicitly named glass uses a
dielectric physical material (IOR 1.52), mipmapped HDR reflections and zero
metalness. Dark recesses/openings remain rough diffuse materials; dark pixels are
never used to classify glass. Opaque interior backing is preserved.

**Contact detail.** Balanced and High enable restrained, half-resolution GTAO around
actual geometry. Its 0.65 m radius and 0.38 blend emphasize recesses, foundations
and architectural relief. Foliage cards and collision overlays are excluded from
the normal/depth pass to prevent false solid-card occlusion. Authored AO and a
higher-resolution foundation/trunk contact mask remain in the material pipeline.
AO and wind are independently configurable in the existing settings dialog.

**Vegetation.** Instanced foliage receives warmer backlighting, per-instance color
and proportion variation, and anchored canopy motion with small leaf flutter.
Color and depth shaders share the wind clock, so shadows move with the foliage.
Silhouette-preserving LOD is retained; multiview impostors keep the corresponding
height/width proportions and use consistent output tone mapping. Distant impostors
remain static to keep cost low. Appearance classes are not species identifications.

**Ground.** Stochastic grass sampling and broader variation reduce obvious repeated
patches. Terrain classification now blends normal, roughness and AO response as
well as color. Cobblestone normals have more readable relief. Metre-based repeats
are retained, and path edges have a narrow 4 cm visual transition. World-anchored
material coordinates maintain phase across compatible paving. No surface elevation,
stair placement or collision ramp was moved to hide a visual seam.

**Performance.** Compatible static path segments and staircase visuals are batched
in memory. The batches preserve transformed vertices, UVs, material assignments and
mirrored winding. Collider creation stays separate and occurs before stair visual
batching. Architectural files are not repacked or rewritten. Multisampling improves
thin window/frame edges. Gameplay FOV is 62°; all matched screenshots retain the
original 70° so the comparison does not benefit from a narrower view.

## Matched before/after measurements

Nine direct Playwright/Chromium captures, 2560×1440, DPR 1, Balanced preset, RTX 4080
Laptop GPU through ANGLE. Both phases replay the same frozen campus assets and exact
camera position, rotation and FOV. After four seconds of settling, four seconds of
requestAnimationFrame samples were measured. These are short, uncapped headless
throughput samples, not a guarantee of foreground/vsync-limited FPS. Power, thermals
and background GPU work cause variation. Values below are the final run, rather
than the faster exploratory pilot runs.

| View | Before FPS | After FPS | After mean ms | After p95 ms | Color draw calls |
|---|---:|---:|---:|---:|---|
| Güney Meydan | 64.2 | 107.4 | 9.31 | 14.00 | 986 → 73 |
| Anderson, ground level | 32.3 | 134.4 | 7.44 | 11.10 | 2035 → 72 |
| Hamlin–Washburn passage | 121.7 | 152.2 | 6.57 | 8.50 | 381 → 43 |
| Hamlin northwest stone facade | 173.4 | 162.9 | 6.14 | 8.40 | 157 → 54 |
| Washburn shaded windows | 65.2 | 151.9 | 6.58 | 11.10 | 1089 → 81 |
| Close stonework | 99.9 | 122.7 | 8.15 | 11.20 | 555 → 61 |
| Anderson windows | 51.9 | 132.2 | 7.57 | 11.10 | 1912 → 75 |
| Western paths / vegetation overview | 59.5 | 152.4 | 6.56 | 11.10 | 1533 → 101 |
| Pavement and stair connection | 70.7 | 122.4 | 8.17 | 11.20 | 1396 → 85 |

Initial grounded time: 7.49 s before and 7.00 s
after. This is a local development load measurement, not a cold-network benchmark.
Color-pass draw calls exclude the additional AO normal/depth pass. Material/texture
and renderer diagnostics are included with every capture in [after.json](after.json).

[Interactive matched gallery](gallery.html). The historical filename
`hamlin-sunny-stone.png` is a northwest facade view with shaded wall areas; the
additional [southeast sunlit facade](quality-final/hamlin-sunny-southeast-extra.png)
demonstrates direct sunlight and relief, and is explicitly **after-only**.
Near foliage and its shadows are shown in [wind frame A](wind/wind-frame-a.png) and
[wind frame B](wind/wind-frame-b.png), also after-only inspection views. The central
quadrangle pair includes matched wider vegetation context.

## Quality and effect cost

Low retains lower tree detail/filtering and disables sun shadows and GTAO. Balanced
uses 2048 shadows, 8× texture anisotropy and contact occlusion. High uses 4096 shadows,
16× filtering and longer 3D vegetation ranges. Ultra was not justified: High already
has a measurable cost on the target laptop GPU. AO can be switched off separately.

Same Anderson camera:

| Setting | GTAO | FPS | Mean ms | p95 ms |
|---|---|---:|---:|---:|
| low | off | 356.8 | 2.80 | 2.90 |
| medium | on | 203.0 | 4.93 | 8.40 |
| medium-no-ao | off | 157.9 | 6.33 | 11.10 |
| high | on | 64.9 | 15.42 | 19.50 |

These short sequential samples include GPU state/thermal variability and different
forward/composited multisampling paths. They are not an isolated microbenchmark of
AO cost; the AO-off sample must not be interpreted as a promise of a fixed speedup.
Raw data and preset screenshots: [quality-final.json](quality-final.json),
[Low](quality-final/anderson-low.png), [Balanced](quality-final/anderson-medium.png),
[Balanced without AO](quality-final/anderson-medium-no-ao.png),
[High](quality-final/anderson-high.png).

## Verification

- 31 unit tests pass, including texture color-space roles, explicit glass/recess
  classification, authored-map preservation, static-batch bounds/triangle totals,
  mirrored facade winding, independent colliders, HDR source extraction and wind controls.
- Production TypeScript/Vite build passes.
- Existing Playwright smoke/movement, collision, jump, streaming, campus replacement,
  synthetic fallback and native Gaussian comparison/failure regressions pass.
- Strict campus/SPZ regressions use the immutable snapshot because Claude published
  while an initial test was running. That first live hash assertion correctly caught
  a concurrent source export; it was not ignored or worked around by changing assets.
- Continuous W/mouse traversal of the passage passes in both directions on the live
  export. [Movement traces](passage-regression-walks.json).
- A separate fresh live check loads all five priority models, explicit infrastructure
  and the updated quadrangle, and verifies actual WASD movement without synthetic
  fallback. [Live state](current-live.json), [current quadrangle](current-live/new-quad-publisher.png).
- Wind is verified by pixel differences at a specific nearby tree, with the same held
  camera and no UI in the measured crop. Wind-on changes
  1,058,896 pixels by more than two channel levels;
  wind-off changes 0. [Pixel evidence](wind-proof.json).

Logs: [unit tests](unit-tests.log), [build](build.log), [movement/streaming](browser-regression.log),
[campus](campus-regression.log), [Gaussian](splat-regression.log).

## Representation and ownership

Validated standalone Hamlin and Washburn models remain the default alongside Albert
Long, Anderson and Gates. Hybrid requests are rejected while alignment is unvalidated.
Gaussian comparison switches Hamlin/Washburn visuals exclusively, retains region
containment, and bypasses geometry AO. The optional comparison still decodes the
original 524,288-splat reconstruction; original SPZ/GLB/collider bytes remain unchanged.
Missing SPZ keeps the architectural fallback, with unchanged physics.

Claude concurrently changed 7 baseline files and added
6 quadrangle asset files. Those publisher changes were preserved.
The renderer's matched pairs deliberately exclude them, so new materials and
quadrangle geometry are not incorrectly credited to this engine change.
[Source hash audit](source-audit.json). No paid API, new photographic reconstruction
or external asset download was used. Existing local asset sources/licenses remain
in [ATTRIBUTION.md](../../frontend/public/environment/ATTRIBUTION.md).

## Remaining limitations

This is a substantial physical rendering upgrade, not a claim of parity with a
large contemporary game's authored environment. Source UV repetition, inferred
facades, simplified openings, generic context buildings and incomplete interiors
remain visible. Subtle shader variation does not replace Claude's ongoing material work.
Glass reflects the HDR sky/environment, not ray-traced nearby buildings or invented
lit rooms. Raster PCF shadows and screen-space AO are not full global illumination;
AO can miss off-screen occluders and foliage relies on authored/contact/sun shadows.
The sky is a static local 2K HDR panorama. Grass remains a textured surface rather
than individual near-field blades. Some terrain/constructed-surface geometric seams
and photographic alignment defects require source improvements, not rendering masks.
Hybrid remains disabled. No geographical repair or collision redesign was attempted.

Implementation/material contract: [PHYSICAL_RENDERING.md](../../contracts/PHYSICAL_RENDERING.md).
