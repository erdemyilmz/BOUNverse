# Hamlin–Washburn: precise cleanup requirements for Claude

Prepared from iteration 05 runtime tests; this is a handoff document only. No source cleanup or reconstruction request has been executed. Keep the original SPZ, GLB, collider and accepted geographical registration unchanged. Any cleaned version should be a separately named derived asset with provenance and an explicit review step.

## Source and frame

- Capture: seg_TMsyf4WBJ9Q_385-500s, original atlas-seg_TMsyf4WBJ9Q_385-500s-20261213T122029.spz; SPZ v2, SH0, 524,288 Gaussians, 8,798,369 bytes.
- Accepted registration: scale 0.856524110862381; Atlas XZ theta -2.6627281907601756; translation XZ [202.95105114859183,83.46061523748887]; Y translation -13.348837993376652. Three.js child yaw has the opposite sign. Parent [200.052,-19.031,80.545], rotation [0,0,0], scale [1,1,1]. Do not realign the capture to cure visual outliers.
- Bounds and thresholds below use this accepted reference-world frame, local meters, X east/Y up/Z south. They are not raw Atlas coordinates. The engine sidecar is frontend/src/reconstructions/hamlin-washburn-region.json. The 32 recorded camera points are preserved there.

## Required investigation for an offline derived cleanup

1. **Sky/peripheral segmentation:** inspect centers outside [164,-25,35]–[235,4,133], particularly the 80,923 centers above Y=4. Exclude reconstructed sky and distant photographic scenery lacking reliable parallax. Do not blindly remove every point outside this runtime box: inspect silhouettes and facade endpoints from the recorded cameras. The runtime box is a conservative containment policy, not a semantic ground-truth label.
2. **Sigma and needle outliers:** decoded largest-axis world sigma in the bounded set: median 0.09864 m, p95 0.47453, p99 0.84647, p99.9 1.78142. There are 2,392 bounded centers with largest sigma >1 m and 725 with largest sigma >0.6 m plus largest/middle ratio >20 (sets overlap). Review these sample indices, centers, scales, opacity and multi-camera reprojection. Runtime currently feathers largest sigma 1.0–1.4 m and ratio 20–36. These are candidate review thresholds, not an instruction to permanently delete all candidates. Preserve thin planar wall surfels: largest/smallest ratio alone is invalid for this purpose. Raw examples are in profile.json.
3. **Facade protection:** compare every approved cleanup against the original at the 32 camera poses and the matched QA passage camera [197.8784637451172,-13.611127166748046,79.93041229248047], yaw -2.27422822559605, pitch 0, FOV 70 degrees (authoritative pose: inputs/qa_views.json). Check stone courses, arched windows, railings, facade corners and silhouettes. Export an original-to-derived retained/rejected index mapping and per-reason counts so the runtime policy can be reviewed or rolled back.
4. **Ground coverage:** identify reliable photographed ground separately from walls, vegetation, bins and sky. Supply an optional reference-frame ground confidence/height raster or separate visual ground coverage mesh with units, pixel origin, resolution and camera-height convention documented. Current inferred mask: 0.5 m cells, within 3 m of the camera polyline, surfel height within 0.65 m of interpolated camera Y minus 1.1351561078872683 m; upward thin-axis |normal.y| >0.65; opacity >0.08; largest sigma <=0.6 m. It covers 1,438 cells but remains incomplete. Review the remaining left-side green/beige procedural patches and sparse edge speckle in acceptance/ground-mask-enabled.png. Do not remove terrain physics to conceal these visual seams.
5. **Mesh fallback:** atlas_facades contains sky ribbons/torn geometry and must not be promoted to an exterior fallback. Preserve or separately publish the clean core_osm-way-162852663 / core_osm-way-162852679 visual primitives and independent footprint collider. The current engine can use existing core_ meshes without any asset change.
6. **Validity metadata:** propose capture-valid viewing paths/volumes, crop masks, clean-core node identifiers and any explicit ground coverage as a separately coordinated optional contract. Do not silently change campus.json schema or require the engine to discover unregistered files. Preserve compatibility with the existing published asset entry.

## Review criteria

- At original spawn, Güney Meydan and outside-region cameras: no photographic fragments, sky shells or damaged-mesh ribbons.
- At the passage camera and recorded camera route: original useful facade detail remains, with no broad removal of legitimate flat surfels.
- Ground suppression is limited to reliable photographic coverage and fades back to normal terrain outside the valid region.
- New visual data never implicitly replaces, scales or clips physics geometry.
- Deliver metrics, source/derived hashes, reason counts and same-camera original/derived images before asking the engine to adopt a cleaned asset.

No new capture, paid API request, building reconstruction or geographical correction is needed for this handoff. Current runtime safeguards remain usable with the untouched original asset while cleanup is reviewed.

