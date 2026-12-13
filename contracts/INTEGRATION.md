# Campus integration contract

The engine reads `/campus/campus.json` on startup and every 15 seconds with caching disabled. Claude owns `frontend/public/campus/`, `pipeline/`, and `data/`. Engine development never writes those directories. Publish the JSON last, preferably with an atomic file replacement, after all referenced assets are ready.

GLB fetches bypass the browser cache. Dependent textures and buffers receive a per-scene revision URL, so a new scene installation picks up replacements at the same file paths. Polling reinstalls a scene when the manifest contents change; for an asset-only rebuild with unchanged manifest contents, reload the browser. Files absent from the runtime manifest, including unaligned reconstruction outputs, are not automatically placed.

The normative contract is [campus.schema.json](campus.schema.json), JSON Schema draft 7. The runtime validates the complete document before changing the current world. Invalid or unavailable initial data selects `frontend/src/fixtures/demo.ts`. Invalid later updates preserve the current working world. A valid changed document replaces the world and resets the player to its spawn. The same data is not repeatedly reloaded. No API credentials are needed.

## Coordinates

- Units: meters. X east, Y up relative to `origin.elevation`, Z south. Three.js and Rapier use the same right-handed coordinates.
- `origin`: WGS84 latitude/longitude and absolute elevation in meters. The engine does not project geographic coordinates; the pipeline converts them to local meters.
- `spawn`: `{ "x": 0, "y": 0.1, "z": 35 }`, the player's **feet** just above the walkable surface. Capsule height is 1.7 m; eye height is approximately 1.62 m above feet.
- All other positions and path points: `[x, y, z]`. Footprints: `[[x, z], ...]`, at least three vertices, a simple non-self-intersecting polygon.
- Rotations: Euler XYZ radians. Scale: `[sx, sy, sz]`. Model transforms apply scale, rotation, then translation.
- URLs: relative to `/campus/`, for example `models/library.glb`. Absolute URLs, backslashes and `..` are rejected. Keep external textures and buffers beside GLTF files or embed them in GLB.

## Minimal valid file

```json
{
  "schemaVersion": 1,
  "origin": { "lat": 41.0839, "lon": 29.0507, "elevation": 100 },
  "spawn": { "x": 0, "y": 0.1, "z": 35 },
  "terrain": {},
  "buildings": [],
  "paths": [],
  "vegetation": [],
  "landmarks": [],
  "assets": []
}
```

An empty terrain renders a flat 600 × 600 m safety ground at Y=0. A minimal valid file intentionally replaces the synthetic fixture.

## Terrain

`terrain.modelUrl` references a GLB already expressed in shared campus coordinates. It stays loaded, including collision, throughout exploration. Missing terrain holds the player until loading fails, then supplies a flat safety surface at the spawn elevation while retrying every 30 seconds. This is a recovery surface, not reconstructed terrain.

`terrain.heightfield` is an optional elevation-data extension:

```json
{ "rows": 2, "columns": 2, "width": 100, "depth": 100, "heights": [0, 1, 0, 1] }
```

The grid is centered at X=0, Z=0. Values are row-major: X increases across columns, Z increases across rows (north to south). `heights.length` must equal `rows * columns`. Each dimension is 2–512 samples. Heights are local Y meters. Rendered triangles also provide collision. Invisible perimeter walls enclose this grid. Supply either a terrain GLB or a heightfield for a normal campus; both are supported but overlapping collision surfaces should be avoided. `terrain.textureUrl` optionally adds a color texture to a heightfield, mapped over its extent.

## Features

| Field        | Required entry fields                                | Rendering behavior                                                                                                                                                     |
| ------------ | ---------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `buildings`  | `id`, `name`, `footprint`, `height`                  | Polygon extrusions with mesh collision, procedural roof/windows. The lowest footprint terrain sample anchors the base.                                                 |
| `paths`      | `id`, `type`, `points`, `width`                      | Surface ribbons. With a heightfield, ribbons follow its elevation; otherwise supplied Y values are used. Paths are decorative; the terrain provides walking collision. |
| `vegetation` | `id`, `position`, `type`                             | `pine` gives conifers; other values give broadleaf trees. Trunks collide; foliage has three distance levels, disappearing beyond 190 m.                                |
| `landmarks`  | `id`, `name`, `position`                             | Nearest landmark within 70 m supplies the current-location label.                                                                                                      |
| `assets`     | `id`, `type`, `url`, `position`, `rotation`, `scale` | GLTF/GLB meshes with optional `colliderUrl`. Visible meshes provide collision when no collider is supplied or the collider is missing.                                 |

For individual building GLBs, omit `buildings[].modelUrl` and put the local model in `assets` with its transform. Set `render: false` on the corresponding footprint entry to retain its minimap outline while avoiding duplicate procedural geometry and collision. This optional extension defaults to true. Do not add the same visible model through both arrays.

`buildings[].modelUrl` is a convenience for **campus-space** geometry; its vertices must already contain the building's world placement. Its footprint remains available to the minimap, and no procedural building is drawn. Prefer this route for a prepositioned reconstruction, and `assets` for independently positioned local models. A failed building GLB leaves the footprint on the minimap and retries; it does not invent replacement architecture.

Assets load within 220 m and unload beyond 300 m (hysteresis). Their collision unloads with them. Terrain is persistent. Streaming currently has no hard concurrency limit; split large reconstructions into modest spatial chunks and use lightweight collider GLBs. A GLB whose origin is far from its geometry should use an asset position near the geometry, with model vertices local to that origin, to make streaming distances meaningful.

## Future renderers

`WorldRenderer` in `frontend/src/world.ts` defines `update(position, dt)` and `dispose()`. `CampusWorld` owns its scene group, mesh resources, streamed assets, and Rapier colliders. `NativeSplats` adds Spark rendering for the audited Hamlin–Washburn SPZ using a frontend-side registration descriptor; the runtime schema and pipeline-owned manifest are unchanged. Native visuals and the GLB comparison are mutually exclusive while the published separate collider GLB stays physical. See [GAUSSIAN_SPLATS.md](GAUSSIAN_SPLATS.md) for the exact transform and synchronization workflow. Compressed Draco/KTX assets are not configured. Terrain and colliders remain triangle meshes.

The synthetic fixture is a development test environment, not a geographic or architectural recreation of Boğaziçi University. Only pipeline-supplied data should represent the university.
