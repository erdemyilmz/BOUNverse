# BOUNverse geodata pipeline

Geographic-to-3D pipeline that turns open geodata (and, optionally, permitted videos)
into the runtime files the engine loads from `frontend/public/campus/`. First target:
Boğaziçi University South Campus (OSM way 41731417, "Boğaziçi Üniversitesi Güney
Yerleşkesi").

Ownership: this pipeline writes only `pipeline/`, `data/` and `frontend/public/campus/`.
`contracts/` (incl. `campus.schema.json`, `INTEGRATION.md`), the frontend source, the root
`README.md` and `.gitignore` belong to the engine work and are only read here.

## Quick start (Windows, PowerShell)

```powershell
cd "C:\Users\serha\Documents\ChatGPT\bogazici openworld\pipeline"
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py run          # acquire -> process -> generate -> export -> validate
.venv\Scripts\python.exe -m pytest -q tests
```

The baseline needs no API keys and no paid service. Network is used only for Overpass,
the Copernicus DEM bucket and (optionally) Overture on first run; everything is cached.

## Stages (each rerunnable on its own)

| Command | Reads | Writes |
|---|---|---|
| `acquire [--refresh]` | config | `data/raw/osm/*.json` (+`.meta.json`), `data/raw/dem/*.tif`, `data/raw/overture/*.json` |
| `process` | raw data | `data/processed/scene.json`, `heightfield.npz` |
| `generate` | scene | `frontend/public/campus/models/**`, `textures/landcover.png`, `data/processed/generation_report.json` |
| `export` | scene + generation report (+ reconstruction/enhancement registries) | `campus.json`, `metadata.json`, `ATTRIBUTION.txt` |
| `validate` | campus.json | `data/processed/validation_report.json` |
| `video` | `data/videos/*` | `data/frames/**`, `data/processed/video/**` |
| `hardware` | – | prints GPU / tool availability |
| `reconstruct --group G [--dense] [--method splat]` | candidate group | `data/reconstructions/G/**` |
| `measure --group G` | sparse model + scene | `data/reconstructions/G/measurements.json` (heights; OSM assignment only if registration is unambiguous) |
| `align --group G` | `data/processed/control_points/G.json` | aligned GLB + `data/processed/reconstruction_assets.json` |
| `enhance [--provider http_texture --prompt ...]` | `.env` | `data/processed/enhancement/**` (never auto-placed) |
| `atlas plan\|run\|resume\|status\|health` | frames + `.env` (`WLT_API_KEY`) | `data/processed/atlas/**`, `splats/`, `atlas_mesh.glb` (paid steps need `--approve`) |
| `reconstruct --video V --start S --end E [--fps F]` | a video file | segment group from a time range, then COLMAP |

`python main.py run --stages generate,export,validate` reruns a subset.

## Layout

```
pipeline/
  main.py               CLI
  common.py             paths, config, IO
  config/               south_campus.json (region + all tunables), videos.json,
                        building_overrides.json (cited manual corrections)
  acquisition/          overpass.py (cache, rate limit, mirror fallback), dem.py (Copernicus GLO-30),
                        overture.py (optional DuckDB GeoParquet query)
  geospatial/           projection.py (local frame), osm_parse.py, terrain.py, scene.py (process stage)
  generation/           meshes.py (extrusion, roofs, stairs, grids), builder.py (generate stage)
  exporters/            campus_export.py, validate.py, campus_contract_v1.schema.json (self-check copy)
  video_processing/     analysis.py (blur, hashes, view cues, ORB+RANSAC), pipeline.py (video stage)
  reconstruction/       hardware.py, runner.py (COLMAP SfM/MVS, Nerfstudio splatfacto), align.py (Umeyama)
  enhancement/          providers/ (base interfaces, generic HTTP textures), atlas/ (client.py, workflow.py), runner.py
  tests/
```

## Coordinate system

- Origin = centroid of the campus boundary polygon; `origin.elevation` = Copernicus DSM height there (EGM2008).
- Horizontal: transverse Mercator centred on the origin (k0 = 1), X = east, Z = south (= −north).
- Y = elevation − origin.elevation. The sea surface (0 m) is at Y = −origin.elevation.
- Terrain GLB vertices are in this shared frame. Building GLBs are local (origin = footprint
  centroid at the lowest terrain point under the footprint) and placed by `assets[].position`.
  Each has a 3 m foundation below Y=0 so slopes do not show gaps.
- Terrain heights used for paths, trees, stairs and building bases are interpolated on the
  same triangles as the exported terrain mesh, so draped features sit exactly on it.

## How campus.json is filled (per contracts/INTEGRATION.md)

- `terrain.modelUrl` → `models/terrain/terrain.glb` (heightfield mesh, land-cover texture, `sea` node).
- `buildings[]` → OSM footprints with `render: false`; the visible model is the matching
  `assets[]` entry `bldg-<id>` (type `building`). No `buildings[].modelUrl` (that field means
  campus-space geometry in the engine).
- `assets[]` also holds `stairs-<pathId>` (stepped geometry for `highway=steps`) and, after
  `align`, `recon-<group>` reconstructions.
- `paths[]` → OSM centerlines densified to 3 m, Y draped on terrain + 6 cm. Types: road,
  service, footway, pedestrian, path, steps, cycleway, track.
- `vegetation[]` → OSM trees / tree rows (measured) + procedural trees inside OSM
  forest/wood/scrub polygons (estimated). Type `pine` only when OSM says needleleaved.
- `landmarks[]` → named campus buildings + named POIs inside the boundary.
- `spawn` → walkable path point nearest Albert Long Hall (config `spawn`), feet 0.1 m above it.

All provenance lives in `metadata.json`: per building height source (`osm:height`,
`osm:building:levels`, `overture`, `override`, `default`), status (`measured`/`estimated`),
confidence, roof status, base elevation method; per path width source; per tree
measured/procedural; data sources, licences and attribution.

## Data sources and licences

| Source | Use | Licence / attribution |
|---|---|---|
| OpenStreetMap via Overpass API | boundary, footprints, names, tagged heights/levels, roads, paths, steps, land cover, trees, landmarks, coastline | ODbL 1.0, "© OpenStreetMap contributors" – the app must display this with a link to openstreetmap.org/copyright |
| Copernicus DEM GLO-30 (AWS open data) | terrain, base elevations | Copernicus DEM licence, attribution text in `ATTRIBUTION.txt` |
| Overture Maps buildings (optional) | fill missing heights by footprint IoU | CDLA-Permissive-2.0 (+ODbL for OSM-derived rows) |

Evaluated, not used by default:
- **Overture** release 2026-11-18.0: 1,087 buildings in the area, only 5 with height/floors,
  all of which come from OSM, so it adds no new height information here today.
- **FABDEM** (bare-earth version of Copernicus, removes trees/buildings) would be better
  terrain, but is CC BY-NC-SA 4.0 (non-commercial) – only use if that fits the project.
- **ALOS AW3D30 / SRTM** – same or coarser resolution than Copernicus, no benefit.
- No open lidar / high-resolution DTM is published for Istanbul; a municipal or university
  survey would be the real upgrade (drop a GeoTIFF in `data/raw/dem/` and point `dem.url_template` at it).
- Google Maps / Earth imagery or 3D tiles: not used (terms of service).

## Videos (Phase 3)

Put permitted copies in `data/videos/` (see `data/videos/README.md`), then `main.py video`.
Per video: sample at 2 fps, measure sharpness (Laplacian variance), dHash, HSV histogram and
view cues; split shots on colour-distribution changes; drop blurry frames (absolute and
relative to the shot median) and near-duplicates (dHash distance < 6 within 3 s); cap frames
per shot; label shots aerial / ground / uncertain from sky, horizon and edge-orientation cues
(heuristic, with per-shot overrides in `config/videos.json`); build an overlap graph with
ORB matches verified by fundamental-matrix RANSAC; connected components (split by footage
class) become reconstruction candidates with an assessment (promising / weak / insufficient).
Landmark identification only runs against reference photos you add under
`data/raw/reference_images/<landmark-id>/`, and every match is recorded as a candidate that
needs human confirmation. No camera positions are guessed.

## Photographic reconstruction (Phase 4)

`main.py hardware` lists GPU and tools. `main.py reconstruct --group <id>` runs COLMAP SfM
(GPU SIFT when available, sequential matcher for long single-video groups, exhaustive
otherwise) and writes an assessment (registration ratio, 3D points). `--dense` adds COLMAP
MVS + Poisson mesh; `--method splat` trains Nerfstudio `splatfacto` and exports a `.ply` to
`frontend/public/campus/splats/`. Georeferencing (`align`) needs ≥3 control points pairing
reconstruction coordinates with campus coordinates of identifiable features (e.g. OSM
building corners); it fits a similarity transform and rejects it above 2 m RMS. Only then is
the mesh placed into `campus.json`. If reconstruction is weak, use the curated frames as
references and record cited corrections in `config/building_overrides.json`.

### Optional data keys (Mapillary, OpenTopography)

`python main.py keys` checks all three keys with free calls. For Atlas these are read-only
list calls; OpenTopography uses one call of its daily quota. Key values are never printed.
The result goes to `data/processed/credentials_check.json`.

Coverage found on 2026-12-13:

- OpenTopography: EU_DTM returned no data for this area, and GEDTM30 passed the checks
  (median 5 m below the DSM, consistent with canopy removal). Terrain now uses GEDTM30.
- Mapillary: 299 images near the campus, but none inside it. The kept images show the
  coastal road and the Hisarüstü gate, so they cannot georeference campus buildings.

`OPENTOPOGRAPHY_API_KEY`: when set, `process` requests bare-earth DEMs in the order given by
`dem.opentopography.demtypes` (EU_DTM, then GEDTM30, then COP30). Each response is cached in
`data/raw/dem/` and checked against the Copernicus tile: coverage, decimetre encoding and
offset. The first one that passes replaces the DSM, and metadata.json and ATTRIBUTION.txt
name it. Without the key, nothing changes.

`MAPILLARY_ACCESS_TOKEN`: `python main.py mapillary` lists images in the campus bbox through
Graph API v4, thins them to one per 2 m and downloads 2048 px thumbnails into
`data/raw/mapillary/`. It registers the group `mapillary_campus`. Then
`reconstruct --group mapillary_campus` followed by `align --group mapillary_campus`
georeferences the model from the images' GPS, using auto-generated control points with a
70 % RANSAC trim. The images are CC BY-SA 4.0 and are used only as input; none are copied
into `frontend/public/campus/`.

### Heights from video (`measure`)

`measure` levels the model using the walk's plane and sets metric scale from an assumed
1.6 m camera height (about ±15 %). It then searches rotation, scale and position against OSM
building outlines and ways. Heights are assigned to OSM footprints only when the best fit
clearly beats the next distinct one. Otherwise tall structures are reported unassigned with
height percentiles. Nothing is written to `building_overrides.json` automatically, and video
values must be entered there as `estimated` with their evidence.

For single-video walks, COLMAP uses the incremental mapper. On the wide-angle quad walk,
`global_mapper` registered every frame but scattered the path. The assessment now includes a
trajectory-continuity check that flags such models as broken.

## AI enhancement (Phase 5, optional)

Copy `.env.example` to `.env`. The baseline never calls a paid service.

`http_texture` is any OpenAI-compatible image endpoint, used for tileable facade and roof
materials. Its outputs are stored under `data/processed/enhancement/` and recorded as
`ai_generated` with provider, model, prompt and inputs. They are never placed into
campus.json automatically.

### World Labs Atlas Developer API (replaces Marble, which ends 2027-01-08)

Authentication uses `WLT_API_KEY` (header `WLT-Api-Key`). Create the key with the scopes
tasks.create, operations.read, assets.create and assets.read, and set a spend limit on the
platform. All four tasks are wired up:

- `images2PosedRGBD` poses up to 64 frames and returns depth.
- `atlasGenerate` (optional, `--generate-views N`) synthesises views between the poses.
- `posedImages2Splats` produces the splat, as a draft (500 credits, at most 32 frames) or
  refined (5000 credits).
- `splats2Mesh` produces the mesh and box colliders.

```
python main.py atlas health                       # no key, no cost
python main.py atlas plan --group <G> [--splat-mode draft|refined] [--generate-views N]
python main.py atlas run --plan <id>              # dry run: prints the cost estimate only
python main.py atlas run --plan <id> --approve    # submits paid steps
python main.py atlas resume --plan <id> --approve
python main.py atlas status --plan <id>
```

Cost controls:

- Prices come from `config/atlas.json`. Unknown prices (null) refuse the run unless you pass
  `--allow-unknown-cost`.
- Per-plan and monthly USD caps apply, tracked in `data/processed/atlas/ledger.json`.
- Each step has a deterministic idempotency key, so a retry never pays twice.
- HTTP 402 (no credits, or spend limit reached) is never retried.

Caching: uploads are deduplicated by SHA-256, downloads are cached in
`data/processed/atlas/downloads/`, and step state is saved so `resume` continues where it
stopped.

Outputs:

- The splat goes to `frontend/public/campus/splats/<G>/`.
- The mesh goes to `data/reconstructions/<G>/atlas_mesh.glb`.
- Every result is registered in `data/processed/enhancement_assets.json` with
  `placedInCampus: false`.
- Placement still goes through `align` with control points, so OSM and the DEM stay the
  geographic ground truth.

Atlas takes undistorted pinhole images only. Wide-angle footage such as TMsyf4WBJ9Q must go
through COLMAP `image_undistorter` first.

## Known limitations

- 212 of 216 building heights are defaults by building type (OSM has heights for only 4);
  footprints are measured, heights mostly are not. Add cited values to `building_overrides.json`.
- No OSM `roof:shape` tags in the area, so all roofs are flat (estimated). Gabled/hipped/pyramidal
  roofs are generated automatically when tags or overrides appear.
- Terrain is a 30 m *surface* model: canopy raises wooded slopes by several metres and small
  terraces/stairs are not resolved. Stair rises come from this DEM unless `step_count` is tagged.
- Procedural tree positions inside wooded polygons are estimates; species are unknown.
- Facades are uniform colours; no imagery is used for textures.
