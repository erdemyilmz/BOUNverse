# Step 24A: vegetation handoff

Published at `frontend/public/campus/production/env/v24/`:

```
trees/<variant>_lod{0..3}.glb           72 meshopt GLBs (18 variants x 4 LODs)
trees/trees24.json                      bounverse.tree-library.v24 (variants, LOD triangles and bytes, impostor table)
tex/foliage_albedo.png, foliage_normal.png      2048^2 card atlas (shared by every variant)
tex/bark_broadleaf(_normal).jpg, bark_pine(_normal).jpg
tex/impostors_albedo.png, impostors_normal.png  2048^2, 8 species x 8 views
vegetation/v_*.bin                      placement tiles (Float32 stride 8)
vegetation/vegetation24.json            bounverse.vegetation.v24 (tiles, variants order, counts, evidence)
vegetation/campus_species_map24.json    optional mapping of campus.json vegetation types to v24 variants
```

Source code: `pipeline/env24/{foliage24, trees24, impostor24, landscape24, vegetation24}.py`.

## 1. Species and variants

| Species | Variants | Height (library) | lod0 / lod1 / lod2 / lod3 triangles | Form |
|---|---|---|---|---|
| oak (oak / chestnut / hornbeam mix) | oak_a, b, c | 12.6–13.6 m | 22k / 1.8k / 0.4–0.5k / 8 | lobed, irregular rounded crown |
| linden (Tilia / Celtis / Fraxinus type) | linden_a, b | 15.6–16.2 m | 17–18k / 1.5k / 0.45k / 8 | upright ovoid |
| plane (Platanus orientalis) | plane_a, b | 19.9–21.0 m | 29.5k / 3.5k / 0.7–0.85k / 8 | broad spreading |
| stone pine (Pinus pinea) | stonepine_a, b, c | 15.3–15.5 m | 17–18k / 1.6k / 0.4k / 8 | clear trunk, flat umbrella |
| cypress (Cupressus sempervirens) | cypress_a, b | 14.8–15.2 m | 7.3–7.5k / 0.7k / 0.15k / 8 | narrow flame column |
| black pine (Pinus nigra / brutia) | blackpine_a, b | 14.0–14.5 m | 14k / 1.4–1.5k / 0.36–0.47k / 8 | irregular ovoid-conical |
| laurel (Laurus / Arbutus / Phillyrea maquis) | laurel_a, b | 5.1 m | 12k / 0.5k / 64 / 8 | multi-stem small tree |
| shrub (woodland-edge shrub, bramble) | shrub_a, b | 1.8–1.9 m | 1.5k / 80 / 32 / 8 | low mound |

How the trees are made:
- **Skeleton.** Branches are grown by space colonisation inside a lobed, species-specific crown envelope, with
  pipe-model radii. Silhouettes are irregular and branches show through gaps. There are no spheres.
- **Foliage.** Alpha-tested twig cards are composited from CC0 leaf scans (ambientCG LeafSet016, 019, 022 and 024;
  Poly Haven pine_tree_01 twig sheet). Card normals are blended toward the envelope normal, so masses shade as
  volumes. COLOR_0 holds crown self-occlusion (linear).

The variants are shown in `eval24/sheets/S_D_asset_lineups.jpg`, top row.

## 2. LODs

| LOD | Range in env24.json (trees / understory) | Content |
|---|---|---|
| lod0 | < 30 m / < 18 m | full branch tubes, twig cards |
| lod1 | < 110 m / < 60 m | trunk and main limbs, crossed clump cards |
| lod2 | < 450 m / < 180 m | trunk and 20–40 clump cards |
| lod3 | < 5000 m / < 600 m | two crossed impostor quads (8 triangles) |

lod3 uses the impostor atlas. Tile k is the view from azimuth `2πk/8`, measured from +Z toward +X, at 0° elevation.
The front quad uses tiles 0 and 4, the side quad tiles 2 and 6. A shader impostor (a camera-facing quad that picks
the nearest of the 8 tiles) can use the same atlas: `trees24.json.impostors` gives the half-extent and centre
height per species.

Transitions: LOD changes are hard switches. With alpha-tested cards and these distances the pop is small in the
QA renders. Codex may add a 2–3 m dithered cross-fade (screen-door on alpha) if it is visible in motion.

## 3. Placement records

