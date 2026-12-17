> **Current 19B results with the published 19A assets** — [QA](PUBLISHED_QA.md) · [Visual review](PUBLISHED_REVIEW.md) · [Gallery](published.html). The earlier 18A pass below is retained for comparison.

# Step 19B · Güney Meydan

[Local daylight](http://127.0.0.1:5173/?production=1) · [Camera comparisons](comparison.html) · [Scene review and priorities](VISUAL_REVIEW.md) · [Test procedure](README.md)

**Verdict.** The connected route is playable in both directions. The grass and foliage are more convincing, and the exposed side of stair 162852684 is closed. The registration, missing architecture, paving banks, distant silhouettes and frame stalls still limit realism. Keep daylight as the default.

## Integration

The [18A manifest](../../frontend/public/campus/production/manifest.json) available during capture had seven buildings and 49 library assets. The 19A working files supplied the selected photos, lawn and provisional leaf color targets. No new building or terrain publication was registered by the renderer. See the [shared handoff](../../NEXTGEN_RENDERING_HANDOFF.md) before accepting replacements.

- The terrain uses a single mipmapped WebGL2 array with five albedo, GL normal and occlusion/roughness/height triplets plus two independent linear control layers. The renderer blends color, normal, roughness and AO and leaves height unused. Weight normalization preserves the residual base, with a 4 m boundary fade and mapped green coverage. The native short-grass patches have wider coverage, increased near-camera acceptance and the same control-map variation on near/far blades. Ordinary paths and sports surfaces retain priority. The shader preserves fallback when the new array is unavailable.
- [Linear material calibration](calibration.json) is keyed to 28 specific old GLB master hashes. It adjusts foliage reflectance and specular response while retaining the branch shader, authored color, roots and original shadow geometry. The centered coverage ramp works with four-sample MSAA on this system. [Diagnostic variants](ab.json) include the local reflection probe, glass calibration, PCF, normals and transmission. See the visual review for the results.
- The runtime fills visual ground coverage by texel-center triangle union into a 4096 × 3072 single-channel texture. A separate vertical return uses existing curb edges and stone texture along the exposed railing side. It is excluded from the lightmap bindings and has no collision component. The 183 [cross-stair probes](after.json) hit terrain 170 times. Of those, 136 terrain hits were above the treads, with zero unmasked high hits. The separate paving validation still reports 180 samples over 2 cm, maximum 0.6073 m. This is a visual repair only.
- The store permits three concurrent decodes, groups up to three compact texture uploads within a 2 ms scheduling window and retains the 48 MB predictive compressed-buffer limit. A single upload or compile can exceed this window. Short grass starts decoding before the scatter finishes. The scatter yields on a CPU time budget. Native plants, shared texture sources, shader preparation and fallback stay in the readiness check.

## Measurement

RTX 4080 Laptop GPU, Chromium ANGLE D3D11, 2560 × 1440. Fresh browser means a new context in a new Chromium process on the local server. Disk, OS and driver caches may be warm. The reload is another navigation in that same context. Campus routes use no-store. Loading checks used Balanced and the interactive route used Ultra. The initial mix was in place for these measurements.

| Run | Grounded | Selected visuals |
|---|---:|---:|
| [Benchmark](benchmark/report.json) fresh | 7.82 s | 23.03 s |
| Benchmark reload | 4.04 s | 11.52 s |
| [Resource audit](startup/report.json) fresh | 8.75 s | 23.81 s |
| Resource audit reload | 3.32 s | 10.53 s |

The 18B reference was 25.11 s. These are separate local observations, insufficient to attribute a controlled speedup. The expanded resource log measured 222.37 MB fresh and 174.77 MB reload across the full development page, including 108.97 / 108.74 MB under campus/production. New lawn content transferred 2.17 MB fresh, and the first audio mix 0.65 MB after activation. Resource Timing transfer sizes include overhead. The older 87.86 MB decoded-body figure covered a different resource sample.

[Unrecorded route](final/walking-interactive.json) · [Frame summary](metrics.json). The route follows the registered headings through the lawn, historical approaches and passage, visits the terrace and court and returns using continuous keyboard and mouse input. The court excursion is outside the measured forward/return windows. The forward route includes two slower rotations. The two separate traversals differ in turn speed and cannot be treated as a controlled 18B comparison.

| Ultra window | Mean RAF FPS | p95 ms | p99 ms | Worst ms | Over 50 ms |
|---|---:|---:|---:|---:|---:|
| Outbound | 108.9 | 16.6 | 24.7 | 366.4 | 6 |
| Return | 106.4 | 16.7 | 25.1 | 100.0 | 4 |

These samples include streaming stalls. The return was near the 18B mean, and the outbound mean was lower. No claim of locked 60 FPS. The raw route log includes all sampled deltas and camera positions.

## Preservation and checks

[All preset captures](preset-check.json) bound the v18 bake with 35 active bindings, ground LOD1 on Low and LOD0 otherwise. [Full collider snapshots](geometry-proof.json) are identical across all 11 held states, including representation and wind changes, with 1,794 colliders. The serialized hash differs across separate 18B and 19B launches, so this only proves within-run mode parity. [Source verification](physical-source.json) matches the 18B infrastructure hash directly and the world hash after excluding the single visual lawn setup insertion. No walkability, support, controller, navigation or collider data was edited.

## Audio revision and validation sequence

The first route recording in `final/walking-recorded` is an intermediate attempt. Listening revealed a repeated voice in the old park wind bed and clustered footsteps when render and physics ticks differed. The revised mix uses klangfabrik’s wind-in-leaves recording and integrates fractional steps from interpolated horizontal travel. At 4.5 m/s the target cadence is about 2.9 steps/s. It drops to zero when stationary, airborne or in held inspection. The final recording is under `showcase`. [Source credits](SOURCES.md) · [Final content hashes](final-provenance.json).

The app activates Web Audio on exploration. Esc, a hidden document and mute silence the master bus. Separate stored settings control ambience and the footstep bus. The café attenuation is centered on the documented table row, with stereo panning by listener heading. Bird calls and crossfaded urban/wind windows use varied offsets and playback rates. Ground contact is classified from the registered path corridors and lawn exclusion test. Hard-surface material labels are approximations, particularly where the support polygons and footways meet.

- [Final 74 unit tests](unit-final.log) and [production build](build-final.log) pass. The Vite large-chunk warning remains.
- [Browser](browser.log), [campus](campus.log) and [native SPZ](splats.log) suites passed, including expected intercepted missing/corrupt asset requests. [Sequential check ledger](checks.log).
- Browser regressions, preset tests, collider serialization, visual comparisons and unrecorded frame timings ran before the last audio-only adjustment. The renderer and world were unchanged for the revised recording. The final build, unit suite and recorded traversal exercise the revised code. Mute and wind response are recorded in [startup](startup/report.json). Independent slider gains are recorded in the final traversal.
