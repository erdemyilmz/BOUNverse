# Step 24A: performance, sizes, provenance and advanced methods

All figures were measured on the published files under `production/env/v24/` on 2026-12-20.
- "GPU" means uncompressed RGBA8 texture memory including mips (×4/3).
- Download sizes are the bytes on disk. HTTP gzip gains almost nothing on JPG, PNG or meshopt data.

## 1. Download size

| Layer | Geometry | Textures | Data | Total on disk | Loaded at a campus viewpoint |
|---|---|---|---|---|---|
| Vegetation | 5.84 MB (72 GLBs) | 15.96 MB (8 files) | 3.27 MB placements | **25.1 MB** | 25.1 MB (all tiles and all LODs; LOD GLBs are small) |
| Terrain materials | none (unchanged) | 3.58 MB layers + 9.77 MB control (247 PNG) | <0.1 MB | **13.4 MB** | 13.4 MB (control maps could be streamed by distance) |
| Near buildings | lod0 34.9 MB, lod1 7.3 MB | 2.2 MB | <0.1 MB | **44.4 MB** | about 16 MB (5 lod0 chunks of 8.5 MB, plus lod1 of the rest, plus textures) |
| Props | 0.49 MB | 1.68 MB | <0.1 MB | **2.2 MB** | 2.2 MB |
| **All v24** | | | | **85 MB** | **about 57 MB** |

The v24 buildings replace 23A chunks, so the net download change is smaller: the 16 replaced 23A chunks were
loaded before too (see PERFORMANCE_ASSETS_23A).

## 2. GPU memory and draw load

Texture memory (RGBA8 with mips):

| Layer | GPU | Breakdown |
|---|---|---|
| Vegetation | 112 MB | foliage 2048² and impostors 2048², albedo plus normal (about 89 MB), bark |
| Terrain | 136 MB | control maps about 86 MB (247 × 256²), layer arrays 45 MB |
| Buildings | 68 MB | facade sets for 5 families: albedo 1024² full resolution, normal and ARM halved, night quartered, roof and stone at 512² |
| Props | 37 MB | |
| **Total** | **about 350 MB** | on top of the existing campus and 22A/23A textures |

**Measured limit.** Headless Chromium (SwiftShader/ANGLE in QA) crashed ("Target crashed") at campus viewpoints
with all four v24 layers until the building textures were trimmed to the sizes above. After the trim, all 10 QA
cameras render with every layer. Treat about 350 MB of v24 texture as a ceiling, not a target.

Recommendations, in priority order:
1. Convert to KTX2. UASTC for normals; ETC1S for albedo, control and impostors. This cuts GPU memory 4–6× (about
   70 MB) and downloads by about 40 %. All texture paths are in the sub-manifests, so a converter can swap extensions.
2. Stream terrain control maps by distance. Only chunks within 3 km need them; beyond that the layers are
   invisible under haze. This saves about 60 MB of GPU memory.
3. Drop vegetation lod0 GLBs from the initial load. No v24 tree is within 30 m of the playable campus (keep-out),
   so lod0 is reached only if the player leaves the campus.

Triangles drawn (measured from the placement data with the env24 LOD distances):

| Viewpoint | Vegetation instances by LOD (0 / 1 / 2 / 3) | Vegetation triangles | Building triangles | Prop triangles |
|---|---|---|---|---|
| Campus centre (150, 80) | 0 / 7 / 1,318 / 67,330 | 1.03 M | 0.46 M (5 lod0 chunks) + lod1 | about 30 k |
| Terrace (186, 70) | 0 / 19 / 1,433 / 66,874 | 1.04 M | same | same |
| Court (226, 78) | 0 / 46 / 1,576 / 66,391 | 1.06 M | same | same |

Most vegetation triangles are lod3 impostors (8 triangles each, about 0.54 M). These are cheap to shade but
alpha-tested, so frustum culling per tile matters.

Draw calls: one `InstancedMesh` per (variant, LOD) means at most 72 vegetation draws. Building chunks have 4–8
materials each, so 52 chunks give about 300 draws. Merge by material per chunk if draw calls become the limit.
Props are about 35 clones of 2–5 primitives each.

Total v24 vertex and index memory is about 40 MB at a campus viewpoint (meshopt-decoded, quantised attributes).

## 3. Compression and sharing

**gltfpack.** Base flags: `-cc -kn -km -ke -vp 14`.

