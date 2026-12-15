# Terrain and collider alignment: Güney Meydan, Hamlin and Washburn (2026-12-14)

No paid API calls were made in this iteration. Everything below was computed locally from the calibrated COLMAP model (310 frames, TMsyf4WBJ9Q 385–500 s), the official GIS footprints, OSM, and three DEMs that were already on disk.

## Summary

| Problem | Cause found | What changed | Validation |
|---|---|---|---|
| Ground 2.5–4.4 m off under Güney Meydan | The 30 m GEDTM30 game DEM has a 4.5 m deep artefact basin (11,380 m²) under the square. The independent GEM-15 DTM and the photographs both show a level square. The old walker-ground samples came from the Atlas mesh at the wrong 0.857 georeference. | Reversible terrain correction (`pipeline/config/terrain_corrections.json`): (1) GEM-15 shape + photographic offset inside the artefact region; (2) GIS-registered photographic ground samples; (3) the observed court floor. The existing 1 m refinement rebuilt walkways, stairs, banks, building seats and level changes on top. | Hold-out (10 s blocks left out): square RMSE **3.3–3.7 m → 0.10 m**, passage **0.7 m → 0.16–0.45 m**. In-game physics floor minus photographed ground: p5/50/95 **−0.06 / 0.03 / 0.13 m** on 160 probes. The 6 probes above 0.3 m all hit furniture (shrub ball, bench, café sets). |
| Hamlin/Washburn colliders 1–3.6 m from the photographed walls | Colliders used the generalised OSM outlines (Hamlin is a 35.8 m square in OSM, 1,284 m²; GIS gives 1,047 m² with bays). The architectural facades were stretched by 1.226 to fill those outlines. | Official GIS footprints adopted for both buildings (registry policy). Architectural models rebuilt on them at the photographically validated scale (×0.939 of v1). New GIS collider for the legacy reconstruction asset. | Photographed walls vs collider faces: **0.143 m rms, 0.20 m max** on 6 faces (was −0.19 / +0.15 / −1.08 / −3.62 m median per face). Colliders are watertight with 0.0 m deviation from the footprint. The camera walk stays ≥ 3.8 m outside both colliders. |
| Hybrid needed bending by up to 4.4 m | The terrain was wrong, not the photographs. | hybrid_conformed.spz was rebuilt against the corrected terrain. hybrid.spz is unchanged (same SHA-256). | Conform shift p5/50/95 **0.00 / 0.03 / 0.10 m** (was −0.94 / 1.6 / 4.2 m). Held-out PSNR/SSIM of the conformed hybrid: Güney Meydan **17.1 / 0.608** (v1 conformed 14.9 / 0.541; unbent hybrid 17.1 / 0.613), passage **14.2 / 0.389** (v1 13.4 / 0.375). |

Figures:
- [terrain_profiles_before_after.png](terrain_profiles_before_after.png): the walk profile plus two cross-sections.
- [terrain_change_map.png](terrain_change_map.png)
- [hamlin_washburn_colliders_before_after.png](hamlin_washburn_colliders_before_after.png)

## 1. The 2.5–4.4 m Güney Meydan discrepancy

We compared the photographed ground (COLMAP points 0.7–2.2 m below the camera, within 3.5 m of the walk and outside buildings, 30th percentile per 1 m cell) with three elevation models:

| walk time | photo ground | game terrain (before) | GEDTM30 | GEM-15 | Copernicus DSM |
|---|---|---|---|---|---|
| 385–393 s (x 98) | −14.9 | −17.5 | −18.3 | −17.1 | −11.8 (trees) |
| 409–417 s (x 118–128) | −14.4 to −14.2 | −18.4 to −18.5 | −18.7 | −17.2 | −14.5 to −14.9 |
| 425–433 s (x 139–149) | −13.9 | −17.9 to −17.2 | −18.5 to −17.5 | −16.9 to −16.5 | −15.5 |
| 441–457 s (x 162–180) | −13.75 to −13.6 | −13.5 | −15.0 to −13.8 | −16.0 to −15.8 | −15.0 to −13.1 |

- Over the square, the photographed ground equals GEM-15 + 2.73 m to within **p5/50/95 −0.64 / 0.00 / +0.36 m** (386 samples).
- The game DEM is 2.2–4.7 m lower (median 4.0 m).
- The camera height is steady over the whole walk: median 1.24 m, p10–p90 1.14–1.37 m.
- The photographs show a level paved square with no steps.

Conclusion: the dip is an artefact of the 30 m DEM (smoothing across the slope below the square), not a real basin. Bending the splat down to it would have been wrong.

