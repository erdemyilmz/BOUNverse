# Proposed campus.json additions for terrain features (for Codex; not applied)

The current schema (v1) already carries everything needed for walking:
- the 1 m terrain detail is inside the terrain GLB;
- stairs are collidable GLB assets.

Nothing below is required for the current export. These are optional, backward-compatible fields that would let the engine show and use the semantic data now kept in `data/processed/topo_features.geojson`.

1. **`areas[]` (new optional array):** `{ id, kind: "court"|"terrace"|"plaza", polygon: [[x,z],...], levelY, status, source }`. The minimap and labels could show courts and plazas. `levelY` documents the walking level.

2. **`structures[]` (new optional array) for retaining walls and steep banks:** `{ id, kind: "retaining_wall"|"bank", line: [[x,y,z],...] or band: [[x,z],...], topY, bottomY, thickness, status }`. The pipeline could then emit wall meshes instead of steep terrain faces. With `status: "inferred"`, the engine could, for example, use a neutral material.

3. **Stairs on `paths[]` (optional fields):** `stepCount`, `riserM`, `landings: [[s0,s1],...]` (distance along the flight) and `elevationStatus: "measured"|"inferred"|"unknown"`. Today these are in the asset GLB and the GeoJSON only.

4. **Provenance on `terrain` (optional):** `terrain.provenanceUrl`, a small raster or GeoJSON with the provenance codes, so a debug overlay can show measured vs inferred ground.

5. **Asset types:** `assets[].type` is already a free string. If walls become models, `"retaining_wall"` would be a new value. The engine already treats unknown types as collidable meshes, so no schema change is needed for that.

No other contract change is needed.
