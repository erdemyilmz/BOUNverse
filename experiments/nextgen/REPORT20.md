# Step 20A: architectural accuracy (Anderson Hall benchmark)

Free tools and assets only (Blender 4.5, three.js QA renderer, KTX-Software, gltfpack, Poly Haven CC0 scans). Nothing earlier was overwritten: new files are under `v20` paths, and the 19A manifest is kept as `production/manifest.v19.json`.

## 1. Anderson Hall: evidence and measurements

**Sources.** All photographs were used as reference only, never as textures.

- The owner's night photograph from the lower approach: `data/references/anderson20/owner_night_lower_approach.jpg`.
- The Commons photograph "Anderson Hall, Boğaziçi University, December 2016" (MHIRM, CC BY-SA 2.0).
- The Commons photograph "Anderson Hall, Bogazici University" (2005, public domain).
- The Robert College photograph of Anderson Hall, about 1922 (public domain). It shows the front with no trees.
- The Commons photograph "Boğaziçi Üniversitesi gece" (2020, CC BY-SA 4.0).
- The official GIS footprint and the refined terrain.
- History: the university chronology says the building was completed in 1913 and designed by A. D. F. Hamlin.
- Provenance and licences are recorded in `data/references/commons20/commons20.json` and `production/licenses20.json`.
- No plans, elevation drawings or published measurements were found.

**Method.** Two independent camera solves (`scripts/a20/pose_night.py` and `pose_day16.py`):

- Night photograph: horizontal bearings of 11 facade features, with the camera constrained to the lawn footpath. The fit is 9 px rms. The camera stands 84 m away at about 2x zoom.
- 2016 photograph: 13 facade points, fitted at 6.5 px rms. Distance and focal length trade off against each other, so I used f = 4000 px. That puts the camera 7 m from the night photograph's camera, at the same distance.

**Heights above the model base (y = -9.896).** The two photographs agree with each other.

| | Night photo | 2016 photo | Model before | Step 20A | Status |
|---|---|---|---|---|---|
| Top-floor window head | 18.07 | 18.08 | 18.1 | 18.07 | observed |
| Cornice top | 19.0 (18.2–19.8) | 19.19 | 19.4 eave | 19.08 | observed |
| Ridge | 23.25 (22.4–24.1) | 23.14 | 23.3 | 23.25 | observed |
| Bay gable cap | 21.7 / 21.4 | | ~21.0 (triangular) | 21.6 | observed |
| Storey sills | 6.45 / 10.75 / 15.9 | consistent | similar | same | observed |
| Ground storey | hidden | hidden | | 1.9–4.2 | inferred (1922 proportions) |

**Conclusions.**

- The building height was already right, so it was **not** raised.
- The footprint (GIS), orientation, base and window axes were also right. The fitted axes fall within 0.25 m of the model.
- The roof pitch is about 27°, a red clay-tile hip roof (observed).
- The site slopes. The front base is at -9.9, and the rear ground is about 5 m higher. The ground drops a further 3.2 m to the roundabout, down the twin stairs. See `eval20/sheets/F_anderson_section.png`.
- **What was wrong was the identity.** The old model had grey rubble everywhere, small triangular gables, thin arch outlines, no loggias and no rusticated surrounds.

## 2. Anderson Hall rebuilt

The builder is `pipeline/architecture/anderson20.py`. It writes `data/architecture/BSC-050/v20/BSC-050_v20_arch.glb` and `spec20.json`, where every value is marked observed, estimated or inferred. The relief is real geometry:

- **Bays.** Two projecting smooth-ashlar bays with two-storey round-arched loggias 1.65 m deep. Each loggia has:
  - a pierced stone balcony with oval openings, on brackets;
  - a round-headed window behind the balcony;
  - a tripartite window below the balcony.
- **Bay tops and bases.** Shaped (curvilinear) gables with corner pedestals sit above the cornice. Below, each bay has a tripartite second-floor window and an arched entrance.
- **Windows.** Rusticated jambs (alternating long and short light blocks) on every window, set in warm grey-brown rubble panels. Third-floor windows are segmental-arched, with keystones and hood cornices. Top-floor windows are 6-over-6 sashes. Second-floor heads are shallow segmental arches.
- **Mouldings and roof.** A mitred plinth and two band courses, plus a frieze and an overhanging cornice with paired brackets. The roof is a clay-tile hip with ridge and hip caps.
- **Inferred parts.** The sides and rear follow the same vocabulary. Their lower windows are dropped where the terrain covers them. The rear annex and the two low ridge stacks are also inferred.

**Material library.** 8 CC0 scans in `data/architecture/materials/a20_*`, built by `scripts/a20/mat20.py`:

- grey and coursed rubble, cream ashlar, limestone trim;
- clay tile and slate;
- painted timber and painted iron.

Each is re-toned to colours sampled from the photographs, at real tile sizes. The details are in each `material.json`.

**Components.** `pipeline/architecture/components20.py` is not specific to any building:

- walls with real openings and reveals;
- sash windows, rusticated jambs and quoin chains;
- round and segmental arches with keystones, and hoods;
- brackets, turned balusters, balustrades and pierced parapets;
- shaped gables, mitred mouldings, and hip roofs with ridge caps.

Washburn's tower reuses them.

**Production.** `scripts/prod20.py` runs the 17A layout, realism and LOD steps. `lm_uv`, `job20` and the Blender bake use the 18A lighting set-up, and `post17` finishes the files. LOD0 has 61.7k triangles and LOD1 47.2k, with 121 window interiors.

## 3. Comparisons (`eval20/sheets/`)

