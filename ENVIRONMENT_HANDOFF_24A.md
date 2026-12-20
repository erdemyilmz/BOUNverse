# Step 24A: environmental assets and landscape realism (handoff and integration contract)

Status: candidates published under `frontend/public/campus/production/env/v24/`. Nothing in the Codex-owned runtime,
`campus.json` or `production/manifest.json` was changed. Every 22A and 23A asset is untouched and still served.
Codex decides whether and how to register these candidates.

Companion documents:
- [VEGETATION_HANDOFF_24A.md](VEGETATION_HANDOFF_24A.md): tree library, placement, wind, impostors.
- [PERFORMANCE_ASSETS_24A.md](PERFORMANCE_ASSETS_24A.md): sizes, memory, LOD budgets, advanced methods, spend.
- [GEOGRAPHIC_EVIDENCE_24A.md](GEOGRAPHIC_EVIDENCE_24A.md): what is observed, estimated or inferred.

Comparison sheets are in `experiments/nextgen/eval24/sheets/`:
- `S_A_photo_matched.jpg`: real photograph, Step 23 and Step 24 from the solved camera.
- `S_B_campus_pedestrian.jpg`: terrace, basketball court, dumpsters and meydan at pedestrian height.
- `S_C_wooded_slopes_istanbul.jpg`: wooded slopes and the distant city from above.
- `S_D_asset_lineups.jpg`: tree library and prop kit on a neutral ground.

## 1. What was built

| Layer | Content | Replaces (when Codex enables it) | Published |
|---|---|---|---|
| Vegetation | 8 species and 18 variants with 4 LODs each (branch-structure near mesh, clump-card mid, far cards, 8-view impostor). 14,493 trees in a dense stand within 1.6 km, 47,841 re-speciated 22A trees from 1.6 to 5 km, and 39,835 shrubs and small trees as understory. | 22A/23A icosahedron crowns within 5 km. The 23A canopy surface stays beyond 5 km. | 25.1 MB |
| Terrain materials | 4 CC0 PBR layers (grass, forest floor, exposed soil, rock) with RGBA control maps for 246 distant chunks and the campus heightfield | Flat land-cover tint (geometry unchanged) | 13.4 MB |
| Near buildings | 11,605 buildings in the 16 1 km chunks around campus, rebuilt as 500 m chunks with a facade relief kit, balconies, cumba bays, tile hip roofs with eaves, chimneys, parapets and stone plinths. Two LODs. | The same 16 `b_*` chunks of 23A buildings | 44.4 MB total (about 16 MB per viewpoint) |
| Campus props | Post bin, 1100 l dumpster, basketball unit, slat bench, picnic table, cafe sets, globe lamp, bollard light, flagpole, banner lamp, planter, and the green stair railing. 35 placements at the 21A observed positions. | 21A `guney/furniture.glb` items (same ids) and the court_fence hoop meshes | 2.2 MB |

## 2. Entry point

`production/env/v24/env24.json` (schema `bounverse.env.v24`). It lists one sub-manifest per layer:

```
vegetation.library     trees/trees24.json               bounverse.tree-library.v24
vegetation.placements  vegetation/vegetation24.json     bounverse.vegetation.v24
vegetation.lod_distance_m            [30, 110, 450, 5000]   lod0 / lod1 / lod2 / lod3 (impostor) upper bounds
vegetation.understory_lod_distance_m [18, 60, 180, 600]     beyond 600 m understory is not drawn
terrain.materials      terrain/terrain24.json           bounverse.terrain-materials.v24
buildings.near_buildings buildings/buildings24.json     bounverse.near-buildings.v24
buildings.replaces_23a_chunks        16 ids of buildings23.json chunks to skip
buildings.lod_distance_m             [700, 2600]        lod0 when the chunk centre is within 700 m of the camera, else lod1
props.library          props/props24.json               bounverse.props.v24
```

