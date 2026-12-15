# Iteration 10 — final Atlas hybrid integration

14 December 2026. Completed playable integration of Claude's actual final C2/cleaned-original hybrid. **Superseded as the preferred preview by [Step 13B local Brush](../iteration_11/QA_REPORT.md)**; both Atlas variants remain registered for comparison.

Final source identity:

- `hybrid.spz`: 23,263,908 bytes, SHA-256 `12d48644083ab2be6575b20b1856e10253912653b0f990e114c293b3315054a8`.
- Regenerated `hybrid_conformed.spz`: 23,264,149 bytes, SHA-256 `bad4f41d994635c83fb33f0fee2dc05a66b838b7aeca0c0973a8f63cc7e702f4`.
- Both have 1,402,924 Gaussians, SPZ v2, SH0. Neither contains C1. Source manifest composition: C2 around Güney Meydan, cleaned original in passage and court.
- Runtime anchor `[168,-13,75]`, identity inner transform. Hash-named frontend-owned copies preserve original source assets. Every load verifies SHA-256. All validation/blending flags remain false.

Read `candidate.json`, `transform.json`, `viewing_regions.json`, `bounds.json`, `ground_field.json`, `physics_refs.json` and the final author report. Publication changed during integration: corrected terrain became `f04abf…`, followed by a regenerated conformed asset. The old `6c64fd…` conformed export lay about 4.3 m below the corrected entry ground and was not used as the final recommendation. Raw geometry agreed within about 2 cm at entry; regenerated conformed agreed within about 1 cm. These are local path/support diagnostics, not geographical certification. [Pinned final metadata](inputs/final_publication/candidate.json), [terrain/campus snapshot](current_dataset.json).

Actual BOUNverse Chromium QA at QHD included matched architectural / conformed / raw screenshots at four views, 90°/180° turns, lateral movement, coverage exit, and full continuous forward/return walking. Both full-route walking trials passed without stalls. Native visuals remain independent of physical terrain, stair ramps, colliders and boundaries. A separate photographic pass avoids overlapping procedural ground depth; known covered architectural roots are omitted visually during the pass and restored afterward. Damaged legacy mesh is not used as fallback. Clean architecture remains outside coverage.

The source bounding boxes and reversible Gaussian filters suppress sky shells and distant fragments. Photographic vegetation still has soft edges, and forced reverse views remain poor. This experiment was not promoted to unrestricted normal production coverage.

## Matched views

All three captures per row have identical recorded camera pose/FOV. Links use filename suffix `architectural`, `hybrid_conformed`, `hybrid`.

- guney-meydan: [architectural](gameplay/guney-meydan-architectural.png), [conformed](gameplay/guney-meydan-hybrid_conformed.png), [raw](gameplay/guney-meydan-hybrid.png).
- hamlin-approach: [architectural](gameplay/hamlin-approach-architectural.png), [conformed](gameplay/hamlin-approach-hybrid_conformed.png), [raw](gameplay/hamlin-approach-hybrid.png).
- passage: [architectural](gameplay/passage-architectural.png), [conformed](gameplay/passage-hybrid_conformed.png), [raw](gameplay/passage-hybrid.png).
- cafe-terrace: [architectural](gameplay/cafe-terrace-architectural.png), [conformed](gameplay/cafe-terrace-hybrid_conformed.png), [raw](gameplay/cafe-terrace-hybrid.png).

[Continuous actual-game recording](gameplay/continuous-gameplay.webm) · [raw states and walking samples](gameplay.json).

## Recorded-run performance

RTX 4080 Laptop / Chromium 160, 2560×1440, Balanced. These samples include QHD video encoding and earlier diagnostic/shader overhead. They must not be compared directly with later unrecorded measurements.

| View | Architecture FPS | Conformed FPS | Raw FPS |
|---|---:|---:|---:|
| guney-meydan | 30.4 | 28.7 | 21.6 |
| hamlin-approach | 30.7 | 27.3 | 27.6 |
| passage | 53.7 | 37.2 | 40.6 |
| cafe-terrace | 74.2 | 78.5 | 78.8 |

The final current renderer was subsequently measured without recording in [Step 13B](../iteration_11/performance.json), including the final Atlas conformed candidate. Use that report for clean sustained performance rather than these recording-affected values. It also verifies unchanged collider handles/shapes/transforms, all nearby stair routes and failure fallback.

The normal top-bar preview and comparison selectors now expose the final Atlas variants beside Brush. The current exclusive transition policy replaces the earlier unvalidated dissolve: appearance changes remain visible and are reported rather than hidden by overlapping representations. No original SPZ/GLB, campus.json, terrain or Claude-owned geographical files were overwritten; no paid requests were made.