- **A_anderson_day.** The 2016 photograph compared with the current model, the Step 20A model at the solved camera, and the running app from the lawn.
- **B_anderson_night.** Your night photograph compared with the current and Step 20A models at the solved camera, and an experimental night render.
  - The night render uses 9 warm terrace floodlights plus the LED lamp at the stair foot. Their positions are inferred from the photograph.
  - The lighting is a QA option in `render.html` (`setup.night`). It is not baked into any albedo.
- **C_anderson_elevations, C2_anderson_1922.** Orthographic front and side elevations before and after, and the front against the 1922 photograph.
- **D_anderson_views.** North-east and south-east obliques, the rear, and the north stair foot, before and after.
- **F_anderson_section.** Building and terrain sections on the centre axis and the north-bay axis. They also show the photo-measured levels and the OSM stairs.

**Perspective versus geometry.** At both solved cameras, the rows of the cornice, the window heads and sills and the stair base agree within about 10 px. The vertical and horizontal fits are in `work/v20/*_pose.json`. Differences that remain:

- **Vegetation and terrace planting:** real trees hide the ground storey, and the QA scene has fewer of them.
- **Lighting and season.**
- **Loggia darkness:** the real recesses read darker under overcast sky. They are 1.65 m deep in the model.

None of these comes from the camera.

## 4. Audit of the other historic buildings (ranked by impact on recognisability)

| # | Building | Finding | Evidence | Action |
|---|---|---|---|---|
| 1 | Anderson Hall | Identity wrong; height right | 2 solved photographs, 1922 photograph | **Rebuilt** (above) |
| 2 | Washburn Hall (BSC-018) | **Tall corner tower missing.** It rises about one storey above the 17.2 m eave, with rusticated corners and an arcaded top storey. | 1922 photograph (PD), 2019 court photograph (Ks2754, CC BY-SA 4.0), and the GIS footprint's 6.0 × 7.5 m east-corner projection | **Added** (`pipeline/architecture/washburn20.py`). Height 22.0 m ±1.5 (estimated). The rest of the 14 December model is unchanged. Rebaked. |
| 3 | Henrietta Washburn Hall + Dodge Hall (BSC-041) | **The merge is justified by the mapping:** the official GIS has one polygon (Öğrenci Faaliyetleri Binası), and the OSM Dodge way lies 90 % inside it, covering 43 % of its area. **The identities are not verified.** History says two buildings, Dodge Gymnasium (1904) and Henrietta Washburn Hall (1914, social hall and theatre). The model gives the gym wing the same 4-storey window grid, which is inferred and unlikely for a gymnasium. | GIS footprints, university chronology. No exterior photograph found (Commons search, video logs). | Not changed. Needs exterior photographs. |
| 4 | Theodorus Hall (BSC-014, not on the list but next to Anderson) | The 19A model has one classical pediment. The 1922 photograph and the university POI photograph show several gabled bays rising above the eaves. | 1922 photograph (PD), POI photo geopoi/54/49 | Recommended next. |
| 5 | Gates Hall (BSC-023) | No photograph or footage of this building exists in our sources. Everything is inferred. | none | Not changed. Needs a photograph. |
| 6 | Van Millingen Hall / Rectorate (BSC-053) | Consistent with the Commons photograph: off-white plaster, sashes, white surrounds. The ivy is deliberately not modelled. | Commons 2019 (Ks2754) | none |
| 7 | Albert Long Hall (BSC-057) | Consistent: gable with clock, tower, tall roof. | video 769 s, Commons 2017 (CC BY 3.0) | none |
| 8 | Hamlin Hall (BSC-021) | Consistent: mansard with dormers, white frame on rubble. | video, 1922 photograph | none |

Renders for the audit: `eval20/audit/` and `eval20/w_before|w_after/`. Sheet: `E_washburn_tower.jpg`.

Anderson's character was not copied onto any other building. The Washburn tower uses Washburn's own materials and storey lines.

## 5. Published (`production/`, step 20A)

- **Buildings:** `buildings/v20/BSC-050_lod0/1.glb` and `BSC-018_lod0/1.glb`. The manifest entries keep the exact campus transforms. `step20` records the change, evidence, spec, builder and the replaced 17A LODs.
- **Lightmaps:** `lightmaps/v20/*.hdr` plus `lightmaps.json`, which is the 19A contract with these two buildings' entries replaced.
- **Compressed:** `compressed/v20/lightmaps/*.ktx2` (rgba16f + zstd) and `compressed/v20/buildings/*.glb` (meshopt + KTX2, listed under `buildings20`, optional). The index is `compressed/v20/compressed.json`.
- **Materials:** `materials/v20/a20_*` (the material library).
- **Licences:** `licenses20.json`, plus a Step 20A section in `LICENSES.md`.

**Checks.**

- `npx tsx --test src/production*.test.ts`: 13 out of 13 pass.
- The app reports **PRODUCTION · BAKED INDIRECT**.
- In-app captures are in `eval20/app_after/`.

## 6. Not done / needs input

- **Terrace in front of Anderson.** The terrace, retaining walls, twin stairs and planting are physical, pedestrian geometry owned by the infrastructure code. I documented the evidence (1922: a grass bank and two straight stairs; today: a terraced central garden, side stairs, and a retaining edge at the roundabout), but I did not change it. See the 20A handoff.
- **Henrietta Washburn / Dodge and Gates:** need exterior photographs.
- **Theodorus:** the gabled bays are the next fix.
- **Chimneys:** the two low ridge stacks on Anderson are inferred. No photograph shows them clearly.
