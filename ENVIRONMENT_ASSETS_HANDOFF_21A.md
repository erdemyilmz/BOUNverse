# Environment assets handoff: Step 21A (for Codex)

Step 21A is about landscape identity around Anderson Hall, Güney Meydan, Hamlin and Washburn, and the court and café terrace. Everything is published under new `v21` paths in `frontend/public/campus/production/`. All earlier files are kept.

**Rollback.** Copy `production/manifest.v20.json` over `production/manifest.json`.

**What the app picks up without code changes.**
- Theodorus Hall's new model (`buildings/v21/BSC-014_*`) and its lightmaps.
- The new lightmap contract (`lightmaps/v21/lightmaps.json`).

**What needs your loader** (section B):
- the landscape placements;
- the four garden meshes;
- the hides.

## A. Published files (`frontend/public/campus/production/`)

| Path | What | Status |
|---|---|---|
| `ground/v21/guney_ground_lod0/1.glb` (**candidate, not active**, see C5) | Paving regenerated on your Step 20B support export (`support20.json`). Every vertex inside a support region takes the engine's own height. Checked on 20,794 LOD0 vertices: max deviation 0.0 m, 0 over 5 mm. The 18A paving had up to 0.37 m against the 20B support. The court surface is re-toned blue (2019 Commons photo, r10 frame). | `ground.lods` stays on v18. The v21 files are under `ground.step21_candidate`, with their lightmaps in `lightmaps/v21/guney_ground_*.hdr` and `compressed.json step21.candidate_*`. |
| `buildings/v21/BSC-014_lod0/1.glb` | Theodorus Hall: five stone gables on the street (south) facade. Two large ones sit over projecting bays (one is the entrance bay) and three are small dormer gables. Each has coping, kneelers, a finial and a two-light window. Spec: `data/architecture/BSC-014/v21/spec21.json`. | Collider unchanged: everything new is above the 11.6 m eave. |
| `lightmaps/v21/*.hdr`, `lightmaps/v21/lightmaps.json` | The 20A contract with `bldg-osm-way-162852683` (Theodorus) lod0/lod1 replaced. The ground entries are still 18A. Same binding as before: TEXCOORD_2, RGBE, indirectOnly, includesAO, includesSkyBounce. | `manifest.lightmaps` points here. |
| `library/v21/<category>/*_lod0/1.glb` | 21A vegetation. 9 trees in 4 structures: `terrace21_a/b/c`, `spreading21_a/b`, `ovoid21_a/b` and `multistem21_a/b`. Plus 7 forms: `topiary_ball21`, `topiary_column21`, `clipped_mound21`, `hedge_box21`, `shrub_informal21`, `shrub_bed21` and `ivy_mat21`. Wind v1 attributes `_WIND` and `_BRANCH` are as 18A. Foliage uses `KHR_materials_diffuse_transmission`. | Listed in `manifest.landscape21.library` (bytes, sha256, triangles, wind block, evidence). |
| `garden/v21/*.glb` | `anderson_garden.glb`: stepped stone seating copings, rubble risers, kerb wall, stair cheek walls, and the iron areaway railing. `anderson_banks_lod0/1.glb`: planted banks. `court_fence.glb`: 4 m chain-link with hoops. `washburn_climber_lod0/1.glb`: ivy on the court-facing walls. | Visual only, no colliders. See B3. |
| `landscape/v21/landscape21.json` | Placements, hides, meshes and groundcover. Schema `bounverse.landscape.v1`. | `manifest.landscape21.placements` |
| `compressed/v21/...` | meshopt + KTX2 variants of every file above. Vegetation is wind-packed as in 18A (COLOR_1 = `_WIND`, TEXCOORD_1 = `_BRANCH`, `node.extras.windPivots`). Wind is verified in all 32 vegetation files. Garden meshes also get meshopt-only variants, because their photo textures are smaller on disk as JPEG. Lightmaps are KTX2 rgba16f. | `compressed/v21/compressed.json` (the 20A index plus `step21`). `manifest.compression.step18.index` points here. |
| `licenses21.json`, `LICENSES.md` | Sources and licences. | |