The 2026-12-13 walker-ground samples did not help. They came from the Atlas mesh placed with the old 0.857 georeference, so they were displaced by up to 3 m and did not reach the square. Moved into the GIS frame they agree with COLMAP to −0.12 / 0.05 / 0.23 m. They are reused only where COLMAP has no sample.

## 2. Terrain correction (implemented, reversible)

Code:
- `pipeline/topo/corrections.py`
- `pipeline/atlas_refined/terrain_fix.py`
- hooks in `pipeline/geospatial/scene.py`

Config: `pipeline/config/terrain_corrections.json`, with `"enabled": true` and its evidence recorded inline.

1. **DEM patch `guney-meydan-basin`.** Applied only inside the connected region where GEDTM30 lies more than 0.75 m below GEM-15 + offset, around the square. There the base heightfield is replaced by GEM-15 + 2.731 m, with a 15 m smooth fade outside the region. Maximum lift 4.26 m, mean 2.2 m.
2. **Photographic ground samples** (`data/atlas_refined/terrain/ground_samples_gis.json`, 994 samples):
   - 688 COLMAP walker-ground cells.
   - 272 re-georeferenced Atlas-mesh cells (only where COLMAP has none).
   - 34 court-floor cells.

   They replace the old samples through `ground_samples_override`. The old file is kept.
3. **Observed level surfaces.** The basketball court (osm-way-162852693) floor is the dense lowest layer of 230 COLMAP points. Its level is **−18.51 m** (spread 0.39 m p10–p90). Before, it was −17.22 m and came from the wrongly placed samples.

The existing refinement (`topo/refine.py`) then rebuilt everything on top: walkway cross-sections, uniform stair flights, banks, retaining-wall steps, building seats, path draping, Güney Meydan objects, and Codex's walk and stair supports.

Result: 100 corridors, 1 level area applied, 4 level changes. Change vs the 30 m model: p95 0.73 m, maximum 6.05 m.

**Revert.** Set `"enabled": false` in `terrain_corrections.json`, then run:

```
python main.py run --stages process,generate,export,validate
python -m guney.build
python main.py run --stages export,validate
```

`atlas_refined/reversibility_check.py` proved this: with the corrections disabled and the footprint release removed, the terrain and heightfield come back **bit-identical** (max diff 0.0 m) and all footprints match the snapshot. The full pre-change state is also in `data/snapshots/20261214T1030_before_terrain_collider_alignment/`.

### Validation

- **Hold-out** (`terrain/holdout_validation.json`): in each fold every other 10 s block of samples was left out and the terrain rebuilt without it.

  | Fold | RMSE before | RMSE after | Square | Passage |
  |---|---|---|---|---|
  | 0 | 2.64 m | 0.13 m | 3.69 → 0.10 m | 0.68 → 0.16 m |
  | 1 | 2.68 m | 0.28 m | 3.26 → 0.10 m | 0.74 → 0.45 m |

- **Ground control points** (`candidate/control_points_xyz.json`, `ground-t*`): terrain after minus photographed ground is within ±0.04 m in every 5 s window.
- **In-game physics probe** (`pipeline/guney/qa/probe.mjs` on the running game, 184 rays): floor minus photographed ground is −0.06 / 0.03 / 0.13 m (p5/50/95). The 6 outliers are furniture tops. The wall probes hit the new collider roofs on the inside and the ground on the outside.
- Pipeline validation: 0 errors, 0 warnings. Frontend unit tests: 37/37 pass.

### Pedestrian routes, stairs and foundations

All 38 of Codex's walk and stair supports were regenerated: 37 existing plus `walk-osm-way-746783190`, which is no longer deferred. Their plan positions are unchanged; only their heights follow the corrected terrain.

Stair ends compared with the photographed ground:

| Stair | Physical (in game) | Photographed | Notes |
|---|---|---|---|
| osm-way-162852654, top | −13.56 m | −13.59 m | |
| osm-way-162852684 | −15.11 → −17.38 m | ≈ −15.4 → −18.0 m | Rise 2.27 m; at 0.16 m risers that is ~14 steps (estimated) |

Building seats: 6 nearby buildings were reseated by 0.2–0.8 m, plus the Güney Meydan object group by +4.0 m. The Güney Meydan objects keep their plan positions, and the route-clearance nudges are identical to before.

## 3. Hamlin and Washburn: GIS vs OSM vs models vs photographs

Evidence (`data/atlas_refined/alignment/independent_controls.json`, `data/architecture/hw/validation_gis.json`):

