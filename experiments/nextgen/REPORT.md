# Step 15A: photogrammetry and photo-textured assets (benchmark zone)

Zone: Hamlin Hall (BSC-021), Washburn Hall (BSC-018), the passage between them, entrance stairs, café terrace and about 30 m around (campus local x 140–245, z 30–135). Everything is in `experiments/nextgen/`, plus browser-ready assets in `frontend/public/campus/nextgen/`. The default environment, Atlas and Brush assets, footage and calibrated datasets are unchanged.

## Result in one paragraph

The best method is **C, the hybrid**. It keeps the GIS architecture and terrain exactly as they are (footprints, heights, passage width, stairs and colliders unchanged). The facades and ground are covered with real photographs, projected from 697 calibrated frames by a purpose-built, occlusion-aware GPU projector. Where stairs, curbs and terrace edges were filmed up close, it adds photogrammetric relief.

It is the only representation that holds up from every test camera, including reverse views from the court, views 8 m off the walking path and the far faces of Washburn. On those cameras Atlas and both Brush models smear into streaks, and the raw photogrammetry falls apart. On the filmed path itself, Brush still looks more natural, because it keeps trees, sky and distant background that a surface model cannot.

My recommendation is the hybrid as the base world geometry and texture, with Brush kept as an optional on-path layer.

Sheets (identical cameras, 1280×720 each):
- `eval/sheet_1_passage.jpg`: on the walking path and close-ups.
- `eval/sheet_2_offpath.jpg`: reverse, off-path, court end, far facade.
- `eval/sheet_3_ground.jpg`: ground level, stairs close-up, terrace, oblique corner.

Columns: A current architecture | B original Atlas | C local Brush | D multi-view Brush | E photogrammetry (method A v2) | E hybrid (method C).

## Methods tested

| Method | What | Verdict |
|---|---|---|
| A v1 | OpenMVS dense → mesh → texture, pilot frames only | Very photographic exactly where filmed. Sky baked into a "ceiling", orange holes, and geometry breaks off-path. |
| A v2 | Same with sky/people masks and all 697 frames (spring + summer + winter) | Fewer holes and sky blobs. Still shreds outside the walking corridor (v04, v07, v14). Not usable as world geometry. |
| B v1 | OpenMVS TextureMesh view selection onto the GIS meshes | Complete geometry but a patchwork of seasons and exposures, baked people and trees, holes. Rejected. |
| **B v2** | Own projector (`scripts/project.py`): per-texel visibility against all modelled campus geometry, sky/person/vehicle masks, spring-first season weights, per-frame exposure and white-balance gains (least squares), two-pass photo-consistency rejection of occluders (trees, people, glare), resolution-weighted blending | Coherent photographic facades from every direction. Unobserved areas keep the original model material (tone-matched) and are flagged inferred. |
| **C hybrid** | B v2 buildings + B v2 terrain + photogrammetric ground detail (A v2 mesh, only within 12 m of a camera, ≤2.5 m above terrain, outside building footprints, unobserved faces removed) | Best overall. Adds real step and curb relief. Minor noisy patches on the ground detail layer. |
| Brush for appearance | Considered: project Brush renders as texture source instead of frames | Not done. Brush renders are a re-synthesis of the same frames and are softer than the frames themselves (see C/D vs E on the close-ups), so they add floaters and blur without adding information. |

## Detail preserved

- Texture density: 51 texels/m (Hamlin) and 62 texels/m (Washburn) in the 8k masters, i.e. 1.6–2 cm per texel. Ground detail: 170 texels/m.
- The source frames are about 1348×731 px, so on most surfaces the frames, not the atlas, limit the detail.
- Real stone coursing, weathering, ivy, doors, ironwork, graffiti and stains come straight from the footage. No generic stone texture is used anywhere in observed areas.
- PBR maps (`scripts/pbr.py`):
  - delit albedo: low-frequency illumination divided out, strength 0.6. This reduces cast shadows but does not remove them.
  - normal map from photographic micro-relief: approximate, lighting-dependent.
  - roughness/AO.
- Nothing is invented. Inferred texels are the existing architecture material.

## Physical accuracy and alignment

- Building and terrain geometry is identical to the GIS model. Positions match the campus.json assets, so existing colliders apply unchanged.
- Residuals of the dense photogrammetric surface against the model (`eval/residuals.json`):
  - Washburn facades: median 0.12 m, p90 0.53 m.
  - Hamlin facades: median 0.19 m, p90 0.44 m.
  - In both cases the photo surface sits about 9–10 cm outside the model walls (relief, sills, rustication).
  - Ground: median 7 cm above the GIS terrain (p10 −0.10 m, p90 0.77 m; the p90 is stairs, low walls and café furniture).
