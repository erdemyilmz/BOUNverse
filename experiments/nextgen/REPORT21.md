# Step 21A: reference-driven landscape reconstruction

Tools and assets were all free and local: Blender 4.5 (GPU bake), the three.js QA renderer, KTX-Software, gltfpack, and CC0 scans from Poly Haven and ambientCG. No paid APIs were used.

Nothing earlier was overwritten:
- New files are under `v21` paths.
- The 20A manifest is kept as `production/manifest.v20.json`.
- Rollback: copy that file over `manifest.json`.

The Codex contract is `ENVIRONMENT_ASSETS_HANDOFF_21A.md` at the project root.

## 1. Evidence

**Sources.** All photographs are reference only, never textures.
- The owner's night photograph of Anderson. The file attached to the 21A brief is the same photograph.
- The Commons "Boğaziçi Üniversitesi gece" photograph, taken from the roundabout. I solved its camera with `l21/pose_gece.py` at rms 9.1 px, f 1158 px, and it became the third Anderson camera.
- The Commons December 2016 daytime photograph (the 20A day16 camera).
- The 2019 Commons photograph of Washburn taken over the basketball court, plus Washburn in February 2017.
- The 1922 Robert College photographs (Theodorus, Anderson, Washburn) and the university POI photo of Theodorus.
- The ten registered walk-through frames from 19A (r01–r10).
- New: the 1922 Robert College catalogue text (archive.org, public domain; `data/references/rc1922/README.md`).

**Placement method.**
1. Take photo bearings from the solved cameras.
2. Intersect them with known lines: the terrace hedge line, the stair cheek lines, the bank lines.
3. Take heights from the trunk base and crown top rows at the solved distance.

A placement is marked **observed** when the plant, its form and its position are visible. It is **estimated** when its presence is visible but its position or size depends on an assumed distance. It is **inferred** when it is a density only (bank groundcover).

## 2. Anderson garden (`garden/v21/anderson_garden.glb`, `anderson_banks_lod0/1.glb`)

**What the photographs show** (gece, night, day16 and the 2016 photograph):
- The central garden steps down in stone-edged terraces with seating.
- Both side stairs have low stone cheek walls.
- An iron railing runs in front of the ground storey.
- A clipped hedge runs along the top terrace.
- Large terrace trees stand in front of the facade: two broadleaf crowns and a dense evergreen in the centre, and a big tree beyond the north stair.
- A cedar and a large tree mass stand at the south end.
- There are clipped shrubs: a ball north of the north stair and a column at its foot.
- Planted banks with informal shrubs lie between the stairs and the roundabout.

**What I built.**
- **Seating.** Stone seating copings (0.38 m) and rubble risers on the app's existing 8 walkable Stepler tiers. No physics change.
- **Edges.** A kerb wall to the road, and cheek walls (0.32 × 0.55 m) on both stairs.
- **Railing.** The areaway railing (balusters 0.13 m apart, rails at 0.08 and 0.96 m), 2.2 m off the facade.
- **Plants.** 14 plants plus the 2 m-module clipped hedge (table in the handoff, B4).
- **Banks.** 515 m² of planted bank on slopes that were bare terrain, with 900 inferred groundcover instances. The bank mesh is masked off paving, stairs, paths and footprints.
- **Removed.** The visual Stepler boxes (`turf_3`, `stone_steps_4`) and the old procedural hedge.

**Known differences** (sheets S1 and S2):
- The real vegetation is darker and denser than ours.
- The app's twin stairs and central seating are wider and further apart than in the photographs. Projected into the gece camera, the stair feet land about 175 px and 180 px outside the real ones. This is a physical-geometry question, so it is handed to Codex (handoff C1).
- The patches left of the south stair and right of the north stair are paved in the app's data. In the photos they are planted (handoff C2).

## 3. Vegetation library (`library/v21`, 32 GLBs)

All assets have LOD0/LOD1 and wind v1 (the 18A contract). Foliage cards use `KHR_materials_diffuse_transmission` and the 18A self-shadowing set-up.

**Trees.** Each structure has its own branching rules, envelope and leaf atlas, not just a rescale:

| Tree | Character | Height / crown | LOD0 triangles |
|---|---|---|---|
| terrace21_a/b/c | tall irregular broadleaf (the terrace trees) | 14.3–15.7 m, crowns 10–14 m | 80–114k |
| spreading21_a/b | broad low-branching mass (platanus bark) | 10.4–11.2 m, crowns 14–15 m | 110–123k |
| ovoid21_a/b | dense evergreen ovoid (laurel-type atlas) | 8–8.5 m | 17–24k |
| multistem21_a/b | small multi-stem tree | 4.7–5.3 m | 12–14k |

- **New atlases:** ovate, laurel, smallleaf and ivy, made from ambientCG LeafSet022 and LeafSet016 (CC0), recoloured.
- **Shrubs:**
  - `topiary_ball21`, `topiary_column21`, `clipped_mound21` and `hedge_box21` (2 m module): dense shells, so they read as clipped;
  - `shrub_informal21` and `shrub_bed21`;
  - `ivy_mat21`: a wall patch.

## 4. Other areas

