# BOUNverse working instructions

## Mission and starting point

Build near-photorealistic, continuously explorable browser campus experiences while preserving reliable gameplay. The current strongest playable representation is **Production daylight**, using conventional photo-textured meshes. Gaussian Splats remain optional, bounded experiments/comparisons.

Before changing anything, read:

1. [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) for the current implementation, Git state and priorities.
2. [Latest QA](qa_review/iteration_18b/QA_REPORT.md), [visual review](qa_review/iteration_18b/VISUAL_REVIEW.md) and its screenshots/recording.
3. [18A publisher contract](ENVIRONMENT_ASSETS_HANDOFF_18A.md), the actual `frontend/public/campus/production/manifest.json`, and the latest sections of [shared rendering handoff](NEXTGEN_RENDERING_HANDOFF.md).
4. Relevant contracts and source modules listed in the project handoff.

Older README/contract/report paragraphs describe historical implementations. Current code, actual publication metadata and final 18B evidence supersede old default-splat, hemisphere-0.8, pending-lightmap and decoder-future statements. Read chronology; do not reinstate obsolete behavior.

## Ownership and preservation

- Claude/publisher owns `pipeline/`, `data/`, `frontend/public/campus/**`, and asset-generation sources/publications under `experiments/nextgen/`. Preserve original SPZ, GLB, textures, terrain, manifests and geographic positions.
- Codex normally owns frontend integration/runtime/tests, `frontend/public/environment/**`, renderer-owned reconstruction copies/registries, `frontend/public/infrastructure/**`, and `qa_review/**`.
- `contracts/**` and `NEXTGEN_RENDERING_HANDOFF.md` are coordination surfaces. Extend contracts backwards-compatibly and document exporter requirements. Do not silently change Claude's export contract or data.
- Unless the owner explicitly changes scope, do not write `campus.json` or other publisher assets. Make reversible runtime adaptations or renderer-owned derivatives with provenance. Preserve source hashes and licenses.
- The working tree contains valuable uncommitted and untracked work from both contributors. **Do not reset, clean, stash, checkout over, delete, regenerate or bulk-stage it.** Inspect `git status` before work. Untracked runtime modules/assets are part of the current implementation, not disposable scratch files.
- No paid APIs, paid assets, cloud GPU services or additional reconstruction jobs. Do not redesign the UI, replace the engine, or change geography to conceal rendering defects.

## Technical invariants

- Keep Three.js **WebGL2** + Spark 2.4.0. The isolated WebGPU experiment failed Spark compatibility and is not a production migration plan.
- Keep visuals independent of Rapier terrain, building colliders, staircase ramps, pedestrian support and navigation/water boundaries. Representation changes must not change walkability.
- Campus coordinates are metres: **X east, Y up, Z south**. Apply published transforms once. Brush W-to-campus anchor `[168,-13,75]` is not a second transform to reapply to already placed geometry.
- Preserve Architectural, NextGen, Production daylight/reference/experimental baked, Photorealistic Preview and Comparison modes, synthetic fallback, movement, minimap and developer tools.
- Do not restore the old 220 m automatic photographic priority or whole-scene heading switches. Do not enable unvalidated overlapping hybrid imagery, hide entire terrain, or mark candidates geographically validated to bypass guards.
- Keep architecture visible until replacements are ready; restore clean fallback on failure/unload. Suppress only covered visuals, never physical ground.
- Production daylight uses Neutral/exposure 1, sun-suppressed IBL 1.15, direct sun 2.8 and hemisphere 0 after HDR readiness. Baked diffuse replaces sky/fill; retain direct sun/specular and apply AO once. Production bypasses global GTAO. Baked mode remains experimental.
- Never bind a bake to changed geometry/UVs. Match exact GLB/material/LOD hashes. For v18 support-conformed ground, validate without flattening curbs/steps. `supportValidation.valid` is a visual-coverage gate, **not** complete alignment certification; inspect `alignmentComplete` and `reviewRequired`.
- Expand quantized integer transform attributes to float before baking node matrices. Restore packed wind pivots after dequantization, once; pivots may be on ancestor nodes. Preserve v18 trunk-base origins rather than bounding-box recentering.
- Wind's final per-asset `v1-final` layout and publisher handoff override contradictory legacy top-level descriptions. Keep identical colour/depth/distance deformation and anchored roots. Use profile uniforms, not per-species shader literals.
- Classify tree/leaf materials explicitly: `street` is not a tree; `broadleaf_bark` is not foliage. Preserve the provisional transmission calibration and its documented source limitations; do not indiscriminately brighten foliage or reflective openings.
- Keep Low/Balanced/High/Ultra configurable, instancing/LOD/resource disposal intact, and loading nonblocking. Maintain shared KTX2 Sources with owned texture clones and the bounded prefetch policy.

## Working and verification

Use the existing server when available: `http://127.0.0.1:5173/?production=1`. Add `dev=1` for collision/wireframe/fly/camera/wind inspection. Do not terminate user browsers, publisher jobs or the main server when cleaning up owned QA processes.

Run commands from the correct directory; see PROJECT_HANDOFF for exact PowerShell commands. Standard checks are `npm test`, `npm run build`, and, with the dev server running, `test:browser`, `test:campus`, `test:splats` in `frontend`.

For visual changes, inspect actual gameplay, capture matched camera/FOV/preset/resolution, test continuous WASD in both directions, and measure sustained RAF frame times/loading/stalls. Preserve failed attempts and distinguish source, rendering and geographical uncertainty. Unit tests, candidate visibility, PSNR and stationary FPS do not establish visual realism.

Run GPU QA sequentially. Do not edit app sources/public assets during an active capture: Vite reloads invalidate evidence. Check logs/process identity before diagnosing a hang. Encode video after timing tests; capture cadence is separate from renderer FPS.

Use a new QA iteration for new work. Existing 18B scripts overwrite their evidence and some helpers are historical; follow `qa_review/iteration_18b/README.md`, not old runners or implementation patch scripts. Do not rerun asset publishers or archived patch scripts as setup.

Update PROJECT_HANDOFF after substantive work, including current validation, limitations and ownership coordination. Describe what was actually verified; retain the near-photorealistic objective without claiming the remaining prototype visuals are finished.
