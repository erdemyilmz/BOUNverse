# Environment assets handoff — Step 22A (Claude → Codex)

Manifest: `frontend/public/campus/production/manifest.json` (`step: "22A"`).
Rollback: copy `manifest.v21.json` over `manifest.json`. Every 21A file is still in place.
Nothing in `frontend/src`, `contracts/`, `frontend/scripts` or `frontend/public/infrastructure` was touched.

App checks after publication:
- 13/13 `production*.test.ts` tests pass.
- The live app reports "PRODUCTION · BAKED INDIRECT".
- Lightmap bindings match geometry hashes for Hamlin LOD0/1 and the (unchanged) v18 paving.

## 1. What changed

| Item | Manifest field | State |
|---|---|---|
| Hamlin Hall roof zone, windows, glass + rebake | `buildings[arch-BSC-021].lods` → `production/buildings/v22/` | **live** |
| Lightmap contract | `lightmaps` → `production/lightmaps/v22/lightmaps.json` | **live** (21A entries, Hamlin replaced) |
| Paving v22 (support-split) + rebake | `ground.step22` | **candidate**; `ground.lods` still v18 |
| Bosphorus environment | `distant22` → `production/distant/v22/environment22.json` | **new, not wired** (needs a loader in `frontend/src`) |
| Compressed variants | `compression.step22` → `compressed/v22/compressed.json` | live index |

## 2. Hamlin Hall (BSC-021)