## B. Loader work for the landscape (your side)

### B1. Placements (`landscape21.json → placements[]`)

Each placement has:
- `id` and `asset`;
- `xz` in campus metres;
- `y_support`: the 20B support height at xz, for checking. Please sample your own support at runtime.
- `height_m`. Scale is `height_m / native_height_m`, uniform.
- `yaw`: radians about +Y;
- `status` (`observed`, `estimated` or `inferred`) and `evidence`.

Asset resolution:
- Ids ending in `21`, `21_a` and so on are in `manifest.landscape21.library`.
- `cedar_*`, `stonepine_*` and `veg_*` are existing manifest library ids (18A/19A). Use their existing LOD and wind handling.

Hedges are modules:
- `hedge_box21` instances sit every 2.0 m along a line, with yaw along the line. Native module: 2.1 m long, 0.84 m deep, 1.12 m high.
- Ids `and-terrace-hedge-NN`: the Stepler terrace hedge at x 61.6, z 43.3 → 56.7.
- Ids `gm-036-21-NN`, `gm-037-21-NN`, `gm-038-21-NN`: the Güney Meydan hedges re-laid on the same lines at 1.2 m.

Groundcover (`groundcover[]`): 900 instances of 18A ground-vegetation ids on the Anderson banks. `asset`, `xz`, `yaw` and `scale` are given; the status is inferred density.

### B2. Hides (please drop these when `landscape21` is loaded)

| What | Why |
|---|---|
| `environment/production/placements.json` items `gm-hedge-stepler`, `gm-036`, `gm-037`, `gm-038` | Replaced by `hedge_box21` modules on the same lines. The old procedural hedge read as a textured box. |
| Your inferred plants `anderson-crown-i` (5 broadleaf_young) and `anderson-hedge-row-k` (hedge_procedural rows) | Replaced by photo-placed plants (B4). |
| In `campus/models/guney/hardscape.glb`, the primitives with materials `turf_3` and `stone_steps_4` (the Stepler terrace boxes) | `anderson_garden.glb` replaces them on the same walkable tiers. The QA copy without them is `experiments/nextgen/work/v21/garden/hardscape_qa.glb`. |
| If you swap globally: `hedge_procedural` → `hedge_box21` | Optional. It is the same footprint per 2 m module. |

### B3. Meshes (`landscape21.json → meshes[]`)

All are at position [0, 0, 0] in the campus frame (world coordinates baked in) and are visual only.

| id | Notes |
|---|---|
| `anderson-garden` | Seating copings sit on your 8 Stepler tier treads (y -10.353 … -12.519, 1.5 m treads). The cheek walls (0.32 × 0.55 m) follow both Anderson stairs' edges. The railing is on the facade line v = 2.2 m, u 13–29 m. Nothing overlaps a walkable tread except the 0.38 m coping at each tread's front edge. If players should not walk through the cheek walls, add thin box colliders along `STAIRS` in `experiments/nextgen/scripts/l21/garden21.py`. |
| `anderson-banks` | Height is support + 0.008 m. It is masked off paving, stairs, paths, footprints and the roundabout. Draw it with polygonOffset like the 18A decals. LOD1 beyond about 60 m. |
| `court-fence` | 4.0 m fence, 0.35 m outside the court polygon. Alpha BLEND, double-sided. No collider is needed unless you want the court enclosed. |
| `washburn-climber` | Cards 0.05–0.4 m off Washburn's three court-facing walls, with glass openings kept clear. `KHR_materials_diffuse_transmission`. Wind optional (small flutter). |

### B4. Placed plants (observed / estimated)

These are taken from photo bearings on solved cameras (gece, night, day16, plus the refs19 frames) and placed on our existing garden topology.

