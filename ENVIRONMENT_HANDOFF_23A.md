# Step 23A: integration handoff for Codex (Bosphorus and Istanbul environment)

The vessels and routes are covered separately in `MARITIME_HANDOFF_23A.md`, published earlier. This document covers the
distant v23 environment and the campus material candidates.

**Nothing in `production/manifest.json` has changed.** v22 stays live until you switch, and switching back is one line.

## 1. Files

```
frontend/public/campus/production/distant/v23/
  environment23.json                 index (schema bounverse.distant.v2)
  buildings/buildings23.json         bounverse.distant-buildings.v2, chunks/b_<cx>_<cz>_lod<k>.glb
  tex/<sha256>.jpg                   shared facade / roof textures (referenced by relative URI from the chunks)
  bridges/bridges23.json             bounverse.bridges.v1, bridge_<id>_lod<k>.glb
  canopy/canopy23.json               bounverse.canopy.v1, c_<cx>_<cz>_lod<k>.glb
  vegetation/vegetation.json         22A layout, same loader; crowns_*.bin reshaped / recoloured
  waterfront/waterfront23.json       bounverse.waterfront.v1, w_<tx>_<tz>.glb
frontend/public/campus/production/maritime/v23/      (already published: manifest.json, routes.json)
frontend/public/campus/production/buildings/v23/     BSC-014 (Theodorus), BSC-050 (Anderson) candidates + campus23.json
```

`environment23.json` lists which v22 layers are reused (`reuse_from_v22`: terrain, landcover, water, landmarks, grid,
viewshed) and which v23 layers replace or add to them.

- **Frame:** campus-local metres, X east, Y up, Z south.
- **Positions:** absolute, with identity node transforms.
- **Sea:** y = −101.118.

## 2. Switching on, in order

1. **Manifest.** Add a `distant23` entry pointing to `production/distant/v23/environment23.json`. Keep `distant22`; it
   is the rollback.
2. **Buildings.** Stop drawing the v22 instanced box buildings (`buildings/*.bin`). For each chunk in
   `buildings23.json`, pick a LOD the same way as for terrain: the first k where the horizontal distance from the
   camera to the chunk centre is under `lod_distance_m[k]`. Some chunks have no LOD0 or LOD1, because the playable
   campus can never select them; take the next published LOD up.
   - Set `material.vertexColors = true`. COLOR_0 holds per-building wall and roof tints and is **linear**.
   - The GLBs need `MeshoptDecoder` on the GLTFLoader.
3. **Bridges.** Hide the landmarks `bridge_15july`, `bridge_fsm` and `bridge_yss` (listed in
   `environment23.json → landmarks.hide_when_v23`) and load `bridges23.json`.
   - LOD distance per bridge comes from its first tower (`evidence.tower_xz[0]`).
   - LOD0 includes a `LINES` primitive for hangers and stays (material `bridge_hanger`, alpha 0.45). Draw it with
     `LineBasicMaterial`, `transparent: true`, and fade it beyond about 3 km if it aliases.
4. **Canopy.** Load `canopy23.json` per chunk with the same LOD rule.
   - Use one material with vertex colours and `envMapIntensity` of about 0.35 (otherwise the sky reflection lightens it).
   - **Hide the canopy within about 120 m of the camera** (`min_view_distance_m`). Closer than that it reads as a slab;
     the campus's own trees and the crowns take over.
5. **Tree crowns.** Point the existing 22A crown loader at `distant/v23/vegetation/`. The layout and geometry name are
   unchanged.
6. **Waterfront.** Load every tile of `waterfront23.json` (one LOD, 0.17 MB in all) with vertex colours.
7. **Water.** Use colour `#14303d` (linear hex) and roughness 0.22 for **both** the distant sea and `terrain.glb`'s own
   `sea` mesh, or a seam shows at the campus rectangle (`environment23.json → water.look23`).
8. **Draw calls.** Merge by material, as explained in `PERFORMANCE_ASSETS_23A.md`. Unmerged, about 1,000 draw calls
   load at the campus.

## 3. Night

There is no emissive by day: every emissive factor in the GLBs is 0. At dusk and night:

| Asset | What to set |
|---|---|
| Building facades | Materials whose `userData` (glTF extras) has `night_emissive`: `emissive = night_emissive`, `emissiveIntensity = night_emissive_strength × 2.5`. The 2.5 scale is the value used for the night previews; use about 0.4 at sunset. `emissiveMap` is already the `*_night` window mask, so only some windows light up |
| Bridges, `bridge_lamp` / `bridge_aviation` materials | Same rule (`night_emissive`, `night_emissive_strength`) |
| Bridges, `night_lighting` metadata per bridge in `bridges23.json` | `cable_led` polylines along both main cables: the preview uses an additive line, colour (0.55, 0.75, 1.0) × 2.2. `tower_flood` is base and top points for vertical floodlight strips. `aviation` points are red obstacle lights; `road_lamps` are lamp heads. Colours and LED programmes are illustrative, not modelled |
| Haze | Darken the fog at night (the preview uses `#141c2c`); otherwise the distant terrain glows white at the horizon |
| Vessels | As in `MARITIME_HANDOFF_23A.md` (nav lights from the `nav_*` nodes) |

The night previews in `eval23/fin_v23_night` show what these settings give.

## 4. Campus material candidates (optional)

`production/buildings/v23/campus23.json` lists two replacement LOD pairs:

- **Theodorus Hall:** rubble texture replaced by coursed buff ashlar at a real course height of 0.40 m.
- **Anderson Hall:** clay roof tiles at real size.

Geometry, UV0 and UV2, COLOR_0, colliders and lightmaps are unchanged. To adopt them, swap the two `lods.*.url` values
of `arch-BSC-050` and `bldg-osm-way-162852683` in the manifest. Both files use `KHR_texture_transform`, which
GLTFLoader supports.

## 5. Rollback

| To undo | Do this |
|---|---|
| The distant environment | Point the manifest back at `distant22` (nothing in v22 was changed or removed) |
| The campus materials | Keep the v20 and v21 URLs (still in place) |
| The maritime set | Do not load `maritime/v23` |

## 6. Rights

Everything listed here is generated locally from OSM and Overture (ODbL), Copernicus GLO-30, CC0 scans and procedural
CC0 textures. All of it is safe to host publicly.

Hamlin, Washburn and Albert Long are **not** part of 23A and remain on the 22D rights hold.

## 7. Verification

The QA renderer (`frontend/public/campus/atlas_pilot/render.html`, `distant23()`) loads exactly the published files
(`render23.py … pub`) and serves as the reference implementation. Render parity against the uncompressed source is
38–48 dB.

Contact sheets are in `experiments/nextgen/eval23/sheets/`:

| Sheet | Content |
|---|---|
| `S_matched_photos.jpg` | Real photos vs v22 vs v23 |
| `S_day_before_after*.jpg` | 8 campus viewpoints, v22 vs v23 |
| `S_sunset_before_after.jpg`, `S_night_before_after.jpg` | v22 vs v23 at sunset and at night |
| `S_tod.jpg` | Day, sunset and night |
| `S_campus_materials.jpg` | Campus material corrections |
