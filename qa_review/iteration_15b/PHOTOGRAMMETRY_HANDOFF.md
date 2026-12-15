# Rendering-owned photogrammetry contract

15 December 2026. No campus.json or Claude asset changes are required. Publication is a separate validation decision; the production mesh registry is deliberately empty pending production material/alignment review. Claude's experimental `campus/nextgen/` publication is now present and was audited separately below.

Publish GLB files and their dependencies under `frontend/public/reconstruction-assets/meshes/`, then add rendering-owned entries to `mesh-zones.json`. The origin must exactly match the campus origin. Positions/bounds are campus local metres: X east, Y up, Z south. Rotation is XYZ Euler radians, scale is positive XYZ. Export local geometry and apply the campus translation exactly once. Do not bake [168,-13,75] into vertices and repeat it in position.

```json
{
  "version": 1,
  "origin": {"lat":41.08413696,"lon":29.05080132,"elevation":101.118},
  "zones": [{
    "id":"example-unvalidated-photogrammetry",
    "validated":false,
    "position":[168,-13,75], "rotation":[0,0,0], "scale":[1,1,1],
    "bounds":{"min":[180,-20,50],"max":[220,5,90]},
    "replaceAssetIds":["arch-BSC-018"],
    "coexistenceValidated":false,
    "levels":[
      {"distance":0,"url":"meshes/example-near.glb","sha256":"<64 lowercase hex>"},
      {"distance":45,"url":"meshes/example-far.glb","sha256":"<64 lowercase hex>"}
    ],
    "releaseDistance":120
  }]
}
```

The example is not a validation claim. Unvalidated entries do not load. Bounds describe only the photographed replacement volume, not the whole campus. `replaceAssetIds` identifies the old visual roots to clip inside that volume. Old visuals remain until the hash-verified replacement is ready; a failed load never creates a visible hole. A streaming LOD keeps the previous resident mesh until its replacement is ready, with 3 m threshold hysteresis. Inactive meshes/materials/textures are disposed. In-flight requests leaving the release radius cannot later publish stale visuals.

The loader has no Rapier reference and creates no collision geometry. Preserve building colliders, terrain and ramp data independently. Mesh bounds also exclude localized Gaussian proxy surfaces by default. `coexistenceValidated:true` is reserved for explicitly tested, non-overlapping aligned surface ownership, not a way to hide alignment errors. Do not approve it without matched rotations/walking and control-point residuals.

Supported material roles: base colour and emissive sRGB; normal, roughness, metalness and AO linear. Existing GLB PBR maps are retained, anisotropy capped at 8. Use a second UV set where authored AO requires it. Standard glTF has no lightMap field: baked indirect light should use an agreed extension/plugin or an authored baked colour/AO workflow; the loader only preserves a Three material lightMap if a loader extension has already supplied it. Keep window names explicit and avoid baking reflective glass onto black openings. The loader does not generate indirect lighting or infer physical glass.

Use KTX2/Basis textures with mipmaps for large maps, and precomputed LOD GLBs. GLTFLoader is wired to the bundled KTX2 transcoder and Meshopt decoder. External dependencies resolve relative to the GLB directory. Only GLB bytes are currently SHA-verified; embed textures or provide an additional dependency hash ledger before production use. Draco decoding is not configured; use plain or Meshopt geometry. Meshopt and real KTX2 payloads still need validation against Claude's first compressed publication. The browser canary verifies GLB replacement, two LOD thresholds, disposal and corrupt-hash fallback using a byte-identical existing architectural model; it does not claim new photogrammetry quality or real simplification.

For each publication provide source/license, world transform, bounds, file sizes/SHA-256, near/far mesh counts and texture budgets, control points with residuals, ground height comparison, accepted camera regions, surface ownership, and known missing surfaces. Keep originals immutable.

## Derived photographic surfaces

`frontend/scripts/prepare-photo-surfaces.py` reads existing SPZs and the registered calibrated image/mask dataset. It creates separate derived SPZ surface partitions and a 4096px masked colour atlas under reconstruction-assets/surfaces. `sync-photo-surfaces.py` copies their hashes and metadata into the rendering registry. No source SPZ, camera, photograph, GLB or geographic file is rewritten. Both scripts run locally without requests/training.

The current ground ownership seam is campus x=178: pilot west, multi-view east. Facades are multi-view only. Gaussian membership is filtered by plane/ribbon support and axis size; facade detail is deliberately retained. Ground is visible only close to its ribbon and matching physical depth. The shader also checks actual Gaussian centre depth against proxy depth and foreground architectural/vegetation depth. These are conservative runtime approximations, not surveyed watertight surfaces.