- **Basketball court and café terrace.**
  - The r09 and r10 frames and the 2019 photograph show a tall chain-link enclosure with hoops, a blue court surface, and stone pines beyond. I built a 4 m fence and hoops (`court_fence.glb`), re-toned the court surface blue, and placed 4 stone pines (bearing observed, distance estimated).
  - The app's court is about 6.6 m from the terrace path. The photo puts it about 2–3 m away (handoff C3).
- **Washburn climbing vegetation.**
  - The 2019 court-side photograph shows heavy climber on the court-facing walls. The February 2017 entrance-side photographs show none.
  - I covered only the three court-facing walls (`washburn_climber_lod0/1.glb`). Glass openings are traced from the v20 model and kept clear, and the top edge is irregular between 9 and 15.5 m.
  - The r07 and r08 frames show winter-bare vines on Hamlin and the passage building. I did not add those: the frames are winter, and the coverage would be a guess.
- **Rectorate climbing vegetation: not reproduced.** The 20A Rectorate photograph cannot be tied to a specific wall, and the period is unclear.
- **Güney Meydan.** Its three hedges are re-laid on their mapped lines with the clipped `hedge_box21` modules, 1.2 m high, replacing the textured boxes. Its trees and lawn are the 19A set, unchanged. The r01 and r03 cameras sit inside an existing tree crown, a pre-existing placement that is not changed here.
- **Albert Long Hall.** It has no new evidence of landscape in our sources beyond the 19A set, so it is unchanged.

## 5. Architecture

- **Theodorus Hall** (`buildings/v21/BSC-014`, builder `pipeline/architecture/theodorus21.py`).
  - Added: five stone gables on the street facade facing Anderson. Two large ones sit over projecting bays (one is the entrance bay) and three are small dormer gables. Each has coping, kneelers, a finial and a two-light gable window.
  - Status: presence and order are observed in the 1922 photograph and the university POI photo. Positions and sizes are estimated (±0.7 m). The gable windows are inferred.
  - The rest of the 19A model is unchanged. The lightmaps are rebaked.
- **Dodge, Henrietta Washburn and Gates.** I still have no exterior photographs.
  - The 1922 catalogue confirms the Dodge Gymnasium (1904) is "blue limestone … with trimmings of white stone". It gives no architectural description of Henrietta Washburn Hall and does not mention Gates Hall.
  - The Commons plates from that catalogue include no gymnasium or Henrietta Washburn view. Commons search was rate-limited during this step.
  - Nothing was invented. The 20A ranking stands.

## 6. Ground and lighting

- **Paving (published as a candidate, not active, see section 9).** Regenerated from Codex's 20B support export (`ground21.py`). Each vertex inside a support region takes the engine's own support height.
  - Result: max deviation 0.0 m and 0 vertices over 5 mm, out of 20,794 LOD0 vertices.
  - Before: the 18A paving was up to 0.37 m off (707 vertices over 5 mm).
- **Lightmaps.** New lightmaps for the paving and Theodorus. The bake set-up is the same as 18A–20A: sun-suppressed sky, sun 2.8 #fff3df for the bounce, 512/1024 spp, and AO at 0.6 m. The occluders include the v20 Anderson and Washburn models and the new garden.

## 7. Validation sheets (`eval21/sheets/`)

In the sheets, base is 20A production and fin is 21A.

| Sheet | Content |
|---|---|
| S1_anderson_day | day16, gece and night photo cameras: photo, base, fin |
| S2_anderson_night | experimental night (20A floodlights; nothing baked into albedo): photo, base, fin |
| S3_pedestrian | six pedestrian-height views around the garden and routes: base, fin |
| S4_refs_meydan / S5_refs_hamlin_court | the ten registered walk-through frames: photo, base, fin |
| S6_routes_theodorus | Güney Meydan hedges, the court/Washburn, Theodorus: base, fin |
| evmap_anderson / evmap_all | vegetation placement and evidence map (status colours, hidden items, photo cameras, stairs) |

## 8. Compression

meshopt + KTX2 variants exist for all 21A files (`compressed/v21`, `compression21.json`):
- **Wind data:** preserved in all 32 vegetation files.
- **Trees:** shrink 30–60 % on disk.
- **Garden meshes:** they carry JPEG photo textures, so their KTX2 versions are larger on disk but much smaller in GPU memory. Meshopt-only variants are included as well.

## 9. Validation

- **Published:** v21, with `manifest.v20.json` kept as the rollback. Production tests pass 13/13.
- **App check:** `prodstate21.mjs`, run against the dev server at `?dev&production=baked`.
  - With the v21 paving active, the app's own runtime support check rejected it: p99 1.1 mm, but max 0.61 m, with outliers starting at 2–4 cm along the passage edge (x 165–177).
  - The cause is that the live support differs from the exported 20B file, or runtime grading moves those vertices.
- **Fix:** `ground.lods` is back on v18, and the v21 paving and its lightmaps are published as a candidate (`ground.step21_candidate`). The app reports PRODUCTION · BAKED INDIRECT again, and tests still pass 13/13.
- **Next step for this:** in the handoff (C4). One rerun of `ground21.py` + bake once Codex confirms the live support.
