# Architectural reconstruction: Albert Long Hall, Anderson Hall, Gates Hall

Generated 2026-12-13. Code: `pipeline/architecture/` (`build.py`, `survey.py`). Specs: `pipeline/config/architecture/BSC-*.json`.
Rebuild: `python main.py architecture BSC-057,BSC-050,BSC-023`, then `python main.py run --stages export,validate`.

## Result

| Building | Registry / runtime id | Footage used | Method | Observed facades | Status |
|---|---|---|---|---|---|
| Albert Long Hall | BSC-057 / osm-way-162767850 | HWS0S5J4CrM 769 s (frontal, north-west facade) | hybrid | 3 photo planes (wing, clock tower, front gable) | in campus |
| Anderson Hall | BSC-050 / osm-way-162767852 | HWS0S5J4CrM 670 s (frontal, east facade) | hybrid | upper two storeys of the east facade and both bay parapets | in campus |
| Gates Hall | BSC-023 / osm-way-162852678 | none exists in the four videos | inferred | none | in campus, all inferred |

Each building replaces its generic box (`bldg-<id>` removed, `buildings[].render=false`) with an `arch-BSC-xxx` asset of type `building` plus a separate `colliderUrl`, using the existing contract. No Codex-owned file was changed. Hamlin–Washburn's GLB and collider are byte-identical to before (MD5 checked) and its splat folder is untouched.

Before/after screenshots: `data/architecture/albert_long_hall_before_after.jpg`, `anderson_hall_before_after.jpg`, `gates_hall_before_after.jpg` (single shots in `data/architecture/screens/`).

## Why not Gaussian splats or photogrammetry

Every clip of these buildings is taken from one side, 40–100 m away, with trees, shrubs and people in front. An Atlas splat or a COLMAP mesh would cover one facade and would include lawn, trees and sky, which is the Hamlin–Washburn problem again. One near-frontal frame per building, rectified onto exact geometry, gives a cleaner and correctly placed facade. Atlas was therefore not called (see Costs).

## Method (hybrid photo-textured architectural mesh)

1. **Plan**: the official university GIS footprint (Albert Long and Anderson) is split into massing blocks given in a facade-aligned (u, v) frame; blocks are clipped to the footprint, so the union equals it exactly.
2. **Heights**: measured in the frontal frame. The horizontal pixel scale comes from the official footprint width, and heights are read against it (uncertainty about ±1–1.5 m).
3. **Roofs**: hip, gable or pyramid per block, matched to the frame or the Commons photos; pitches that cannot be seen are inferred.
4. **Observed facades**: the frame is mapped onto each facade plane (affine per plane; the frames are near-orthographic).
   - Occluders are masked by hand from gridded crops. Thin ones (lamp post, people) are inpainted.
   - Trees and shrubs are replaced by a tiled patch of clean masonry from the same wall in the same frame.
   - Anderson's south end, hidden by a fir, is filled with the mirror image of the symmetric north end.
   - Albert Long's arched doorway is partly behind a tree. Its outline was read from the frame and redrawn.
   - Masks are saved as `*_occluders.png` beside each texture.
5. **Unseen facades**: an inferred texture in the observed style: coursed stone, light quoins, string courses, plus window rhythm and shape copied from the observed facade. The lower Anderson storeys put windows on the axes of the observed ones above.
6. **Relief geometry**: plinth, string courses and cornice. The foundation runs down to the lowest ground point plus 0.6 m, so the building never floats on the slope.
7. **Collider**: footprint prisms to the eaves plus the roof shells, in a separate GLB.

Every block, material, texture and extra carries a status (observed / estimated / inferred) and its source in the spec and in `data/architecture/<BSC>/metadata.json`. The per-face list there says which walls are photo (observed) and which are inferred.

## Albert Long Hall (BSC-057)

- **Footage**:
  - Identification: HWS0S5J4CrM 756–779 s, with 769 s frontal; kmAyQmmXuNQ 1340–1446 s (distant); TMsyf4WBJ9Q 395–399 s (backlit).
  - Checked against Commons "Albert Long Hall Cultural Center" and "Bogazici buildings 2" (reference only, not textures).
- **Footprint**: the official GIS polygon is now adopted at runtime. It is 552 m² against OSM's 684 m², IoU 0.79, centroid 0.81 m apart, and covers no path and no other building. This is set through `adopt_official_footprint_for` in `config/registry_integration.json`.
- **Massing**:
  - Gable wing with a front gable: eave 10.9 m, apex 14.7 m (estimated). The gable carries the big arched triple window from the frame.
  - Clock tower: cornice 13.1 m with a pyramid cap to 13.9 m (estimated); clock oculus from the frame.
  - North-east wing: eave 10.6 m with a hip roof (estimated).
  - Rear assembly hall, link, side bay and belvedere with chimneys: inferred, since none is visible in depth.