Photo-colour support fractions measure successful masked image samples in each atlas tile. They are not percentages of geometrically validated facade area. The bake rejects transparent/sky/person masks, green vegetation, weak nearby Gaussian support and inconsistent colour. Runtime projection guards surface normal and keeps authored normals/roughness/AO and live lighting. It blends up to 55% photographic base colour; it does not bake an entire image over the screen.

## Recovery

The pre-iteration renderer files and registry are under `snapshot/`. Use `?legacyPhoto=1` for the retained heading-gated preview comparison. Architectural mode always remains available. Rendering-owned new assets/modules can be disabled independently. Do not restore the entire repository or roll back Claude's simultaneous work.

## Localized photographic ray confidence

For native facade support, retain `region.validViews.direction.headings` on the internal surface candidate. These are observed camera positions in the campus frame with yaw in radians (0 looks north/-Z, -pi/2 looks east/+X). The localized mode interprets them as an observed **ray field**, not a gate on the player's head direction: a Gaussian/visible surface uses the ray from the eye to that surface. Up to twelve angular bins retain the strongest nearby source observations, with 3–8 m positional fading and 25–55 degree ray-cone support. Camera rotation never changes a fixed world's per-surface confidence by itself. Ground ribbons use their separate position/depth checks.

Do not remove these observations simply to expose a wider native splat. Unsupported facade rays use the stable photo-textured architectural fallback. The current connected pilot uses one shared atlas/confidence field; a new independent localized atlas needs its own palette grouping or a regenerated shared atlas. The generic full-zone comparison registry and independent mesh registry already accept multiple zones. This initial baker is not an unlimited atlas streamer.

Only stone/trim materials receive facade photographic base colour and qualify for native facade ownership; roofs, rails and window/glass/opening materials retain their authored response. The native composition additionally checks calibrated photo-colour agreement, surface/foreground depth and source-ray confidence. The proxy's nearest-filtered float target packs expected RGB for this test. These confidence tests are experimental and do not constitute geographic approval.

The internal surface candidates use a reversible largest-axis fade from 0.25 to 0.55 m. Analysis of the derived compact data leaves 99.14% of pilot and 93.38% of multi-view Gaussians unchanged; 0.05% and 1.47%, respectively, are fully rejected. The intermediate points fade rather than being permanently removed. Full original candidates remain available in comparison. See outlier-analysis.json.

For ground preparation, the published observed_headings Y is camera-eye height. The current source ground estimate subtracts 1.19 m from that source path. Do not subtract it again from the already adjusted engine body-reference path. Runtime body/eye offsets and source eye height are different concepts; visual mode must never move the physical surface to compensate.

## Late-arriving Step 15A publication

Read `experiments/nextgen/REPORT.md` and `frontend/public/campus/nextgen/manifest.json`. All seven published GLBs match their declared hashes. The two building transforms match the campus architectural registrations. Their rounded unique-vertex sets have identical counts and a maximum bidirectional nearest-vertex discrepancy of 0.000142 m; this supports the publisher's unchanged GIS geometry statement, within export/rounding precision. It does not validate photographic registration at every texel.

[Audit](nextgen-publication-audit.json) and [proposed mesh registry](nextgen-proposed-registry.json) provide concrete input for the new loader. Proposed entries remain `validated:false`. The browser-only canary loads both actual building GLBs through the implemented lifecycle, locally replaces the old visuals, and keeps collider counts identical before/after. These files were not copied over production assets or silently promoted.

The published base colour contains filmed lighting. With the current PBR illumination and approximate photographic normals it produces dark facades and visible shading/aliasing artifacts. An unlit diagnostic tests the publisher's as-filmed suggestion, but sacrifices the physical material response sought by this iteration. The appropriate next publication is the existing exporter's **delit albedo variant**, with calibrated normal strength and clear observed/inferred coverage. Review matched sunny/shaded gameplay before selecting a production material policy. Ground-detail relief also needs a dedicated depth/intersection inspection; its published p90 height difference of 0.773 m includes stairs/furniture and is not a blanket terrain adjustment.

The audit also corrected the replacement shader to apply batching/instance transforms before testing world-space bounds. It previously used only the object model matrix. The GPU canary renders two instances of one mesh, one inside a registered replacement bound and one outside, and checks that only the inside instance disappears. This fix affects replacement visuals, not collider placement. The production registry remains empty, so the main walking recording is unaffected by this late loader correction.

Observed texel shares are approximately 32.3% Hamlin, 31.6% Washburn, 15.8% ground and 35.9% ground detail. The remainder is inferred/original material, not measured photographic coverage. LOD1 reduces texture resolution, not geometry complexity. The optional dense ground overlay was not enabled in production.
