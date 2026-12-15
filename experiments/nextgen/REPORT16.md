# Step 16A: production environment assets

The published collection is in `frontend/public/campus/production/`: 187 MB in total, described by `manifest.json` (schema `bounverse.production.v1`) and `LICENSES.md`.

## What changed, and why

In Step 15A the photographs were projected straight onto the facades. The source frames are only about 15 px/m (median), so the result was blurred up close. Shaded walls came out blue, hedges and window imagery were painted onto the stone, and the textures looked too dark under PBR lighting.

Step 16A uses the conventional game layout for masonry instead:

| Layer | Source |
|---|---|
| Sharp detail | A seamless rubble-masonry tile, 4.8 m and 220 px/m, synthesised from Hamlin's own close-up winter frames (`tile_source.py`, `tile_synth.py`). It is tiled on the model's own UVs. |
| Colour variation | The photographs, filtered for shadow-free and vegetation-free views. They are de-lit with a 3D edge-aware illumination estimate and white-balanced so the limestone trim sits at linear 0.42 albedo. Hue casts are removed. The result is welded and smoothed, then stored as per-vertex colour (`COLOR_0`). |
| Ambient occlusion | Geometric AO with 96 directions, using the building plus the terrain as occluders. It is baked on a second, non-overlapping UV set (`TEXCOORD_1`). |
| Openings, glass, frames, iron, roofs, recesses, clock | The GIS model's own separate geometry and authored PBR materials. Frames, iron and roofs are colour-matched to the photographs where the footage saw them. No window imagery is painted on the walls. |

Normals are photo micro-relief of about ±8 mm with the mortar recessed. Roughness is 0.80 for trim and 0.90 for stone.

## Buildings

| Building | Photo-observed masonry | LOD0 | LOD1 |
|---|---|---|---|
| Hamlin (BSC-021) | 25 % | 20.4 MB, 396k tris | 12.6 MB |
| Washburn (BSC-018) | 25 % | 15.5 MB, 259k tris | 9.7 MB |
| Albert Long Hall (BSC-057) | 9 % | 10.8 MB, 176k tris | 6.5 MB |
| Anderson Hall (BSC-050) | 0 %: inferred, no footage reaches it | 20.8 MB, 387k tris | 12.4 MB |

Each building is a drop-in replacement for its `arch-*` asset: same position, same frame, same surfaces. The existing colliders stay valid.

## Ground

The ground covers the mapped plaza, footways, service paths and court from the contract areas, plus the Hamlin–Washburn passage. The passage is visible in every frame but is not mapped in OSM, so its extent is an estimate.

- The surfaces are cut into a regular 1 m grid draped on the corrected terrain, 3 cm above it. There are no holes, slivers or stretched textures, because UVs are in world metres divided by each material's real size.
- The zone's 14 OSM stair solids are included, with box-projected stone treads.
- Materials are Poly Haven CC0 scans, recoloured towards the photographed greys:
  - granite setts: cobblestone_floor_08;
  - concrete slabs: concrete_pavement;
  - stair and terrace stone: granite_tile_04;
  - court: concrete_floor_02.
- This replaces the noisy photogrammetric ground from Step 15A.

## Library

There are 25 assets, each with LOD0 and LOD1. All are CC0 from Poly Haven, and their licences, authors and source checksums are recorded.

| Group | Assets |
|---|---|
| Trees | Two mature broadleaf trees, 9 m (scaled CC0 trees). Two small broadleaf trees. |
| Cypress | A 12 m Mediterranean cypress built from alpha cards, about 3k tris. The cards are rendered from fir-twig geometry. |
| Hedge | A clipped hedge module, 4.0 × 0.9 × 1.1 m. |
| Low vegetation | Shrubs and weeds, grass clumps. |
| Furniture | Benches, café tables and chairs. |
| Street items | Lamps, bins, planters, a potted plant, rocks. |

Not included:

- **Poly Haven pine and fir trees.** Their needles are 7–17 million triangles, so they cannot be made browser-weight. Keep the app's ez-tree umbrella pine.
- **Separate railings.** The models already have iron railings, and the fence is a contract structure.
- **KTX2 textures.** They need an external encoder binary.

## Screenshots

The screenshots are in `eval16/`. Each building sheet compares three renders: the original under BOUNverse lighting, the production asset under BOUNverse lighting, and the production asset under neutral lighting.

- **`sheet_hamlin_washburn.jpg`:** close-ups, front, lateral, reverse and silhouette views.
- **`sheet_alh_anderson_ground.jpg`:** Albert Long Hall, Anderson Hall, the passage, the court and the overview.
- **`sheet_library.jpg`:** the library lineup under both lightings.

The BOUNverse lighting in the QA renderer (`atlas_pilot/render.html`, `lighting: "bounverse"`) copies `environment-lighting.ts`: AgX tone mapping, `daylight.hdr` as the environment at 0.95 with rotation .35, hemisphere light .12, and a sun of intensity 3 from the panorama's brightest region, with shadows.

## Scripts

All scripts are in `scripts/`:

- **Masonry and photo projection:** `project3.py`, `align_icp.py`, `tile_source.py`, `tile_synth.py`
- **Building, ground and library builds:** `facade_prod.py` (with helpers in `facade_bake.py`), `ground_prod.py`, `library_build.py`, `foliage_cards.py`
- **CC0 downloads:** `fetch_polyhaven.py`
- **GLB output and publishing:** `glb_writer.py` (quantised GLB writer), `publish16.py`
- **Screenshots:** `render16.py`

Earlier assets were kept. `campus/nextgen/` (Step 15A), the architecture models, the terrain, `local_pilot` and `local_multiview` are all unchanged.