- The projector tolerates 15 cm + 2 % of depth, which absorbs these residuals.

## Coverage: observed vs inferred (`eval/coverage_by_side.json`)

| Surface | Observed area share |
|---|---|
| Washburn south (passage) / west | 59 % / 56 % |
| Washburn north / east | 2 % / 11 % |
| Hamlin north (passage) / west | 53 % / 59 % |
| Hamlin east / south | 3 % / 16 % |
| Roofs | 2–4 % (not visible from ground level) |
| Ground within the zone | 17 % (mostly the passage, stairs and court) |

## Expanding coverage

- **Summer lawn model (kmAyQmmXuNQ, 542 frames).** Automatic registration to the GIS footprints is ambiguous: the best three poses score within 0.3 % of each other. The most plausible candidate is near (156, 63), but I have not verified it. It needs 4+ manual control points (building corners visible in both the video and GIS), or a short bridging walk that links the lawn to the passage.
- **The four existing videos** were already used (all 697 registered frames). They do not show the sides listed below.
- **Missing viewpoints (shortest useful recording)** is one walk of about 6–8 minutes:
  1. Start in the passage, so the new clip registers to the existing model.
  2. Walk out at the court end and turn along **Hamlin's east face**, about 8–12 m from the wall.
  3. Go around to **Hamlin's south face**.
  4. Come back past the passage's lawn end to **Washburn's north face**, then its **east face**.
  5. Finish back in the passage.

  Recording settings: phone at chest height, landscape, 1080p or 4K at 30 fps, slow steady walk (about 1 m/s), camera aimed at the wall with a slight tilt up. Overcast light is ideal.

  Roofs need an elevated view (a window or terrace on a neighbouring building). Without that they remain inferred.

## RealityScan (optional, not installed)

RealityScan is free for individuals and companies under USD 1M revenue, but it needs your Epic account and EULA acceptance. Steps:
1. Open the Epic Games Launcher, which is already on this PC.
2. Go to Unreal Engine → RealityScan, then Install. About 5 GB; C: has 87 GB free.
3. Sign in with your Epic account and accept the EULA.

After that I can feed it the 697 undistorted frames and masks (`work/mv_dense/images`, `masks`) and compare its mesh with method A. Given that the bottleneck is coverage and frame resolution, not the reconstruction tool, I expect a cleaner mesh on the filmed corridor but not a different verdict.

## Browser-ready assets (`frontend/public/campus/nextgen/`, 36 MB runtime)

- `BSC-021_photo.glb`, `BSC-018_photo.glb`, `ground_photo.glb`, `groundpg_photo.glb`:
  - 4k JPEG baseColor plus normal and occlusion/roughness maps.
  - Vertices relative to the asset position, so they can replace `arch-BSC-0xx` in place.
- `*_lod1.glb`: 2k textures.
- `coverage/*`: observed/inferred maps and stats.
- `manifest.json`: position, replaced asset ids, collider references, polygon offsets, coverage, provenance and licences, alignment residuals.
- 8k masters are in `experiments/nextgen/masters/`.

BaseColor contains the filmed lighting. It looks right rendered unlit or emissive; under scene lights it comes out darker (see `eval/peek_lit.jpg`). For a fully lit look, export with `--tex albedo_delit.png`.

## Limitations

- About 70 % of building surface area was never filmed and keeps the model material.
- Some ground-level occluders remain baked into the textures: a person in the Hamlin doorway close-up, and benches and bins projected onto the paving. These are occluders that were in many frames, so photo-consistency could not reject them.
- The ground texture streaks where it was only seen at grazing angles.
- The photogrammetric ground detail layer has small noisy patches.
- Mesh LODs are texture-only; the meshes are already small (87k–193k faces).

## Reproduce

All scripts are in `scripts/` and run with `tools/venv311/Scripts/python.exe`. The comparison renderer runs with `pipeline/.venv`.

```
project.py BSC-021|BSC-018|ground|groundpg --res 8192 --pw 4
pbr.py GROUP
hybrid_ground.py methodA/mv/a2_mesh.ply   (before groundpg)
export_glb.py GROUP OUT.glb --max 4096 --pbr [--drop-inferred]
compare_ng.py render LABEL... ; compare_ng.py sheet OUT.jpg L1,L2 --cams=...
residuals.py ; coverage_report.py
```

Runtimes on the RTX 4080 laptop GPU: projection 5–7 min per building at 8k; OpenMVS densify of 697 frames 40 min (CPU).
