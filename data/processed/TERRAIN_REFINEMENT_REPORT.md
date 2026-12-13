# South Campus terrain and walkway refinement (2026-12-13)

Focus: Anderson Hall and its stairs, Güney Meydan, the Hamlin–Washburn passage, court and terrace.
Rebuild with `python main.py run --stages process,generate,export,validate`. Policy: `pipeline/config/topo_refinement.json`.
Previous runtime state: `data/snapshots/20261213T1830_before_terrain_refinement/` (SHA256SUMS inside). Set `enabled: false` in the policy to export the old 8 m terrain again.

## What the terrain now is, and is not

The 1 m patch (x −52…276, z −75…181 in local metres) is a least-squares surface. It stays close to the old terrain, which came from the 30 m GEDTM30 model, except where mapped evidence says how a constructed surface must look:

| Code | Provenance | Meaning | Cells |
|---|---|---|---|
| 0 | dem_interpolated | 30 m terrain model resampled. **Not higher-resolution data.** | 45,904 |
| 1 | photogrammetric | Atlas reconstruction walker ground (estimated) | 2,381 |
| 2 | constructed_level | inside a mapped walkway, stair or court: level across its width, smooth along it (inferred) | 16,258 |
| 3 | bank | transition between those levels and the slope (inferred) | 19,380 |
| 4 | level_change | steeper than 40°; a retaining wall or steep bank is likely (inferred) | 630 |

Absolute heights are still those of the 30 m model, which is several metres uncertain. What improves is the local shape:
- walkways have flat cross-sections;
- stairs are straight flights set in a shallow cut;
- the court is level;
- level changes are explicit.

The provenance grid is stored with the heights in `terrain_detail.npz`.

## Sources investigated

| Source | Result |
|---|---|
| University GIS (cbs.bogazici.edu.tr) | No topographic layers. Its 3-D view uses third-party Terrarium tiles (about 30 m). Its orthophoto basemap needs the HGM key (not used). |
| İBB open data portal | No elevation model, contours or LiDAR. İBB sells LiDAR-derived DEM/DSM and 2 m district DTMs (paid; not acquired). |
| Google GEM-15 v1.1 DTM (15 m, CC BY 4.0, experimental) | Downloaded (`data/raw/dem/gem15/`) and tested against the reconstruction ground. Shape correlation 0.88 vs 0.81 for GEDTM30, but residual 2.38 m vs 1.57 m and a 4 m offset. **Not adopted.** |
| Copernicus GLO-30 | Surface model (includes trees and buildings); it anti-correlates with the passage ground. Not adopted. |
| OSM (fresh Overpass query) | 43 stairs (4 with step counts, all outside the focus area), 11 incline directions, 8 elevators, 5 walls, pitches. No retaining walls, entrances or spot heights on campus. |
| Atlas reconstruction | 573 ground samples. Terrain now matches them within 0.17 m at p95 (was 0.44 m). |
| Videos | Only the passage sequence (TMsyf4WBJ9Q 448–500 s) is identified: passage steps descending east (465–472 s), and the court at walkway level with ground falling away beyond it (481 s). No exterior footage of Anderson Hall or Güney Meydan is identified, so none was used there. |

## Changes in the game

- **QA-03 (stair beside Gates Hall):**
  - Cause: the OSM stair line runs 0.43 m from the Gates Hall wall. With the estimated 2.5 m width, the flight overlapped the building collider by 13.2 m² (clearance −0.82 m).
  - Fix: the stair was moved 1.2 m sideways, within OSM drawing accuracy. Clearance is now 0.38 m.
  - Rule: other stairs are checked by the same rule. One stair outside the campus overlaps too much to fix by this rule and is left unchanged.
- **Stairs:** 20 flights in the patch are straight between their end heights and set in a 0.2 m cut, so steps are visible and stand on the ground. Landings are unknown and were not invented.
- **Walkways:** cross-slope median is 1.7° (was 8.5°) and p95 is 6.6° (was 20.7°). Along-path grade median is 3.9° (was 4.7°).
- **Court:** level at y −17.22, from the reconstruction ground (estimated), supported by video frame 481 s. The perimeter walkways share that level.
- **Foundations:** 27 buildings in the patch re-seated on the lowest refined ground along their walls, sampled every 0.5 m, so no wall floats. The maximum change is 0.9 m. Washburn and Hamlin were not touched.
- **Terrain mesh:** 84,553 vertices at 1 m inside the patch, joined to the 8 m mesh along shared grid lines. The file is 5.1 MB (was 1.4 MB). Steep faces are painted stone grey in the land-cover texture.
- **Pitches north of Güney Meydan:** the DEM varies about 9 m across each pitch, so their terrace level is unknown. They are left as DEM and marked unresolved.

## Validation

- campus.json validates against `contracts/campus.schema.json`: 0 errors, 0 warnings. Pipeline tests pass (14/14).
- Hamlin–Washburn reconstruction GLB and collider are byte-identical. The asset transform is unchanged.
- Registry names, IDs and footprints are unchanged.
- Remaining steep spots:
  - The court terrace's east and south edges are inferred, 4.6–9.1 m high. Two of them are marked unresolved because their height rests only on the 30 m model.
  - Footway way/746783188 must descend about 12 m in 11 m from the terrace. It exceeds the 45° climb limit, so the real connection is probably stairs or a longer route.
  - Before this change, three path points were already above 45°.

## Deliverables

- `terrain_before.png`, `terrain_after.png` (elevation, contours, provenance)
- `terrain_cross_sections.png` (sections A–E)
- `terrain_ground_views.jpg` (before/after ground-level views)
- `models/terrain/terrain.glb`
- `terrain_detail.npz`
- `terrain_refinement_report.json`
- `topo_features.geojson`: stair flights, level areas, level changes, OSM elevators and walls, video observations
- `TERRAIN_CONTRACT_PROPOSAL.md`