Frame: campus-local metres, X east, Y up, Z south, absolute positions (the same as 22A/23A). All GLBs use meshopt
compression (`EXT_meshopt_compression`, `KHR_mesh_quantization`) and need `MeshoptDecoder`. Textures are external
files referenced as `../tex/<name>`, so they are shared across models and fetched once.

## 3. Integration rules (the contract)

1. **Vertex colours.** Set `material.vertexColors = !!mesh.geometry.attributes.color` on every v24 mesh. gltfpack
   drops a COLOR_0 that is uniformly white. If a loader forces `vertexColors = true`, those meshes render black
   (this happened to the stone plinths in QA).
2. **Vegetation.** Draw one `InstancedMesh` per (variant, LOD) and set the instance matrix as
   `translate(x, y_ground, z) · rotateY(yaw) · scale(s)` from the stride-8 records. Choose the LOD per instance by
   horizontal distance, and re-bucket at most every 0.5 s or every 10 m of camera movement. Multiply the albedo by
   `tint` with `instanceColor = (tint, tint, tint)`. Foliage is `alphaTest 0.42`, single-sided, with back faces
   already duplicated in the mesh. Do not set `side = DoubleSide`. Wind data is optional (see VEGETATION_HANDOFF).
3. **22A/23A crowns.** When v24 vegetation is on, hide 22A/23A crown instances within 5 km of the campus centre
   (150, 80). The QA renderer does this by setting the crown instance scale to 0 inside the radius. The 23A canopy
   surface stays.
4. **App campus.** v24 placements respect the app's campus keep-out (`landscape24.keep`), so no v24 tree is inside
   the playable campus. Campus trees stay the app's own `campus.json` entries. To draw them with the v24 library,
   use `vegetation/campus_species_map24.json`. It is optional, changes only the visuals, and leaves ids, positions
   and colliders unchanged.
5. **Terrain.** Patch the terrain material (distant chunks and the campus `terrain.glb` non-sea meshes) with the 4
   layers as a `sampler2DArray`. The weights come from the chunk's control PNG:
   - control maps are linear, `flipY = false`, with image row 0 at `z_min` and UV computed as `(world.xz - bounds.xy) / size`;
   - the albedo is `mix(existing, Σ w_k·layer_k / Σw, Σw)`;
   - roughness mixes the same way;
   - the normal is perturbed in world XZ and fades out by 400 m;
   - sample each layer with a stochastic no-tile lookup (a 4-tap hash offset), plus a second rotated sample at 4.3× scale (35 % weight).

   The reference implementation is `terrain24Patch()` in `frontend/public/campus/atlas_pilot/render.html` (a
   Claude-owned QA page, free to copy). Heights, shoreline, colliders and physics are unchanged.
6. **Buildings.** Skip the 23A chunks listed in `replaces_23a_chunks` and load `buildings24.json` chunks instead.
   - Choose the LOD per chunk centre.
   - Materials carry night data in `material.extras` exactly as 23A (`night_emissive`, `night_emissive_strength`).
   - Railings are alpha-masked: `alphaTest 0.5`, double-sided.
   - Footprints, heights and colours equal 23A, so the two can be mixed per chunk.
7. **Props.** For each `placements[]` entry, clone `library[prop].lods.lod0|lod1` (switching at 25 m and 120 m;
   beyond 120 m use lod1 or cull) at `position` with `rotation.y = yaw`. Railings are already in absolute
   coordinates.
   - When props are enabled, hide the 21A `guney-furniture` asset and the court_fence meshes named
     `hoop_steel`, `hoop_board` and `hoop_rim`. Keep the fence itself.
   - Colliders: `props24.json.colliders` repeats the 21A collider boxes unchanged, so physics does not move.
   - Lamp globes carry `extras.night_emissive`.
