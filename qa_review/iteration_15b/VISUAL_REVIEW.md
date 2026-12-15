# Independent sampled visual review

15 December 2026. The implementation improves continuity, but **the requested coherent photographic open world has not been achieved**. Registration, successful decoding and a nonzero photo mask are not evidence of convincing visual coverage.

## Method and conservative coverage estimate

Reviewed the actual 2560×1440 gameplay recording, its QHD screenshots and the nominal five-second contact sheets. Samples 1–4 show startup/welcome and sample 47 lies beyond the 228.4-second source duration; exclude them. The remaining 42 samples cover normal gameplay, camera rotations, lateral movement, the passage, cafe, court and return walk. This is a subjective time-sampled proxy, **not a surveyed percentage of route length**. Standing camera inspections receive more samples than fast walking.

A sample qualifies as convincingly photographic/photo-textured only if campus-specific photographic detail materially improves a visible surface without an obvious local distortion dominating it. Generic PBR stone/grass textures do not qualify. This intentionally does not award credit merely because a photo source loaded.

| Classification | Samples | Count | Share |
|---|---|---:|---:|
| Useful local photographic detail; still a mixed architectural scene | 20 | 1 | 2.4% |
| Partial photographic detail compromised by warping, seams or close-range blur | 15, 17–19, 21 | 5 | 11.9% |
| Predominantly architectural fallback or distant detail insufficient to qualify | 5–14, 16, 22–46 | 36 | 85.7% |
| Coherent predominantly photographic whole scene | None | 0 | 0% |

**Conservative accepted coverage proxy: 1/42, or 2.4%.** It is an estimate of accepted local photographic contribution at sampled times, not a claim that 2.4% of the physical campus is reconstructed. Photo-colour projection also contributes in some fallback views, but its presence alone does not meet the visual-quality criterion. Coverage expansion remains a failed/partial acceptance item, despite the successful continuity and walkability tests.

## Evidence

![Quad and approach, samples 1–16](video-review/contact-1.jpg)

The quad remains stable through the rotation. Pale lawn, repeated paving/stone, coarse hedge cores and incomplete distant geometry remain apparent. This is cleaner continuity, not a photorealistic quad.

![Passage, close-up, cafe and court, samples 17–32](video-review/contact-2.jpg)

Sample 20 has useful stone/facade photographic detail. Samples 17–18 and 21 show warped facade detail or mismatched boundaries. Sample 19, around nominal 90 seconds, shows a **high-severity close-wall blur/elongated fragment** contained on the architectural wall. It no longer obscures the wider campus, but is still unacceptable for a polished unrestricted photographic mode. The court is functional architectural fallback.

![Reverse route and region exit, samples 33–47](video-review/contact-3.jpg)

Reverse views stay stable, predominantly architectural. Texture continuity and grass realism remain inadequate. Final sample 47 is excluded from the metric.

## Threshold investigations

The normal preview uses surface-local observed rays rather than whole-scene camera-heading switching. The matched four-position rotations reduce global availability changes from eight to zero; local material/mask edges still change and must not be counted as solved.

An isolated runtime experiment widened facade distance support from 24–38 m to 55–90 m. At the tested overview this changed native pixel coverage from zero to approximately 0.3%, without creating meaningful convincing coverage. The wider threshold was not adopted. See [range experiment](range-experiment.json).

A separate reversible angular-size filter, fading largest Gaussian sigma/distance over 0.02–0.045, removed the near-wall photographic blur but also removed all native contribution in that test (11.9% to zero). It was not adopted as a quality improvement. The current runtime retains the architectural fallback and bounded photographic preview; [angular experiment](angular-experiment.json) records both views. Original assets were untouched.

## Required source improvements

- Publish geometrically aligned textured meshes or better constrained local splats for wall close-ups, window reveals, balconies and cafe ivy, with control-point residuals against the architectural model.
- Add calibrated reverse and lateral coverage across the lawn and court-to-passage turns; the source's single held-out reverse image does not establish unrestricted coverage.
- Supply texture/mesh LOD and compressed texture variants with hashes. The renderer handoff supports testing them without changing physics.
- Review real photographic ground against the physical terrace and stairs before expanding any procedural-surface suppression. Preserve the complete base world where agreement is unverified.

These needs are documented for Claude; no messages were sent or Claude-owned assets edited.
