# Hamlin Hall and Washburn Hall: standalone architectural models

Generated 2026-12-14. Pipeline: `pipeline/architecture/detail.py` (standalone mode). Specs: `pipeline/config/architecture/BSC-021.json` (Hamlin) and `BSC-018.json` (Washburn).

## What was delivered

| | Hamlin Hall (BSC-021) | Washburn Hall (BSC-018) |
|---|---|---|
| Asset id | `arch-BSC-021` | `arch-BSC-018` |
| Visual | `models/architecture/BSC-021.glb` (11 MB, 157k triangles) | `models/architecture/BSC-018.glb` (8.3 MB, 90k triangles) |
| Collider | `models/architecture/BSC-021_collider.glb` | `models/architecture/BSC-018_collider.glb` |
| Faces built | 4 of 4 | 12 of 12 (T plan) |
| Faces measured from the video | passage face | passage face (upper floors) |
| Metadata | `data/architecture/BSC-021/metadata.json` | `data/architecture/BSC-018/metadata.json` |

The existing photographic reconstruction is untouched: the Atlas splat, the mesh `recon-seg_TMsyf4WBJ9Q_385-500s` and its collider are still exported as before. MD5 values are unchanged: visual 38e50c141f0d, collider 7415ce9035bc.

## Modelled features

- **Massing:** the runtime footprints, unchanged.
  - Heights are above the lowest ground on each footprint.
  - The base is sunk into the slope, so no face floats above the terrain.
- **Hamlin**, as measured on the passage face:
  - Barred semi-basement windows with segmental heads.
  - Two storeys of round-arched windows. Each has a shallow white iron balcony on a stone slab with corbels.
  - A top storey of rectangular windows, also with balconies.
  - Rusticated quoin strips at the corner pavilions.
  - Three string courses and a bracketed (modillion) cornice.
  - A deep round-arched entrance with a rusticated surround.
  - A slate mansard roof with segmental dormers above every bay.
- **Washburn:**
  - White dressed-stone frame: plinth, three heavy bands, plain pilasters and wide window surrounds.
  - Grey rubble panels between the frame elements.
  - Grouped windows under the cornice.
  - A recessed passage-side entrance.
  - A bracketed cornice.
  - A slate mansard with curved-crest ("bonnet") dormers.
- **Materials:** PBR (albedo, normal, roughness, AO) at one density, 128 px/m, in `data/architecture/materials/`.
  - Stone is real rubble grain taken from photographs. It is re-toned to each building's colour, measured on the video orthophotos: Hamlin is a grey-brown with lighter dressed stone.
  - Washburn's colours are estimated, because its face is mostly in shade and covered by vines.
  - Slate is procedural. Iron, frames and glass are flat-colour PBR.
  - No photograph is stretched over a wall.

## Observed and inferred details

Every face in the metadata carries `status`: either `observed (...)` or `inferred`.

**Observed** (measured on scale-corrected video orthophotos, see below):
- Hamlin's passage face: bay centres, window widths, sill and head heights, door position, string courses, eave height and balconies.
- Washburn's passage face: storey heights, eave, and the upper-floor window columns.
- The roof form and dormer type of both buildings, from the frames at t=440-462 s.

**Inferred** (listed in each metadata file under `detail.inferred_details`):
- **Hamlin:**
  - The court (NW) facade: the style was seen at 30-45 m. The rhythm and the central door are assumed.
  - The SE and SW facades.
  - Mansard height and dormer size.
  - Balconies on the faces that were not seen.
- **Washburn:**
  - Most window positions, the basement windows and a uniform eave over the whole T.
  - The court-side exterior stair is not modelled.
  - The dormer ornament is simplified.
  - The stone tones.

## Scale finding (important for hybrid display)

Along the passage, the photographic reconstruction is about 0.82 times the runtime footprints:
- Hamlin's passage face is 29.2 m in the reconstruction against 35.85 m in the footprint.
- Washburn's is 16.8 m against 20.56 m.
- The court-side wall lines in the georeferenced point cloud sit 6-8 m inside the footprints.