Each tile is a `Float32Array` with stride 8: `[x, y_ground, z, yaw, scale, variant, tint, height_m]`.
- `variant` indexes `vegetation24.json.variants`.
- `y_ground` already includes a 0.15 m sink.
- `scale` is uniform.
- `tint` (0.86–1.12) is a brightness multiplier, applied through `instanceColor`.

Tiles carry a `layer`:

| Layer | Zone | Count |
|---|---|---|
| `trees` | zone A (< 1.6 km) | 14,493 |
| `trees_far` | zone B (1.6–5 km) | 47,841 |
| `understory` | zone A | 39,835 |

Counts by variant are in `vegetation24.json.counts`. All instances fit in about 3.3 MB.

## 4. Placement rules (geographically grounded, not uniform scatter)

**Zone A, the dense stand.** Candidates sit on a jittered 7.5 m grid.
- A candidate is kept only where the land is wooded: the 23A canopy mask (from Copernicus DSM canopy plus OSM), or
  the OSM classes wood, park, scrub or cemetery, or the wooded campus slopes.
- Keep probability depends on class (wood 0.92, canopy 0.85, cemetery 0.6, park 0.55), modulated by a 60–120 m
  stand-structure noise field that creates gaps and stands of different age.
- Excluded:
  - sea;
  - the app campus keep-out;
  - roads (from 23A coast-road centrelines and class widths);
  - anything within 4.5 m of an OSM or Overture building footprint (a 2 m raster).
- Residential shore gardens are thinned to 55 %, so houses read through the trees.

**Species by context.**
- Wood: oak 42 %, linden 14 %, stone pine 14 %, black pine 10 %, plane 6 %, cypress 4 %, laurel 10 %.
- Shore gardens, parks and cemeteries use their own mixes (see the `vegetation24.py` docstring); cemeteries are 50 % cypress.
- Terrain biases: stone pine on ridges and steep south slopes, plane in valley bottoms near the shore, pines on
  slopes over 30°.

**Heights.** Zone A heights vary smoothly by stand (0.65–1.15× the library height) with ±12 % per tree.
- **View-corridor cap.** Within 160 m of the playable edge, crown tops are capped at the eye height of the nearest
  playable cell minus 1 m, plus 0.27 m per metre of distance. The Bosphorus view from the terrace and stair walk
  stays open, as in the photographs. Capped trees keep at least 2.5 m height.
- Zone B uses the 22A crown heights (DSM-estimated where available), clamped to 7–24 m. Cypress and laurel keep
  their own proportions.

**Understory.** Shrubs go along woodland edges (within 12 m of the stand boundary), sparsely under canopy, on OSM
scrub, and on road verges outside built-up land.

Beyond 5 km the 23A canopy surface stays the only vegetation layer.

## 5. Seam between the campus and the woodland

The v24 stand begins at the campus keep-out boundary. The campus trees themselves are the app's `campus.json`
entries; they were not moved and `campus.json` was not modified.

For a visually seamless edge, Codex can draw those entries with v24 meshes through
`vegetation/campus_species_map24.json`:
- choose the variant deterministically by hash of the entry id;
- set the scale from the entry height, clamped to 0.75–1.25× the library height;
- keep colliders unchanged.

The terrain control map puts forest floor under the campus.json trees (blurred), so the ground also continues
across the seam. One open item: that blur makes a dark patch on the open field (see the environment handoff,
section 4).

## 6. Wind (optional)

lod0 and lod1 carry `bounverse.wind.v1` packed data, the same as the Step 18 wind pack:
- `COLOR_1` holds the wind weights (u8 normalised);
- `TEXCOORD_1` holds (pivot index, stiffness);
- `node.extras.windPivots` lists the limb pivots in model space.

A vertex shader can bend each vertex about its pivot by `weight * stiffness * sway(t, instance phase)`. The lod2
and lod3 cards have no wind data. Sway them as one rigid unit with a small amplitude, or keep them static.

## 7. Material settings

| Material | Settings |
|---|---|
| Foliage | `MeshStandardMaterial`, `map` = foliage_albedo (sRGB), `normalMap` = foliage_normal, `alphaTest 0.42`, `side FrontSide` (back faces are in the mesh), roughness about 0.8, `vertexColors` per the contract rule |
| Bark | bark_* albedo and normal, roughness 0.9 |
| Impostors | the same alpha rule, `map` = impostors_albedo, `normalMap` = impostors_normal |

Shadows: lod0 and lod1 should cast shadows. lod2 and lod3 should cast none (the QA renders do this).
