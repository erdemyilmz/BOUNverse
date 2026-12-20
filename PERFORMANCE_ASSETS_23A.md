# Step 23A: performance and asset-size report

All figures were measured on the published files in `frontend/public/campus/production/`. "Loaded from campus" means
the LOD the app picks for each chunk at the campus centre (150, 80), using the same rule as the terrain (thresholds
2.5, 5 and 9 km).

## Download

| Layer | Published, all LODs | Loaded from campus | Triangles loaded | Draw calls loaded | Replaces (v22) |
|---|---|---|---|---|---|
| Buildings (`distant/v23/buildings`) | 45.7 MB | 22.1 MB | 1.30 M | 688 (153 chunks) | 3.8 MB of instanced boxes |
| Shared facade textures (`tex/`) | 0.34 MB | 0.34 MB | – | – | – |
| Canopy (`canopy`) | 4.8 MB | 2.4 MB | 354 k | 224 (224 chunks) | new |
| Tree crowns (`vegetation`) | 2.2 MB | 2.2 MB | 54,811 instances | as v22 | 2.2 MB (same layout) |
| Bridges (`bridges`) | 0.47 MB | 0.15 MB | 14 k | about 20 | 0.02 MB |
| Waterfront (`waterfront`) | 0.17 MB | 0.17 MB | 13 k | about 60 | new |
| Maritime (`maritime/v23`) | 0.73 MB | 0.73 MB | 1–5 k per vessel | 3–8 per vessel | new |
| **Total** | **54.2 MB** | **28.1 MB** | about 1.7 M | about 1,000 | 6.0 MB |

The terrain, landcover, water and other landmarks come from v22 unchanged.

**Net extra download over v22:** about 22 MB, almost all of it building meshes. The textures are 22 small JPEGs, shared
by address across all chunks.

## Compression and sharing

- **Geometry:** meshopt (`EXT_meshopt_compression`) with 14-bit positions (gltfpack `-cc -kn -km -ke -vp 14`).
  Compared with the raw GLBs, buildings went from 228 MB to 45.7 MB and canopy from 23 MB to 4.8 MB.
- **Textures:** moved out of the GLBs into content-addressed `tex/<sha256>.jpg`, so one download serves every chunk and
  they can be cached as immutable.
- **Accuracy check:** renders from the published files match renders from the uncompressed source at 38–48 dB PSNR
  (`eval23/fin_v23pub_day` vs `fin_v23_day`).
- **Materials:**
  - buildings: 5 families × 2 facade materials, plus roof tile, flat roof and a plain material for LOD2;
  - canopy: one vertex-coloured material;
  - bridges: 6 materials;
  - waterfront: 7 vertex-coloured materials.

## What Codex should do about draw calls

About 1,000 distant draw calls is too many for low-end laptops. Two options, in order of payoff:

1. **Merge by material at load.** Merge every loaded building chunk of the same LOD and material with
   `BufferGeometryUtils.mergeGeometries` or `THREE.BatchedMesh`, and the same for the canopy. That gives about 30 draw
   calls for buildings and canopy together. Rebuild a group only when a chunk changes LOD; at walking speed that is
   rare.
2. **Hide what is behind the campus.** Buildings more than 9 km away are a single plain material at LOD2, and many of
   them sit behind the campus ridge. The v22 viewshed (`viewshed.json`) can cull those chunks entirely.

**Triangles:** 1.3 M for buildings is fine on desktop GPUs. On mobile, use LOD k+1 everywhere: buildings drop to about
0.6 M triangles and 9 MB.

## Campus material candidates

| File | Size | Previous file |
|---|---|---|
| `buildings/v23/BSC-014_lod0.glb` (Theodorus) | 6.6 MB | v21, 4.8 MB. Adds the CC0 ashlar set; the old rubble images are still embedded, unused |
| `buildings/v23/BSC-014_lod1.glb` | 4.5 MB | v21, 4.2 MB |
| `buildings/v23/BSC-050_lod0.glb` (Anderson) | 14.3 MB | v20, same size. Texture transform only |
| `buildings/v23/BSC-050_lod1.glb` | 11.3 MB | v20, same size |

## Rights

Every new public file is generated locally from these sources:

- OSM and Overture data (ODbL);
- Copernicus GLO-30 (© DLR / Airbus, Copernicus programme);
- CC0 Poly Haven scans (`materials/v20/*/material.json`);
- procedural textures made here (CC0).

No public file contains any photo- or video-derived pixel. Hamlin, Washburn and Albert Long are unchanged, and they stay
out of public hosting until the 22D rights decision is made.
