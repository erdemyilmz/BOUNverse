# Pedestrian infrastructure, optional campus v1 extension

All positions use the existing campus frame: metres, X east, Z south, Y up,
relative to `origin.elevation`. GeoJSON longitude/latitude must first be transformed
into this frame. Existing campus v1 manifests remain valid.

Frontend-owned integration lives in `frontend/public/infrastructure/topography.json`;
it does not alter the published campus or reconstruction assets. Its terrain SHA-256,
origin and terrain URL must match the source export. A mismatch disables its support
meshes. The campus boundary remains enforced. Inspect `getState().infrastructure`.

From the project root regenerate the adapter after a source export with
`pipeline/.venv/Scripts/python.exe -X utf8 frontend/scripts/import-topography.py`.
This uses existing pipeline Python dependencies (including Shapely), reads current
datasets and writes only `frontend/public/infrastructure/topography.json`.
`--archive` is reserved for reproducing iteration 07's frozen QA inputs.

Future exporters may publish these optional root fields directly in campus.json,
or supply `topographyUrl`, relative to `/campus/`, containing these fields:

```json
{
  "areas": [{
    "id": "verified-terrace", "kind": "terrace",
    "polygon": [[0,0],[8,0],[8,6],[0,6]],
    "holes": [[[2,2],[3,2],[3,3],[2,3]]],
    "levelY": 2, "material": "stone", "collision": true,
    "status": "surveyed", "source": "survey reference"
  }],
  "connections": [{
    "id": "verified-stairs", "kind": "staircase", "width": 2.4,
    "points": [[4,0,-10],[4,1,-6],[4,1,-4],[4,2,0]],
    "landings": [[4,6]], "stepCount": 12,
    "collisionMode": "ramp", "material": "concrete"
  }],
  "structures": [{
    "id": "verified-wall", "kind": "retaining_wall",
    "line": [[0,-1,0],[8,-1,0]],
    "topLine": [[0,2,0],[8,2,0]], "thickness": 0.35,
    "material": "stone", "collision": true, "openings": [[3,5]]
  }],
  "playableBoundary": {"polygon": [[-20,-20],[20,-20],[20,20],[-20,20]]}
}
```

Numbers above are illustrative, not campus measurements. The authoritative schema
is `campus.schema.json`; frontend types are in `frontend/src/types.ts`.

## Surface areas

`kind`: `court`, `terrace`, `courtyard`, `plaza`, `surface`. Polygon and optional
holes contain `[x,z]` points. `levelY` creates a level constructed surface; omit it
to sample the supplied terrain. Material: `grass`, `stone`, `cobblestone`, `asphalt`,
`concrete`, `court`. Court markings support `basketball`, `tennis`, `multisport`.
Markings fit inside the supplied polygon; no hoops, species, fences or dimensions
are inferred from a photograph. Collision defaults on; `collision:false` is visual
only. Runtime terrain triangles fully beneath replacement floors are omitted from
both visual and physics copies. Original GLBs are unchanged.

## Connections, steps and landings

`kind`: `walkway`, `ramp`, `staircase`. Supply a continuous `[x,y,z]` profile and
measured width. Landings are `[start,end]` intervals in horizontal metres along
that profile; the runtime inserts a level segment at its midpoint elevation.
Provide explicit landing endpoint heights in the profile for surveyed exports.
`stepCount` or `riserM` controls newly generated visible treads. Smooth invisible
collision ramps are the default for stairs. `collisionMode:"steps"` uses individual
tread colliders instead. `visible:false` retains support without adding pavement.

`assetId` reuses an existing stair visual and replaces its collision with the
independent ramp. Legacy stair GLBs are generated with a linear endpoint height
profile; their runtime support uses that same profile. For new detailed surveyed
staircases use the explicit profile without `assetId`, or publish a separate
verified connection alongside the visual asset. Source meshes are never rewritten.

Higher `priority` support wins at crossings. Defaults: walkway/ramp 20, staircase
50, court 80; the conservative recorded photographic route uses 100. This avoids
stacked colliders at the passage stairs. Provide accurate heights at connections;
the 25 cm end overlaps are a seam tolerance, not a substitute for a correct survey.
`waterCrossing:true` is reserved for verified bridges, never ordinary paths.

Legacy paths can optionally carry `collisionMode`, `stepCount`, `riserM`,
`landings`, `elevationStatus`; ordinary old paths keep their existing behavior.

## Structures and boundaries

`kind`: `retaining_wall`, `wall`, `fence`, `railing`. Supply the base `line` and
either positive `height` or corresponding `topLine`. `thickness` is physical
thickness; walls are closed prisms. `openings` are intervals in horizontal metres
along the line. They must describe actual gates/entrances. `collision:false`
creates a visual only. Connections may include the same structure objects in
`railings`. Fences/rails use lightweight metal geometry, not invented source assets.

The playable boundary supports polygon holes. Physical perimeter barriers and a
movement guard stop exit without teleportation during normal movement. Named sea
surfaces do not receive ground colliders; the terrain sampler distinguishes land
from underwater terrain. Recovery respawn remains for invalid initial positions.

## Developer collision inspection

Run the development server with `?dev=1`, then press **F8** (or call
`window.bounverse.setCollisionDebug(true)`). Green: actual walkable colliders;
red: buildings; blue: staircase ramps; orange: walls; yellow: navigation boundary
and actual player contacts/normals; magenta: a sampled expected support point with
no nearby physical ground. The overlay is unavailable in production builds.
Missing-ground probes cover supplied pedestrian connections/areas, not every pixel
of a photographic reconstruction. A zero count does not certify unmapped routes.

## Evidence and ownership

The adapter uses existing mapped paths, the supplied court level and a conservative
1.8 m envelope around the actual Atlas camera walk. It does not make every
photographic surface accessible. Unknown retaining wall heights, fence lines,
landings and unresolved grades remain deferred. See `TOPOGRAPHY_HANDOFF.md` and
`qa_review/iteration_07/REPORT.md` for tested routes and remaining survey needs.
