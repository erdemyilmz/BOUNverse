# Step 24.5 implementation and limits

This iteration changes renderer-owned runtime integration, tests and QA only. It preserves Three.js WebGL2 / Spark 2.4.0, source publications, campus coordinates, original geometry, Rapier shapes, walking ramps, boundaries, controls and every existing representation. No paid service, replacement reconstruction or public deployment was used.

## Selected implementation

- `spatial-batches245.ts` and `environment24-buildings.ts` consolidate the same canonical materials and vertices into bounded 1 km cohorts. All 59 source cells remain registered, with their existing LOD selection. Original cell geometry stays on the CPU for subsequent atomic cohort rebuilds; this costs about 37 MB of additional estimated scene buffers. Replacement geometry is not geographic cleanup. Three bounded preparation jobs replace the serial cell queue.
- `distant23.ts` omits canopy triangles whose three vertices are strictly inside the existing 1,600 m fragment-discard disk. A disk is convex, so these triangles were entirely invisible already. Boundary-crossing triangles remain for the original precise shader mask. Original index attributes are retained for rollback. The separate 5 km primitive-crown replacement policy is unchanged.
- `environment24-terrain.ts` uses the same covered triangle indices, positions, normals and materials, grouped into two existing terrain atlas-page draws plus the separate outer-campus coat. Forty unique distant control maps are packed into a linear texture array and a tiny cell-to-layer lookup. The protected playable rectangle and clean original terrain remain. This replaces 46 per-control distant draws, not terrain or collisions.
- `weight-png245.ts` decodes the verified 8-bit RGBA weight PNGs without Canvas premultiplication. R/G/B/A are four independent material weights; RGB must survive A=0. It uses Three's existing bundled fflate inflater and handles all five PNG row filters. Publisher files are untouched.
- `meshopt245.ts` enables the installed decoder's existing async worker path once, with at most two shared workers (one on small CPU configurations). Existing separate KTX2 workers, shared Sources, owned clones, bounded downloads and byte caches remain. No new dependency or texture-resolution reduction was introduced.
- `visible-compilation.ts` warms visible scene objects against the real scene's lighting/environment. It does not reparent assets or compile all hidden representations during the transition fence. Individual stable asset owners retain their existing preparation paths.
- Woodland begins with complete published LOD3 coverage, then loads the requested closer tiers by variant. LOD0 remains lazy. Idle views stop repacking unchanged instance buffers, while shader wind continues. Empty instanced draws are hidden. A regression test reproduces an important edge: newly ready detailed tiers must replace a provisional fallback even within a distance hysteresis band. A provisional-state flag now permits that bounded fade; ordinary resident-LOD hysteresis remains.

## Night lighting

Daylight remains Neutral / exposure 1, sun-suppressed IBL 1.15, direct sun 2.8 and hemisphere 0 after HDR readiness. Corrected Float32 ground normals and authored AO-once behavior remain. Production still bypasses global GTAO.

Night has an illustrative moon key of 0.12 and a low sky/ground hemisphere fill of 0.14. The environment intensity remains 0.20. A bounded period-based exposure adjustment eases toward 1.45 at night and back toward 1 in daylight; this is not a measured image-histogram auto-exposure or calibrated lunar photometry.

The practical pool uses mapped globe/bollard positions as omni emitters and directional facade/banner lighting as spots. High/Balanced/Ultra have two omni plus two spot slots; Low has one contributing slot of each kind. There is one High/Ultra spot shadow and no point-light cube-shadow passes. Positions and illustrative candela values are retained. Fixture angular distributions remain assumptions pending publisher photometry.

Slot assignment retains hysteresis and fade before relocation. Crucially, shadow participation stays structurally stable while a lamp fades to zero: toggling `castShadow` by gain caused a cold shader-layout stall during the experiment. The final browser control fades all powers out/back without changing its 706 resident shader-program count; p95 16.8 ms / worst 16.9 ms in that capped held-camera control. This is separate from sustained walking performance.

The paths and an entrance are easier to identify. Wide unlit lawns, opaque openings, some black facade areas and bright foliage edges remain. No arbitrary reflective material was applied to dark openings. Accurate window interiors, night occupancy and fixture photometry require semantic source data.

## Character interface

`character-bridge.ts` observes immutable copied feet position, velocity, heading, grounded/fly state and bounded animation delta. It owns no Rapier body or camera, creates no placeholder model and remains empty/inactive in first-person gameplay. Adapter `forwardAxis='+Z'` supplies the half-turn correction to the camera/controller's -Z convention without baking a skinned asset's nodes. See `contracts/CHARACTER_VISUAL_INTEGRATION.md`.

Claude published the final v25 character while QA was ongoing. It is not automatically loaded or made playable in this rendering iteration. Final model, rig, clip and material validation belong to its subsequent integration.

## Controlled experiments not selected

All reports and failed attempts are retained.

- Simultaneous full v23/v24 startup preparation increased the observed background wait in the initial experiment. It was reverted; current v24 starts after v23 commitment, with bounded cell preparation. `production-atmosphere.ts` matches the baseline source.
- A broad static-transform cache produced 95.0 → 97.2 → 74.0 FPS in reference/cache/reference windows. That small, drifting result did not justify its future animated-parent risks. No broad matrix freeze was promoted.
- Native Three BatchedMesh / WEBGL_multi_draw retained all building geometry and reduced logical submissions 683 → 579, but measured 86.5 → 85.3 → 82.0 FPS in reference/multi-draw/reference windows. Extra matrix-texture/culling work did not establish a throughput gain. It was not integrated merely to improve a draw-call counter.
- An initial baseline timed out during startup; its empty/error-free ledger is retained. The early all-spot/weak-fill night variants and the parallel-startup private build assets are archived.
- Two input tests raced Chromium's `pointerlockchange`: the traced keydown preceded the application's stale-key cleanup by 7.7 ms. Smoke and streaming harnesses now await the actual event before injecting WASD. Movement, collision and boundary assertions were not weakened, and application input handling was not changed.

## Daytime findings and unresolved work

The optimization preserves the detailed campus assets, vegetation, texture scales, full QHD buffer, anisotropy and High shadow resolution. It does not remove expensive improvements indiscriminately. Paving folds/seams, apparent wheel/contact offsets and inferred skyline/plinth geometry remain source/alignment issues; no geographic shift was used to conceal them. Explicitly identified glass retains its existing physical material path. Dark unclassified openings remain dark rather than being turned into mirrors.

CPU samples show substantial geometry-attribute checks, material/program setup, uniform uploads and matrix work. Distant scenery, shadows and alpha vegetation have measurable costs, varying by view. First visibility, GPU uploads/compilation and GC still produce stalls. Source PNG/JPG residency remains large. Resource accounting is an estimate of resident scene data, including hidden CPU geometry; it is not driver VRAM telemetry.

The 90 FPS / p95 below 20 ms goals are not met consistently. Keep the full failed and successful timing ledgers, especially the 1.35 s final uncapped stall, rather than substituting a favorable static FPS sample.