- **Observed**: the north-west wing (paired arched upper windows), the tower front and the gable front. Occluders replaced: 21%, 9% and 11% of those textures.
- **Inferred**: the south-east, south-west and north-east facades, the rear hall, the tower sides, the belvedere position and the roof pitches.

## Anderson Hall (BSC-050)

- **Footage**:
  - Identification: HWS0S5J4CrM 650–684 s, with 670 s frontal from the roundabout; TMsyf4WBJ9Q 377–384 s; kmAyQmmXuNQ 1166–1214 s.
  - Roof checked against Commons "Anderson Hall, Bogazici University - December 2016".
- **Footprint**: official GIS (adopted before this task), 719 m².
- **Massing**:
  - Four storeys, eave 19.4 m (estimated ±1.5 m).
  - Two bays with top-floor arched loggias and shaped parapets to 21.4 m; the parapet curve is approximated by a gable.
  - Red low hipped roof with 0.8 m eaves; the 25° pitch is inferred.
  - Rear annex: inferred.
- **Observed**: the upper two storeys of the east facade, including both loggias. About 9% of that texture was filled by mirroring.
- **Inferred**: the two lower storeys of the east facade (trees hide them in every frame), plus the north, south and west facades.

## Gates Hall (BSC-023)

- **No footage.** The building with a flag at HWS0S5J4CrM 760–763 s is the Rectorate (Van Millingen, BSC-053), not Gates: same height, rendered walls, arched wooden door and wall AC unit as its Commons photo. Gates in the official GIS photo is rough grey stone with large multi-pane windows. See `data/architecture/BSC-023/gates_identification_sheet.jpg`.
- **Footprint**: the runtime (OSM) footprint is kept. The official polygon (770 m², IoU 0.88) would cover 23.8 m of the mapped stair beside the building, and the integration rules refuse that.
- **Massing**: one block on an 8.4 m slope with the eave 16.5 m above the lowest ground (four storeys downhill, two uphill) and a hip roof. All of this is inferred.
- **Facade**: rough grey stone with large multi-pane windows, taken from the official photo as style only.

## Geographic alignment (`data/architecture/alignment_check.json`)

| | Albert Long | Anderson | Gates |
|---|---|---|---|
| Asset position vs footprint centroid | 0.000 m | 0.000 m | 0.000 m |
| Collider plan vs footprint IoU | 0.9999 | 1.0000 | 0.9999 |
| Facade vertices on the footprint edge | 87.8% (rest: tower and gable walls rising above lower roofs inside the footprint) | 100% | 100% |
| Model base vs lowest ground on the footprint | 0.02 m | 0.00 m | 0.03 m |
| Foundation below base | 2.4 m | 7.95 m | 8.9 m |

The coordinate frame, terrain and the other 230 buildings are unchanged. The only runtime footprint change is Albert Long's adoption of its official polygon. Validation passes with 0 errors and 0 warnings, all 14 tests pass, and registry ids and names are unchanged.

## Remaining inaccuracies

- Heights come from a single frame each and carry about ±1–1.5 m. Anderson's base is hidden, so its storey count is cross-checked against HW 650 s.
- Roof pitches, ridge heights and Albert Long's belvedere position are inferred.
- Facades not seen in any clip are inferred in the observed style. That covers Albert Long's south-east and south-west sides, three Anderson facades and all of Gates. They are plausible, but not the real window layout.
- Photo textures are from a snowy, overcast day, so they are lighter and cooler than the inferred textures on adjacent walls.
- Thin bare branches remain visible on parts of Albert Long's tower and Anderson's north end.
- Anderson's bay parapets are drawn as gables, not their real curved outline.
- Gates Hall is entirely inferred. If a clip or an openly licensed photo of it turns up, its facade can be added through the spec.

## Costs

| Item | Requests | Credits | USD |
|---|---|---|---|
| This task (all three buildings) | 0 Atlas, 0 other paid APIs | 0 | $0.00 |
| Project to date (Hamlin–Washburn plan, earlier task) | 3 Atlas operations | 500 estimated for the splats step | $0.50 estimated, plus pose and mesh steps with no published price |

Full log: `data/architecture/spending_log.json` (the earlier ledger is `data/processed/atlas/ledger.json`).

## Storage layout

- `data/architecture/<BSC>/frames/`: source frames, full resolution, named by video and second.
- `data/architecture/<BSC>/textures/`: cleaned rectified textures and occluder masks; `*_inferred.png` marks inferred ones.
- `data/architecture/<BSC>/runtime/`: the GLB and collider, which the build also copies to `frontend/public/campus/models/architecture/`.
- `data/architecture/<BSC>/metadata.json`: blocks, faces, statuses, sources, ground and files.
- `data/architecture/<BSC>/references.json`: sources, licences and timestamps.
- `data/architecture/_snapshots/before/`: `campus.json` and `metadata.json` before integration.
- No API outputs exist for this task, since nothing was generated by a paid or generative service.
