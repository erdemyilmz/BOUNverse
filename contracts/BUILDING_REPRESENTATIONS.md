# Building representations and developer inspection

The normal Hamlin–Washburn representation is now **architecture**. Until complete
standalone models are available and validated, it shows the existing clean building
cores. It does not automatically activate the photographic reconstruction based on
a 220 m radius. Explicit Gaussian comparison still uses the established viewing
corridor, spatial containment, outlier filtering and smooth regional transitions.

Albert Long, Anderson and Gates already use Claude's `arch-BSC-057`, `arch-BSC-050`
and `arch-BSC-023` assets through the published campus manifest. Their positions,
materials, meshes and separate collider files are left unchanged.

## Optional backwards-compatible export

Publish future standalone models as ordinary `assets[]` entries, with exact existing
campus-frame transforms and separate `colliderUrl` files. Then add an optional
`representations` field to campus.json or its `topographyUrl` bundle:

```json
{
  "representations": [{
    "id": "hamlin-washburn",
    "splatAssetId": "recon-seg_TMsyf4WBJ9Q_385-500s",
    "assetIds": ["YOUR_HAMLIN_ASSET_ID", "YOUR_WASHBURN_ASSET_ID"],
    "validated": false,
    "hybridValidated": false
  }]
}
```

IDs above are placeholders except the existing reconstruction ID. Keep its manifest
entry and original reconstruction files so comparison and clean fallback remain
available. `validated:true` is a deliberate export decision after checking location,
scale, ground/entrance alignment, collision clearances and completeness. Presence of
a URL is not validation. All group assets must finish loading before they replace
the clean fallback. Missing or partial groups retain that fallback.

Modes:

- **architecture**: complete validated standalone meshes; otherwise clean cores.
- **splat**: original Gaussian reconstruction within its existing valid region,
  with complementary fading of the architectural alternative.
- **hybrid**: requires both `validated` and `hybridValidated`; regional clipping
  keeps architectural surfaces outside the reconstruction volumes, with Gaussian
  detail inside. Validate all include/exclude volumes and facade alignment before
  enabling. This remains disabled for the current pending Hamlin/Washburn models.
- **mesh**: legacy captured textured mesh for developer comparison, contained to
  the valid viewing region. It is never the normal fallback.

Visual switches do not create, remove or exchange physics colliders. Current
pedestrian support ramps, terrain and building colliders remain independent.
Existing asset streaming distances govern loading only, not representation priority.

## Developer tools

Open the development server at `http://127.0.0.1:5173/?dev=1`, then Settings.
Developer controls are hidden on the normal URL and unavailable in production.

- Collision overlay: actual walking, building, stair, wall and boundary shapes,
  expected ground probes and player contact normals. F8 is a shortcut while walking.
- Wireframe: runtime flags on mesh materials, restored on exit; Spark stays native.
- Fly: WASD/mouse, Space up, C down, Shift faster. Leaving fly restores the last
  walking pose rather than dropping the player inside a building or beyond the world.
- Registered building destinations: named entries from the published building list;
  visits use a nearby mapped exterior pedestrian path, sampled against active support
  heights. A destination without a verified playable exterior path is refused.
- Coordinates: local X/Z, foot height and elevation relative to the dataset origin.
- Representation selection, the passage visit and held-camera comparison.

These are explicit inspection actions. Normal exploration retains continuous walking,
terrain/water guards and independent collision geometry.

See `qa_review/iteration_07/` for actual movement traces, matched screenshots and
developer tests. Representation tests using current Albert/Anderson assets as a
synthetic group exercise switching and shader compilation only; they do not certify
the pending Hamlin/Washburn models or their alignment.