- **Walls:** the walls below the 15.5 m eave are the 17A walls, unchanged, so the collider stays valid.
- **Roof zone** (observed in Erdem's lawn photograph):
  - grey slate mansard with a 4.6 m lower slope;
  - one bonnet-pedimented dormer per window axis;
  - four raised corner pavilions;
  - brick chimneys.
- **Windows:**
  - white-painted timber frames;
  - balconettes only on the upper row of the lawn face;
  - darker, more reflective glass.
- **LOD0:** 366,949 tris, 20.2 MB (meshopt+KTX2: 12.7 MB). Lightmap 10.2 MB KTX2.
- **LOD1:** 164,568 tris, 12.7 MB (6.6 MB). Lightmap 2.6 MB KTX2.
- **Glass recommendation for the runtime material, if you tune it** (the GLB already carries these):
  - baseColor ≈ [0.42, 0.43, 0.45], roughness 0.35, metalness 0;
  - frames off-white, roughness 0.6.

  Apply the same glass and frames to Washburn and Anderson only where photographs show white frames. The others keep their own frames.

### The "black fragmented facade" from the Step 21 sheets

That was **Washburn**, and only in my offline QA renderer: it bound the 18A lightmap to the 20A geometry. It was never a runtime issue, because the app's hash check rejects such a pair. The QA renderer now reads the live lightmap contract.

## 3. Paving v22: candidate for your verifier

- **What it is:** 21A paving with every upward `ground_*` triangle unwelded.
  - Each corner takes `infrastructure.supportHeight + 0.015` from the **running app**. It is sampled at exactly the verifier's probe point (0.1 % toward its own triangle centre).
  - Vertical skirts (normal.y = 0) close seams where neighbours now differ by more than 5 mm: 1,098 quads at LOD0, 279 at LOD1. Your rule skips them, like curbs.
- **My re-probe of the exported GLB against the live support** (read-only, `experiments/nextgen/scripts/support_query.mjs`):

  | LOD | checked | missing | p99 | max | over 2 cm |
  |---|---|---|---|---|---|
  | lod0 | 95,295 | 0 | 0.000 | 0.086 m | 1 (0.001 %) |
  | lod1 | 30,273 | 0 | 0.000 | 0.000 | 0 |

  v21 had 647 probes over 2 cm, with a maximum of 0.61 m. The live app with v18 today reports p99 0.0003, max 0.607 and 112 concrete probes over 2 cm (`valid: true`, `reviewRequired: true`).
- **Lightmaps:** rebaked on the v22 geometry with the same setup as 18A–21A and the new Hamlin as occluder.
  - LOD0: 5.9 % texels inside, E p50 1.74, p99 2.57.
  - LOD1: 6.1 %, 1.0 and 2.50.
- **To switch it on, after your verifier agrees:**
  1. Set `ground.lods = ground.step22.lods`.
  2. Replace the 10 `guney-ground` entries in `lightmaps/v22/lightmaps.json` with `ground.step22.lightmap_entries`. They are prepared with the matching geometry hashes and the same 5 materials.
  3. KTX2 variants are under `compressed/v22/compressed.json` → `step22.candidate_lightmaps`.
- **Why it isn't live:** I did not switch it myself. The brief says not to publish paving the app doesn't confirm, and your verifier, not mine, is the authority. Note that the app currently excludes ground lightmaps whenever its runtime floor correction changes geometry. With v22 that correction should become a no-op.

## 4. Bosphorus environment (`distant22`, schema `bounverse.distant.v1`)

All coordinates are absolute campus-local: X east, Y up, Z south, metres. The origin is the campus origin (41.08413696 N, 29.05080132 E, 101.118 m). No extra transform is needed.

### Extent

- Taken from a 360° viewshed on the Copernicus DSM: 168 campus observers, eye heights 1.7 m and 12 m, 2,880 rays, 30 km range (`viewshed.json`).
- Visible area is 67 km². Visible distance p50 / p90 / p99 is 5.6 / 11.3 / 13.4 km.
- 352 terrain chunks of 1 km, keeping only chunks that are visible or on the corridor. X -4.5…+14.5 km, Z -14.5…+8.5 km.
- This covers the Yavuz Sultan Selim bridge to the north, Çamlıca to the south-east and the 15 July bridge to the south.

### Terrain: `terrain/<id>_lod{0..3}.glb`

- **Source:** Copernicus GLO-30.
- **Post spacing:** 20 / 40 / 80 / 160 m, with 12 m skirts.
- **Material:** each chunk's albedo is `landcover/<id>.ktx2` (a .jpg is also present). UV 0–1 over `bounds_xz`.
- **Campus cut-out:** the campus heightfield rectangle is cut out, so `terrain.glb` stays the only ground there.
- **Streaming:** use LOD k for the first threshold in `streaming.lod_distance_m` = [2500, 5000, 9000, ∞] that the camera-to-chunk-centre distance is below.
  - Two chunks lack the coarsest LODs: `2500_-4500` (no lod3) and `-4500_5500` (no lod2/3). Fall back to the coarsest one listed.
- **Budget from the campus centre:**

  | Ring | chunks | tris |
  |---|---|---|
  | LOD0 | 20 | 81 k |
  | LOD1 | 57 | 73 k |
  | LOD2 | 121 | 42 k |
  | LOD3 | 154 | 17 k |
  | **Total** | 352 | **213 k** |

### Water: `water/water_*.glb`

- 30 tiles of 2 km, 42.1 km², 3 k tris, from the OSM coastline (`water/coastline.geojson`).
- **Surface at y = −101.118**, which is 0 m asl and the same height as `terrain.glb`'s own `sea` mesh. Do **not** add water inside the campus rectangle; `terrain.glb` already has it.
- Suggested material: MeshPhysical colour 0x1e3a48, roughness ≈ 0.08, environment reflections on. Compute vertex normals if the loader strips them.

### Buildings: `buildings/{walls,roofs}_<i>_<j>.bin`

- 90 batches in 2 km tiles. Float32 stride 10: `x y z yaw sx sy sz r g b` (sRGB 0–1). The origin is at the base centre.
- **Geometries:**
  - `box`: a unit cube with its base at y = 0 (walls);
  - `hip`: a 4-sided unit pyramid with its base at y = 0, rotated 45° so its sides align with the box.
- **Counts:** 69,917 walls and 24,835 roofs.
- **Draw:** one InstancedMesh per batch. Frustum-cull per batch with `bounds_xz` and per-tile bounding spheres.
- **Sources and heights:**
  - footprints from Overture Maps 2026-11-18 (91 k OSM, 41.5 k Microsoft ML), simplified to minimum rotated rectangles;
  - heights: observed 1,494 (OSM height/levels), estimated 293 (Copernicus DSM), inferred 68,130 (storeys from footprint area).
- **Culling:** buildings invisible from campus, and everything inside the campus keep-out (playable boundary + 15 m, campus.json footprints + 3 m), are dropped. Slopes within 1.5 km of the campus are kept regardless.

### Vegetation: `vegetation/crowns_*.bin`

- 23 batches, 54,811 crowns, same stride-10 layout. Geometry `crown` is a unit sphere centred on the instance.
- **Coverage:** OSM woods, parks, Copernicus canopy, and the inferred wooded slopes below the campus.
- **Heights:** 39 estimated from the DSM, the rest inferred (11 m × 0.7–1.35).
- **Contract:** do not draw crowns nearer than **150 m** to the camera (`minViewDistance`). Inside that radius the campus vegetation library owns the view. My QA renderer zero-scales them per frame; in the app a per-batch distance test or a vertex-shader discard is enough.
- **Triangle budget:** use an icosahedron of detail 0 (20 tris). Detail 1 costs 4.4 M tris for all crowns; detail 0 costs 1.1 M before frustum culling.

### Landmarks: `landmarks/*.glb` (all meshopt)

| Mesh | tris | Evidence |
|---|---|---|
| bridge_15july | 1,164 | plan observed (OSM); span 1,074 m, towers 165 m asl (published) |
| bridge_fsm | 1,164 | plan observed; span 1,090 m, 165 m |
| bridge_yss | 1,092 | plan observed; span 1,408 m, A-towers 322 m |
| rumeli_hisari | 2,132 | OSM outline; tower heights estimated |
| anadolu_hisari | 352 | OSM outline; estimated |
| camlica_tv_tower | 240 | OSM height 369 m |
| pylon_vanikoy | 696 | OSM node 2262228324, 113 m; also in the 2005 campus photo |
| mosques | 37,208 | Grand Çamlıca (6 minarets, dome 72 m) + other visible mosques; OSM outlines, heights estimated |

The 15 July tower positions agree with the OSM pylon ways to within about 20 m.

### Haze and evening

- **Day:** FogExp2 colour 0xb7c4d3, density 1.6e-4.
- **Evening preview:**
  - sun 0xffb27a at intensity 2.2 from (−0.93, 0.10, −0.34);
  - hemisphere ×0.6, environment ×0.45, background 0.62;
  - haze 0xd6b79a, density 1.9e-4.

  These are the values in `atlas_pilot/render.html`. Your lighting profile decides the final ones.

### Size budget (`production/distant/v22`, 33 MB total)

| Part | Size |
|---|---|
| Terrain (meshopt) | 17.8 MB: LOD0 9.0, LOD1 3.9, LOD2 2.6, LOD3 1.4. Source GLBs were 56.7 MB |
| Land cover | 4.1 MB KTX2 (+4.1 MB JPG duplicates, optional) |
| Buildings | 3.9 MB raw Float32. Gzip on the server roughly halves this |
| Vegetation | 2.2 MB |
| Water + landmarks | 0.5 MB |

Suggested residency: LOD2/3 for everything at start (about 4 MB), then LOD0/1 for the 77 nearest chunks (about 13 MB).

### Draw calls

About 352 terrain + 30 water + 90 building batches + 23 crown batches + 8 landmarks. Merging terrain into rings, or culling by ring, brings visible draws to roughly 150–250.

## 5. Observed / estimated / inferred

Each asset's JSON carries its own evidence fields:
- `buildings.height_evidence`;
- `landmarks.meshes[].evidence`;
- `vegetation` counts;
- `landcover.sources`.

`licenses22.json` lists all sources:
- Copernicus DEM (attribution text included);
- OSM (ODbL);
- Overture (ODbL / CDLA-Permissive-2.0);
- the Commons comparison photographs (CC BY-SA 3.0, reference only).

## 6. Not done / known limits

- **Distant geometry:** boxes, hip caps and spheres. Intended for more than 1 km; closer slopes read as blocky.
- **Roads:** the roads layer was never fetched, because public Overpass servers refused the queries. Land-cover textures have no road lines.
- **Comparison cameras:** the 2005 camera is GPS-registered. The two 2015 cameras are approximate (bearing and focal length solved from the bridge tower and Akıntıburnu; the position could not be pinned to better than about 100 m).