- **Near-field facades (4–6 m from the camera, 1,800–8,600 points each).**
  - GIS registration: the photographed walls lie **0.09–0.20 m** from the GIS edges and **1.3–2.5 m** from the OSM edges.
  - OSM-fitted registration: the walls still match the GIS outline better (rms 0.31 m) than the OSM outline (rms 1.57 m). So the GIS outline shape matches the photographs whichever registration is used.
- **One scale explains everything with GIS.** At 1.151 × the old georeference, the passage gap and both building lengths agree with the GIS. Hamlin's photographed passage wall spans 28.1 m inside the 31.7 m GIS face, and Washburn's fits its 19.1 m face. OSM would need 0.857 for the gap but about 1.05 for the lengths. The 2026-12-13 scale check had flagged exactly this contradiction.
- **Corner fit** (3 GIS corners): rms 0.046 m; leave-one-out 0.115–0.16 m.
- **Independent facades not in the fit** are weak evidence. They are sparse (18–97 points) at 18–45 m:
  - Henrietta Washburn BSC-041: +1.48, +1.38 and −1.2 m.
  - Albert Long BSC-057: +1.1 m.
  - They do not discriminate GIS from OSM (rms 2.1 vs 2.6 m) and are listed as uncertain.

The buildings were not shrunk blindly. Implementation:

- `pipeline/config/registry_integration.json` → `adopt_official_footprint_for` (+BSC-021, BSC-018) and `release_protection_for_official_footprint`, with the evidence inline. Supported by `registry/apply.py`.
  - Hamlin: area 1,284 → 1,047 m², centroid shift 0.69 m.
  - Washburn: area 623 → 600 m², centroid shift 1.15 m.
  - Neither overlaps another building or covers any extra path.
- Architectural specs `config/architecture/BSC-021.json` and `BSC-018.json` (v1 originals in `config/architecture/osm_footprint_v1/`):
  - Each frame is re-anchored on the GIS corner and face direction.
  - Every measured length and height is multiplied by 1.151 / 1.226 = 0.939, since the 1.226 stretch only existed to fill the OSM outlines.
  - Hamlin eave 16.4 → 15.4 m; Washburn eave 18.3 → 17.2 m.
  - Models rebuilt with `architecture/detail.py`.
- Legacy reconstruction asset `recon-seg_TMsyf4WBJ9Q_385-500s`:
  - New collider `models/reconstructions/seg_TMsyf4WBJ9Q_385-500s_collider_gis.glb`, the GIS footprints in the asset's unchanged local frame. The old collider file is kept.
  - Its visual mesh, transform and Codex's splat registration were **not** changed.
- Representation group `hamlin-washburn`: `validated: true` with a v2 summary; `hybridValidated` is still false and is Codex's decision.

## 4. Final hybrid candidates (for Codex)

Files: `data/atlas_refined/candidate/` and `frontend/public/campus/atlas_pilot/` (`candidate.json`, manifest version 2). The v1 package is kept in `candidate/previous_v1_20261214/`.

**Composition.** Both hybrids use **refined C2** (v2 masks, op aadcfba6, asset 2810671f) around Güney Meydan, and the **cleaned original reconstruction B_clean** (asset c4b7145d) inside the Hamlin–Washburn passage and the court approach. The rule: walk time ≥ 452 s and within 20 m of the walk. Counts: C2 1,081,573 + B_clean 321,351 = 1,402,924 splats. **C1 is not used.** It sits in `original/` for comparison only.

| Variant | SHA-256 | Note |
|---|---|---|
| `hybrid.spz` | 12d48644…54a8 | Unchanged photographic geometry, W frame, GIS registration |
| `hybrid_conformed.spz` (default) | bad4f41d…02f4 | Residual vertical shift of 0–0.1 m only |

Registration metadata:
- `transform.json`: W → campus is a translation of [168, −13, 75], identity rotation, scale 1. It also carries the full GIS and OSM fits.
- `control_points_xyz.json`: 39 XYZ control points with visual and physical measurements:
  - 3 fitted corners with leave-one-out residuals.
  - 6 facade faces (visual minus collider).
  - 5 independent facades.
  - 21 walker-ground windows (terrain before and after, in-game floor).
  - The court level.
  - 3 staircase end pairs.
  - The registration parameters and camera height.
- `viewing_regions.json`: verified 3 m, supported 8 m and degraded 15 m around the walk, plus observed headings and the eye-height range.
- `bounds.json`, `physics_refs.json` (terrain SHA, colliders, splat-to-collider facade offsets), `sources.json` (observed, held-out and inferred frames; the 32 inferred views stay tagged INFERRED and unused).
- `ground_field.json` and `.npz`: the residual field, now small.
- `recorded_passage_gis.json`: the 448–500 s walk and the floor under it.

## 5. For Codex (mismatches I could not fix in Codex-owned files)