| id | asset | xz | height | status |
|---|---|---|---|---|
| and-n2 | terrace21_c | (66.9, 28.2) | 15 m | observed |
| and-n1 | terrace21_a | (71.5, 43.2) | 11 m | observed |
| and-c2 | terrace21_b | (58.7, 45.9) | 12.4 m | observed |
| and-c1 | ovoid21_a | (58.7, 51.7) | 7.1 m | observed |
| and-s1 | multistem21_a | (55.2, 58.6) | 8 m | observed |
| and-cedar-s | cedar_b | (60, 62) | 9 m | observed |
| and-south-mass | spreading21_b | (60, 66.9) | 15 m | estimated |
| and-behind-lamp | ovoid21_b | (60.9, 30.3) | 4.5 m | estimated |
| and-ball-n / and-column | topiary ball / column | (70, 35.9) / (75.4, 43.3) | 1.6 / 2.2 m | observed |
| and-bank-n1, s1, s2, and-bed-sfoot | informal shrubs / bed | see json | 0.8–1.5 m | observed / estimated |
| court-pine-1…4 | stonepine_a/b/c | (249, 77), (242, 90), (234.5, 101), (252, 64) | 12–14 m | estimated (bearing observed) |

Map: `experiments/nextgen/eval21/sheets/evmap_anderson.jpg` and `evmap_all.jpg`.

## C. Physical points for you (evidence only; I changed no physical surface)

1. **The Anderson stairs and terrace are wider and further apart in the app than in the photographs.** In the solved gece camera (rms 9.1 px):
   - the app's stair feet project to x ≈ 83 px (south inner edge) and 1408 px (north inner edge);
   - the photo shows the south foot at 258–437 px and the north foot at 1224–1403 px;
   - the app's tiers span 370–1178 px at the bottom, against about 560–1065 px in the photo.

   So the two flights are roughly 2–3 m too far apart each, and the central seating is about 35 % wider than the real one. The visual garden follows your physics. If you move the stairs, I will regenerate `anderson_garden.glb` from the new support in one run (`garden21.py`).
2. **The paving left of the south stair and right of the north stair** (between the stairs and the roundabout) is paved in your data. The photographs (December 2016, gece, night) show planted banks there. The banks mesh stops at the paving. If you agree, remove those paved patches and the banks will fill them.
3. **The court is too far from the café terrace.** In r09_cafe_terrace (camera 204.5, 86.3) the fence is about 2–3 m from the path. The app court's SW edge is about 6.6 m away. Its corners are (230.47, 60.54), (210.07, 82.42), (223.16, 94.53), (243.56, 72.64), flat at y -18.46. A shift of about 3.5–4 m towards the terrace would match. The fence mesh follows the current court; I will rebuild it if you move the court.
4. **The v21 paving fails your runtime support verification.** I built it from `support20.json` (your 20B export), and offline every vertex matched that export to 0.0 m. In the app, `verifyConformedGround` rejected it: 95,490 checked, p99 1.1 mm, max 0.61 m. The first outliers are 2–4 cm along the passage edge, x 165–177, z ≈ 64. So the live support differs from the export there, or `gradeLegacyPaving` / `closePassageEdge` move those vertices before the check. I put `ground.lods` back on v18 and the app reports BAKED INDIRECT again. Please send a fresh support export, or tell me which runtime steps apply to a conformed v21 ground. I will regenerate and rebake in one run (`ground21.py`, `job21.py`).
5. **Theodorus collider:** unchanged (gables are above the eave).

## D. Checks

- Production tests: 13/13 pass after publication. The app (`?dev&production=baked`) reports PRODUCTION · BAKED INDIRECT with the v18 paving active. With the v21 paving it reported ARCHITECTURAL FALLBACK (C4). Script: `experiments/nextgen/scripts/prodstate21.mjs`.
- QA renders: `experiments/nextgen/eval21/` (`base` = 20A production, `fin` = 21A, `*_n` = experimental night), sheets in `eval21/sheets/`.
- QA scene: `render21.py <tag> <cams> land=l21/land_v1.json ground=v21 bldg=BSC-014:<url>|<lightmap>` (the atlas_pilot renderer; frontend source untouched).
