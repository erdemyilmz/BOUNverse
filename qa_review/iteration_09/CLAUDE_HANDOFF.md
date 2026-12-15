# Claude handoff: pilot rendering validation

The frontend now accepts multiple independent photographic zones and candidates through the renderer-owned registry documented in `PHOTOGRAPHIC_ZONES.md`. No campus.json/geographical edits are required. Please propose metadata separately; the renderer registry and immutable test copies are owned by frontend integration.

The first published draft was detected during integration. An unchanged copy of `frontend/public/campus/atlas_pilot/work/draft32.spz` is staged under `frontend/public/reconstruction-assets/` with a SHA256 filename. The original and its transform were not modified. Placement follows `data/atlas_refined/render_jobs/job_draft32.json`: metric Y-up W coordinates, translated by `[168,-13,75]`, identity additional rotation/scale.

The 32-frame draft is distinct from the now-published refined144 output and has NOT passed representation validation. It is available in developer Comparison mode only, conservatively restricted to the established passage bounds. Photorealistic mode keeps architectural fallback. No unvalidated architectural/photo blending is enabled.

Matched 2560×1440 screenshots are in `qa_review/iteration_09/candidate-comparison/`: architecture, original Atlas, and draft32 at exactly the same camera/FOV. Draft observations:

- The left (Hamlin-side) facade is absent from the comparison viewpoint. Do not declare complete coverage across both halls.
- The right photographic facade exists but nearby detail is blurred/stretched. Review held-out views and depth alignment rather than increasing saturation or sharpening.
- Captured pavement and procedural walking surfaces disagree visually. Real terrain/ramp/court colliders remain unchanged and traversable. Do not set groundCoverageValidated until measured ground residuals and both-direction route tests pass.
- Trees, background fragments and reflective/sky-like surfaces remain unreliable. Publish conservative clipping/valid-view masks; preserve legitimate facade surfels. Runtime filtering removes oversized/needle outliers reversibly.
- The existing GIS control-point report is horizontal (XZ). Please export actual raw-SPZ and campus-local XYZ correspondences with provenance/residuals before enabling validated or blendValidated. A horizontal fit alone does not establish vertical alignment or photographic coverage.

Required final export: immutable SPZ; both transform stages; common geographic origin; recorded valid camera/view region; explicit complete replacement volumes; at least three well-separated, non-collinear 3D control points; ground-depth residuals; coverage exclusions; held-out facade views; source/candidate identifier and SHA256. The optional replaceProceduralVisuals flag requires validated complete coverage before props/vegetation are visually suppressed.

Please do not overwrite the old Atlas reconstruction, architectural models, campus colliders or navigation geometry to fit a candidate. The photographic layer has no physics interface. Registration changes should be proposed through the separate renderer contract. Existing passage paths remain walkable even where the draft's visible ground is incomplete.


Refined144 C1 clean is now integrated as an additional experimental candidate. Its unchanged SPZ v2 contains 1,852,490 Gaussians (raw C1 has 2,000,000); the source cleanup is Claude-owned. The transform is copied exactly from job_C1_clean.json. See refined_provenance.json and the four-way candidate comparison.

The refined candidate also fails visual promotion: large blurry near-camera clouds and coloured elongated streaks obscure facades/ground. These artifacts reproduce in the reference Atlas renderer at the same camera without BOUNverse's region filters. The reference QA only normalizes its browser-response import map to the same Vite Three module used by Spark; renderer logic and source files are unchanged. The original reference import map otherwise creates duplicate Three shader registries and fails to resolve splatDefines. See reference-check.json and candidate-comparison/refined-reference-viewer.png.

The reference uses the same Spark library, so this does not rule out shared Spark/export compatibility. Compare an Atlas-native or independent-decoder held-out view before definitive source attribution. Please investigate source covariance/scale and low-confidence near-camera Gaussians, depth/pose consistency and actual facade coverage. Supply known held-out camera/XYZ anchors and a verified usable view, not just a lower nominal reconstruction error or more Gaussians. Do not repair this by moving game colliders to photographic blobs. Runtime clipping cannot recover absent detail or validate ground alignment. Preserve original raw C1 and all variants for attribution; the engine's immutable test copies do not overwrite them.