| Asset | Extra flags | Ratio (master to published) |
|---|---|---|
| Trees | `-kv -vtf -tr` | 22.8 MB to 5.84 MB |
| Buildings and props | `-vtf -tr` (float UVs, because facade UVs run far past 0–1) | 244 MB to 42.2 MB |

**Shared textures.** Every tree variant references the same foliage, bark and impostor files. Buildings share one
facade set per family across all chunks. Props share 10 material textures. Nothing is embedded in a GLB.

**Instancing.** All vegetation is instancing-ready (one mesh per variant and LOD, records give the transforms).
Props of one kind can be instanced as well (bins, benches, lamps).

## 4. Validation renders

Matched-camera renders (1280×720, same renderer path, only the v24 layers toggled):
- Step 23: `experiments/nextgen/eval24/ba_v23/`.
- Step 24: `experiments/nextgen/eval24/ba_v24/`.

Cameras: ref_pano05, ref_b876, ref_b877, ref23_kandilli (solved photo cameras), p_terrace, p_court_hoop,
p_dumpsters, p_meydan_hedges, sky_south_s, air_bosphorus_n.

Sheets are in `eval24/sheets/`. See the environment handoff, section 4, for the assessment.

## 5. Provenance and redistribution

| Content | Source | Licence | In public `env/v24/` |
|---|---|---|---|
| Leaf and twig scans | ambientCG LeafSet016, 019, 022, 024; Poly Haven pine_tree_01 | CC0 | yes (composited atlas) |
| Bark, plaster, timber, stone, roof tile, forest floor, rock, soil scans | Poly Haven (island_tree_02 and pine_tree_01 bark, white_plaster_rough_02, wood_peeling_paint_weathered, old_stone_wall, clay_roof_tiles_02, concrete_floor_02, forest_leaves_02, rock_face, aerial_rocks_02, rocky_terrain_02, dry_ground_01), ambientCG Grass003 | CC0 | yes |
| Bench timber | Poly Haven painted_wooden_bench texture (re-tinted) | CC0 | yes |
| Tree skeletons, prop geometry, facade relief, control maps | own procedural work (pipeline/env24) | project | yes |
| Building footprints, heights, families | Overture Maps, OSM (as 23A) | ODbL / CDLA | yes (derived, attribution as 22A) |
| Land cover, roads, coastline | OSM, Copernicus GLO-30 (as 22A/23A) | ODbL / Copernicus licence | yes (derived) |
| Reference photographs (Commons, Panoramio, YouTube frames) | rights-held or attribution-required | various | **no**: used only for comparison and dimension evidence, kept in `data/references` and `eval*` |
| SPZ / Atlas / Marble reconstructions | World Labs, own captures | rights-held | **no**: nothing from them is in v24 |

Every downloaded source has a `provenance.json` (URL, licence, sha256, date) in `experiments/nextgen/library/src/`.

## 6. Advanced asset-generation methods: what was investigated and what was used

| Method | Verdict | Reason |
|---|---|---|
| Procedural generation (Python, trimesh, own space-colonisation tree grower) | **used** | Controllable dimensions, LODs, wind data and instancing; no licence risk; deterministic rebuilds. |
| CC0 scan libraries (Poly Haven, ambientCG) | **used** | Real-world PBR surfaces for leaves, bark, ground, plaster, tiles and stone, at no cost. |
| Blender 4.5 (installed locally) | available, not needed | The procedural Python path produced the meshes directly. Blender would add value for hand-modelled hero assets (Rectorate details, specific yalıs), which were out of scope. |
| Local photogrammetry of campus props | not possible | No multi-view captures of the bins, hoops or benches exist. YouTube frames give dimensions and colour, not usable geometry. A 40–60 photo capture of the hoop and the bin on site would be the next step if exact replicas are wanted. |
| World Labs Atlas / Marble | not used | Produces Gaussian-splat worlds, not instanceable, LOD-able meshes, so it cannot replace vegetation or building kits. Splats are rights-held reconstruction content and may not be published. The 23A account answered 402 CREDITS_UNAVAILABLE. |
| AI image-to-3D (for example Higgsfield `generate_3d`) | not used | A generated bin or hoop would have unknown dimensions and topology and need re-topology and LODs. The procedural kits already match the dimension evidence (EN 840-3, FIBA). AI geometry is also not allowed to stand in for measured geography. Candidate future use: one-off hero props, which would be quoted first. |

**Spend in Step 24A: $0.00.** Logged in `data/env24/spending_log.json`. Results are cached: every download is under
`library/src/`, and every build step is deterministic and re-runnable from `pipeline/env24`.