The georeference scale (0.857) came from the 9.1 m passage gap, so the gap and the building lengths cannot both match. The evidence is in `data/architecture/hw/scale_check.json`.

As instructed, the models keep the footprints, the positions and the 9.1 m passage. The measured facade layout was scaled by 1.226 to the footprint lengths. As a result:
- Each model replaces the splat cleanly when shown on its own.
- Overlaid on the splat, the surfaces do not coincide. For that reason `hybridValidated` is `false`.

## Validation (`data/architecture/hw/validation.json`)

- The colliders are the runtime footprints extruded. Vertices are 0.0 m from the footprint, and the meshes are watertight.
- The colliders reach the top of the mansard curb.
- The visual meshes stay within 0.8 m of the footprints, which covers the cornices, balconies and roof overhang.
- The minimum gap between the two footprints is 9.09 m, unchanged.
- `main.py run --stages export,validate`: 0 errors, 0 warnings. `pytest`: 14 passed.

## Comparison screenshots

Matched ground-level cameras, with the splat on the left and the model on the right:
- `data/architecture/hw/compare/hamlin_splat_vs_model.jpg`
- `data/architecture/hw/compare/washburn_splat_vs_model.jpg`

Each sheet has front, close-up, side and rear views. The individual PNG files and the camera list (`data/architecture/hw/compare_views.json`) are in the same folder.

The views were rendered with the QA page `frontend/public/campus/splat_compare.html`, which is in pipeline-owned public/campus. It uses the same Spark library and `rawToAsset` transform as the game, without the game's region filtering and ground mask. Eye-level views of every side are in `data/architecture/hw/screens/`.

The splat holds up only near the walked passage. At the close-up, side-angle and rear cameras it breaks into streaks, while the models stay complete.

## Atlas and paid services

No new Atlas processing was run, and $0 was spent (logged in `data/architecture/spending_log.json`). The reasons:
- COLMAP already poses all 310 frames of the clip; Atlas posed only 32.
- The court faces appear only in distant, oblique frames, so a new dense or mesh pass would not add facade detail.
- The scale mismatch comes from the footage geometry, not from the processing.

Image generation was not used, because it would invent window and ornament detail. The Washburn photos on Wikimedia Commons could not be downloaded: the server kept returning HTTP 429.

## For Codex (integration)

- `campus.json` now carries `representations`:

  ```json
  [{"id": "hamlin-washburn", "splatAssetId": "recon-seg_TMsyf4WBJ9Q_385-500s",
    "assetIds": ["arch-BSC-021", "arch-BSC-018"], "validated": true, "hybridValidated": false, "validation": {...}}]
  ```

  The exporter (`pipeline/exporters/campus_export.py`) now passes `representations` through from `data/processed/architecture_assets.json`.
- The two models are ordinary `assets[]` entries of type `building`, each with its own `colliderUrl`. They have no `replacesAssets`. The reconstruction entry still lists `replacesAssets` for the two OSM blocks.
- `validated: true` is a deliberate export decision based on the checks above. Under `representation-policy.ts`, the game's default "architecture" mode will therefore show the models instead of the splat. The splat, hybrid and mesh modes keep their current behaviour.
- The two colliders are identical in plan to the reconstruction collider. Switching the visual therefore never changes walkable space, whichever collider set Codex keeps active.
- To revert, set `validated` to `false` in `data/processed/architecture_assets.json` and re-run the export.

## Rebuilding

```
cd pipeline
.venv/Scripts/python.exe -c "from architecture.detail import build_detail; build_detail('BSC-021'); build_detail('BSC-018')"
.venv/Scripts/python.exe main.py run --stages export,validate
```

Supporting tools:
- `architecture/views.py`: calibrated cameras in local coordinates.
- `architecture/ortho.py`: facade orthophotos.
- `architecture/make_materials_hw.py`: the materials.

Before these models were registered, the registry was snapshotted to `data/architecture/_snapshots/architecture_assets_before_hw.json`.
