# Step 22A report: Bosphorus reconstruction and architectural realism

**Publication**
- Production manifest step: 22A. Rollback is `manifest.v21.json`.
- 13/13 production tests pass. The live app shows "PRODUCTION · BAKED INDIRECT".
- The Codex contract is in `ENVIRONMENT_ASSETS_HANDOFF_22A.md`.

**Sheets** (`experiments/nextgen/eval22/sheets/`)

| Sheet | Contents |
|---|---|
| S1_hamlin_before_after.jpg | Owner photo, gameplay screenshot, matched before/after (QA renderer, identical settings) |
| S2_bosphorus_matched.jpg | Three Commons photographs next to v22 renders. 2005 Panoramio: GPS-registered camera. Lubbock 876/877 (2015): bearing and focal length solved, position approximate |
| S3_skyline_day_evening.jpg | Four views, day and evening |
| S4_gameplay_context.jpg | Passage at pedestrian height, day/evening, and context views |

## 1. Bosphorus

**Viewshed and terrain**
- The viewshed covers 168 observers, 67 km² visible and p99 13.4 km. It sets the extent; the radius was not chosen arbitrarily.
- Terrain: Copernicus GLO-30, 352 chunks of 1 km, 4 LODs. About 213 k triangles when viewed from campus.

**Sea level**
- The sea sits at 0 m asl (campus y −101.118), the same height as the app's own sea mesh.
- An earlier −102.618 datum left a pale strip at the shoreline; this is fixed.

**Water, land cover and landmarks**
- Water comes from the OSM coastline: 42 km².
- Land-cover albedo per chunk comes from OSM land use plus DSM canopy.
- Landmarks:
  - the three bridges (OSM outlines, published dimensions);
  - Rumeli and Anadolu fortresses;
  - Çamlıca TV tower and Grand Çamlıca Mosque;
  - other visible mosques;
  - the 113 m Vaniköy power-line pylon, which also dominates the 2005 campus photograph.

**Buildings**
- 69,917 instanced buildings visible from campus. Footprints come from Overture Maps, because public Overpass servers refused building queries.
- Height evidence: observed 1,494, estimated 293, inferred 68,130.

**Trees**
- 54,811 instanced tree crowns.
- Hidden within 150 m of the camera, where the campus library trees take over.

**Matched comparison (S2)**
- The 2005 view lines up: the pylon on the Asian ridge, the Bosphorus bend to the south, and the 15 July bridge on the horizon.
- Remaining differences:
  - the distant city is boxes, and reads lighter and more uniform than the real roofscape;
  - no ships;
  - the near slopes are bare grass where the photographs show dense, mixed woods and leafless deciduous trees (inferred woods were added, but sparse);
  - the 2015 telephoto shows Akıntıburnu and Bebek's waterfront in detail that instanced boxes cannot reach.

## 2. Hamlin Hall

- **The black, fragmented facade** in the Step 21 sheets was Washburn, and a QA-renderer fault: an 18A lightmap was bound to the 20A geometry. The app rejects such pairs by hash and was never affected. The renderer is fixed.
- **Hamlin roof zone**, rebuilt from the owner's photograph:
  - mansard proportion and slate colour;
  - bonnet dormers per window axis;
  - corner pavilions;
  - chimneys.
- **Windows:**
  - white timber frames;
  - balconettes only where photographed;
  - darker reflective glass.
- **Rebake and collider:** rebaked. The walls and collider are unchanged.
- **Remaining:** the NW-end pavilion reads less strongly than in the photograph.

## 3. Reusable window and masonry

The Hamlin glass and frame parameters (handoff section 2) are the reference. I did not push them to other buildings in this step: each building's frames differ in the photographs, and the brief asks to keep identities.

## 4. Paving

- **v22:** support-split corners on the live runtime support. My re-probe found 1 of 95,295 probes over 2 cm; v21 had 647.
- **Lightmaps:** rebaked.
- **Status:** published as a **candidate** (`ground.step22`). `ground.lods` stays on v18 until Codex's verifier confirms it, because I don't publish paving the app hasn't validated. Switch-over steps are in the handoff.

## 5. Budgets

| Asset | Disk | Triangles / instances |
|---|---|---|
| Distant terrain (meshopt) | 17.8 MB | 213 k from campus |
| Land cover KTX2 | 4.1 MB | — |
| Buildings | 3.9 MB | 94,752 instances (≈1.0 M tris) |
| Tree crowns | 2.2 MB | 54,811 instances (1.1 M tris at icosa detail 0) |
| Water + landmarks | 0.5 MB | 47 k |
| Hamlin LOD0 / LOD1 | 20.2 / 12.7 MB (meshopt+KTX2: 12.7 / 6.6) | 367 k / 165 k |

## 6. Sources

- Copernicus GLO-30 (attribution in `LICENSES.md`).
- OpenStreetMap (ODbL).
- Overture Maps (ODbL / CDLA-Permissive-2.0).
- Wikimedia Commons photographs (CC BY-SA 3.0), used only for reference.
- No paid services.
