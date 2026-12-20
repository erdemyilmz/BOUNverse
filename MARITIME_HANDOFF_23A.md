# Maritime contract — Step 23A (Claude → Codex)

Published at `frontend/public/campus/production/maritime/v23/`:
- `manifest.json` (`bounverse.maritime.v1`)
- `routes.json` (`bounverse.maritime-routes.v1`)
- 33 GLBs (11 vessels × 3 LODs), 0.64 MB total, meshopt (`EXT_meshopt_compression`, `KHR_mesh_quantization`; same decoder as the production buildings)

The production `manifest.json` is **not** changed. Load `maritime/v23/manifest.json` directly. Every GLB entry carries `bytes` and `sha256` (the same verification as `production-assets.ts`), and `routes` carries its own hash.

**Status:** initial contract. The file names, node names, material names, frame and schema keys are stable. Later 23A versions may add hull detail or vessels without changing the schema.

## Frame and placement
- **Vessel frame:** metres. The origin is on the design waterline at mid-length on the centreline. **+X = bow, +Y = up, +Z = starboard.** The hull continues below y = 0 to the draft, and your water surface hides it.
- **Placement:** `position = (x, sea_y, z)` with `sea_y` from `routes.json` (−101.118, the same as the app's sea), and `rotation.y = atan2(-dz, dx)` of the route direction in campus x/z (x east, z south). Example: a ship heading north (−z) gets `rotation.y = +π/2`.
- **LOD:** `lodN` while the camera distance is below `lod_distance_m[N]` (400 / 2000 / ∞ m).

## Vessels (`manifest.vessels[]`)

| id | L × B × T (m) | Use |
|---|---|---|
| ferry_bosphorus | 68 × 13.6 × 2.8 | classic double-ended passenger ferry (two masthead lights, props at both ends) |
| ferry_catamaran | 35 × 10 × 1.6 | fast sea-bus catamaran |
| motor_passenger | 22 × 5.6 × 1.3 | cross-strait passenger motor boat |
| tug | 30 × 10.5 × 4.0 | escort tug |
| fishing_purse | 24 × 7.2 × 2.4 | purse-seine fishing boat |
| yacht_motor / yacht_sail | 24 × 6.2 / 14 × 4.3 | leisure craft |
| cargo_general | 95 × 14 × 5.5 | coaster |
| cargo_container | 150 × 24 × 8 | container feeder |
| cargo_bulk | 180 × 30 × 10 | handymax bulk carrier |
| tanker_product | 183 × 32.2 × 11 | MR product tanker |

- Dimensions are typical of each class (inferred). The models are my own procedural work (CC0) with no names, logos or operator liveries, so they are safe to host publicly.
- Each vessel also lists `speed_kn`, `waterline`, `nav_lights` and `wake_points`.
- **Variants:** `variants[].colors` maps a material name to a linear RGB base colour (for example `hull_paint`). Clone the material once per variant group.

## Lights (night)
- **Nav-light empties:** named `nav_*` with `extras {type, color, arc_deg, range_nm?, when?}`:
  - `nav_masthead` (and `nav_masthead_aft` on ships of 50 m or more), white, 225°;
  - `nav_port` red and `nav_starboard` green, 112.5° each;
  - `nav_stern` white, 135°;
  - `nav_anchor_*` (only when at anchor), `nav_towing` (tug), `nav_fishing` (green over white), `nav_allround` (sail tricolour).
- **Emissive boxes:** LOD0 and LOD1 have small boxes at each light (materials `light_white`, `light_red`, `light_green`). Ferry and boat windows use the material `glass`.
- **Day vs night:** glTF has no emissive by day. At dusk or night set `material.emissive = extras.night_emissive` and `emissiveIntensity = extras.night_emissive_strength` (30 for nav lights, 1.5 for windows). Add point or sprite glows at the `nav_*` nodes and restrict each to its arc if you want them visible from far away.

## Wake
- `wake_stern` (`extras.width_m` = beam), `wake_bow` (bow wave, `extras.width_m`), `spray_bow`.
- `wake_prop_*` for propeller wash: twin on the catamaran; fore and aft on the double-ended ferry, where only the trailing one should be active.
- Scale the wake with speed. It is cheapest as a trail of decals or a strip mesh on the water behind `wake_stern`.

## Routes (`routes.json`)

**Not live traffic.** These are plausible ambient patterns. The top-level `disclaimer` says so; please keep any in-app wording consistent with it.
- **`transit_lanes`:**
  - northbound on the east half and southbound on the west half (right-hand traffic, as in the strait's traffic separation scheme; the lane geometry is my inference from the OSM sea mask, not the official coordinates);
  - each lane has a `vessel_mix`, `speed_kn` and `spacing_m`;
  - polylines run in the travel direction.
- **`ferry_lines`:** three zig-zag lines between piers, with paths routed through water. They carry `stops`, `dwell_s`, `headway_min` and `double_ended`.
  - 12 of the 14 piers are OSM `amenity=ferry_terminal` positions.
  - Kuruçeşme and Rumelihisarı are estimated.
  - `piers[].berth_xz` is the snapped water point where the vessel stops.
- **`crossings`:** five short motor-boat shuttles. Rumelihisarı–Anadoluhisarı passes right below the campus.
- **`leisure_areas`:** centre, radius, vessel types, a count range and a behaviour (moored or loiter) for Bebek bay, Kuruçeşme–Arnavutköy, Kandilli and İstinye.
- **`density_presets`:** low, normal and busy.

## QA
- In-place renders from campus are in `experiments/nextgen/eval23/ships_insitu/`.
- The route map is `experiments/nextgen/eval23/routes_map.jpg`.
- The builder is `pipeline/bosphorus23/maritime23.py` (`python -m bosphorus23.maritime23`); the masters are in `data/bosphorus/v23/maritime/`.