1. **Use C2 + cleaned original, not C1.** `PHOTOGRAPHIC_ZONES.md` says the published variant is the "refined144 C1 clean" one. The final candidate is `atlas_pilot/hybrid_conformed.spz` (or `hybrid.spz`): C2 around Güney Meydan and the cleaned original inside the passage. C1 diverges into floaters in the passage and is not part of either hybrid.
2. **`frontend/public/infrastructure/topography.json` is bound to the old terrain** (sha 1e8a1a7d…). The terrain is now f04abf23…. The export therefore uses `data/processed/topography_adapter_regenerated.json`: your `frontend/scripts/import-topography.py`, run unchanged on a staging copy, so `campus.json` carries a matching binding, 38 connections and 8 areas. Rerunning your script (or adopting that file) removes the stale copy.
3. **`recorded-passage` comes from `frontend/src/reconstructions/hamlin-washburn-region.json`, whose camera path is in the old 0.857 georeference.** That path is about 1 m above the photographed ground after the terrain fix and up to about 2 m off in plan. In the regenerated adapter only, I replaced its points with `atlas_pilot/recorded_passage_gis.json`. The old points are kept as `pointsCodexOldGeoref`. Please update `validViews.path` and `cameraHeight` (1.24 m median) from that file.
4. The legacy reconstruction asset keeps its old 0.857 transform (mesh mode only). Its collider now follows the GIS footprints. If you want its mesh in the GIS frame, the transform is: position [196.997, −20.301, 77.754], rotation y −0.055366 rad, scale 1.151233. I did not apply it because it would move your splat registration.

## 6. Remaining uncertain measurements

1. **Absolute vertical datum: ±~1 m.** ty ties the photographic model to the DEM-based terrain in the passage. Relative heights are good (±0.1–0.4 m); absolute elevations are not survey-grade.
2. **The edges of the DEM patch outside photographic coverage.** Inside the artefact region (south and west of the square) the shape comes only from GEM-15, a 15 m machine-learned DTM. Stairs there moved: osm-way-746783196 +1.6–1.9 m, osm-way-162852674/665 +1.0–1.3 m. These are not photographed.
3. **East of the court.** Level changes lc-001 (6.95 m, unresolved) and lc-004 (4.57 m, unresolved), and the footway osm-way-744178319 descending to −21.5 m. Neither the photographs nor OSM/GIS support these.
4. **Stair step counts and landings** are estimated from the rise. osm-way-162852684 is now ~14 steps; earlier estimates gave 11.
5. **Independent facade controls are sparse** (Henrietta Washburn, Albert Long at 18–45 m; ±1–3 m). The registration is strongly validated only within ~30 m of Hamlin/Washburn. Güney Meydan plan positions are about 70 m from the control and are uncertain by roughly 0.3–0.5 m.
6. **Building heights.** The architectural eaves were rescaled by 0.939; the legacy collider tops keep the old measured heights. ±1 m.
7. **Güney Meydan object plan positions** come from the earlier frame-based placement. Only their heights changed.
8. **The minimum gap between the GIS footprints is 8.45 m** at the bays, against 10.2 m face to face. The camera walk clears both by ≥ 3.8 m.

## Files changed (all reversible; snapshot in `data/snapshots/20261214T1030_before_terrain_collider_alignment/`)

- **New:**
  - `pipeline/topo/corrections.py`, `pipeline/config/terrain_corrections.json`
  - `pipeline/atlas_refined/{terrain_fix, terrain_check, terrain_holdout, independent, hw_gis, candidate_v2, figures_v2, reversibility_check}.py`
  - `data/atlas_refined/terrain/*`, `data/atlas_refined/alignment/independent_controls.json`
  - `data/architecture/hw/validation_gis.json`, `data/processed/topography_adapter_regenerated.json`
- **Edited:**
  - `pipeline/geospatial/scene.py` (correction hooks)
  - `pipeline/exporters/campus_export.py` (regenerated-adapter fallback)
  - `pipeline/guney/build.py` (same fallback)
  - `pipeline/registry/apply.py` (release policy)
  - `pipeline/config/registry_integration.json`, `pipeline/config/architecture/BSC-021.json` and `BSC-018.json`
  - `pipeline/atlas_refined/export.py` (notes)
- **Regenerated:** `campus.json`, `metadata.json`, terrain, stairs, Güney Meydan models, Hamlin/Washburn models and colliders, and the `atlas_pilot` candidate.
- **Not touched:** `frontend/src`, `contracts/`, `frontend/public/infrastructure`, `frontend/scripts`, `README.md`, `.gitignore`. No paid API calls were made.