8. **Licences.** Everything published here is CC0 source material or our own procedural work, plus derived
   OSM/Overture data (ODbL attribution as 22A). No rights-held photograph and no photographic reconstruction (SPZ,
   Atlas or Marble output) is inside `env/v24/`. See PERFORMANCE_ASSETS_24A section 5.

## 4. Visual result (honest assessment from the matched sheets)

- **Wooded slopes (clear gain).** The polygonal icosahedron crowns are gone everywhere they were visible from the
  terrace, the stair foot and the Rumeli/Kandilli viewpoints. Stone pines read as umbrellas with clear trunks,
  cypresses as columns, and broadleaves as irregular crowns with branch gaps. Heights and species vary by stand
  (`S_A`, `S_C`).
- **Photo views (partly matched).** In `ref_pano05` and `ref_b876` the slope below the terrace is now a stand of
  pines and broadleaves, as in the photographs. Trees within 160 m of the playable edge are capped below the sight
  line, so the Bosphorus stays open.
  - **Known gap:** in `ref_b877` the near crowns still hide the Arnavutköy shore that the photograph shows. The
    real camera is a few metres higher, or the slope is thinner there. Treat this view corridor as a tuning item
    (`vegetation24.py`, the cap rule).
  - The photographs are winter or early spring (bare deciduous crowns). v24 is summer foliage.
- **Distant Istanbul (modest gain).** Near-band houses now have window reveals, shutters, balconies, bay windows,
  eaves and real-scale tiles (`ref23_kandilli`). They still read as CG at that range: no street-level clutter,
  shopfront variety or weathering.
  - Stone plinths on steep slopes can be taller than real retaining walls. This is a known issue: consider clamping
    the plinth to 4 m and filling below with terrain.
- **Campus pedestrian views (small, local gain).** The new hoop (green padded post, white FIBA board, orange rim,
  net) and the tapered EN 840 dumpsters on castors are clearly better than 21A in `S_B`. Benches, bins and lamps are
  closer to the video frames.
  - The campus lawn and paths were not reworked. Campus terrain is unchanged inside the playable area by design (the
    control map keeps the existing albedo there).
- **Terrain (gain at middle distance, one artefact).** Woodland now has a litter floor, and steep cuts show soil and
  rock instead of flat green.
  - **Known artefact:** `air_bosphorus_n` shows a dark forest-floor patch on the open campus field west of the
    buildings, where `campus.json` lists trees. Shrink the campus forest-floor blur radius, or limit it to the
    crown footprint, before shipping.

## 5. Not changed or still open

- Water, sky, ships, bridges and the 23A far canopy are as in 23A.
- No KTX2: textures are PNG/JPG. KTX2/Basis is the first recommended optimisation (PERFORMANCE_ASSETS_24A section 3).
- Autumn and winter foliage variants (needed to match the winter reference photos) are not made.
- The `ref_b877` corridor, the plinth clamp and the campus forest-floor patch above.

## 6. How to rebuild

```
cd pipeline
.venv/Scripts/python -m env24.foliage24      # foliage and bark atlases
.venv/Scripts/python -m env24.trees24        # tree library (4 LODs)
.venv/Scripts/python -m env24.impostor24     # impostor atlas (headless Chromium, impostor24.html)
.venv/Scripts/python -m env24.landscape24    # analysis rasters
.venv/Scripts/python -m env24.vegetation24   # placements
.venv/Scripts/python -m env24.terrain24      # terrain layers and control maps
.venv/Scripts/python -m env24.facades24      # facade material sets
.venv/Scripts/python -m env24.buildings24    # near-band buildings (about 4 min)
.venv/Scripts/python -m env24.props24        # prop kit and placements
.venv/Scripts/python -m env24.publish24 vegetation terrain buildings props   # gltfpack, copy, env24.json
```

QA renders: `experiments/nextgen/scripts/render24.py <tag> <cams> distant ships pub court v23=buildings,bridges,canopy,water,waterfront v24=vegetation,terrain,buildings,props`.
Sheets: `scripts/sheet24.py`.
