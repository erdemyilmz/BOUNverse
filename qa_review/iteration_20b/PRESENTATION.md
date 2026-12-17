# Anderson Hall · camera, materials and physical scale

[Interactive comparison gallery](index.html) · [Current camera ledger](finish.json) · [Prior publication](legacy.json) · [Camera fit](../../experiments/nextgen/work/v20/night_pose.json) · [20A report](../../experiments/nextgen/REPORT20.md)

## The lens and the hill

The front wall is about 84 m away at the owner's fitted position. The centre of the photograph looks slightly upward. The hall occupies nearly the full width of that portrait. A player at the same XZ with the normal widescreen lens sees a broad lawn with Anderson occupying roughly one quarter of the screen width. That difference follows the projection. Changing building scale or reducing the global FOV would compromise the rest of campus.

| Quantity | Ordinary pedestrian | Owner comparison |
|---|---:|---:|
| X, Z in campus metres | 135.4705, 60.5692 | 135.4705, 60.5692 |
| Camera Y in the held test | −12.4133 | −12.4500 |
| Vertical FOV | 62° | 41.4153° |
| Horizontal FOV | 93.7772° at 16:9 | 31.7101° at 3024:4025 |
| Pitch, Three.js yaw | 3.9386°, 81.3691° | 3.9386°, 81.3691° |

The 0.90 m capsule centre offset plus 0.72 m camera offset gives a nominal eye height of 1.62 m. Terrain sampling, the character controller clearance and interpolation can change the effective eye position slightly. The held default view uses a downward walkable ray. The matched view uses the publisher's solved absolute Y. Horizontal FOV is twice the arctangent of the aspect times the tangent of half the vertical FOV. The owner image uses a fitted 5323.77 px focal length. Pole, eave and stair evidence constrain the pose but do not supply lens metadata. The app uses a rectilinear lens with zero roll. The 1200 × 1597 capture approximates the portrait aspect. Small changes at the wide edges are expected.

A simple [lit edge measurement](optics.json) sampled the row 26% down each evening image. The first to last warm pixels span 89.58% of the owner reference, 86.25% on the old model and 88.92% on the new model. The first lit pixel at the image centre moved from 22.60% to 25.23% of frame height, compared with 25.42% in the photograph. These are lighting-sensitive framing diagnostics. The change in grade and lamp intensity also affects a brightness threshold. They cannot validate a floor plan or infer a survey dimension.

Use [the evening viewpoint](http://127.0.0.1:5173/?production=night&dev=1&view=anderson) or [daylight](http://127.0.0.1:5173/?production=1&dev=1&view=anderson). The viewpoint initially holds the camera. Developer controls include a repeatable Anderson pose, numeric eye height, vertical FOV and calculated horizontal FOV. Release camera hold to resume walking. Set 62° and 1.62 m for the default lens and height. For the photo framing use a portrait viewport. The ordinary [gameplay link](http://127.0.0.1:5173/?production=1) retains normal spawning and perspective.

The smaller daytime photo the owner supplied has no solved pose. Its gallery pairing uses a closer estimated XZ of 95,55 with 56° vertical FOV. The separate day16 capture follows the 2016 reference orientation and FOV at gameplay eye height. It is a different photograph. None of the reference photographs is used as a texture.

## Architectural review

- The two published Anderson levels use the same world bounds, approximately 29.08 × 25.68 × 45.87 m along X, Y and Z. The old bounds were 28.31 × 31.40 × 45.02 m. Bounds include the below-grade skirt, chimneys and roof features. They are unsuitable as a direct measure of occupied building height. The owner's solved cornice elevation is about 19 m above the base at −9.896 m. The roundabout drops to roughly −13.1 m. The preserved stairs account for this climb.
- The two bays read as distinct curved gables with arched loggias. The red hipped roof, window surrounds, relief and irregular stone panels improve the silhouette and rhythm. The entrance level remains more exposed than in the photographs. The virtual central garden is sparse and the broad paved roundabout and bright retaining edge stand out. Crown and hedge placements in the terrace are visual estimates between flights. The current geometry lacks the full sequence of planted levels and central garden steps.
- [19A](architecture-19A.json) and [20A](architecture-20A.json) record master hashes, materials, triangle counts, transformations and per-LOD bindings. Both Anderson levels now use the BSC-050 stone, trim and roof bindings, with separate live detail, frame and glass materials. The production loader checks scene bounds and reports both LODs. The foreground landing selects LOD0, and the solved photo position selects LOD1. No camera-specific LOD override is used.
- The current Washburn world extents are 38.78 × 26.47 × 38.82 m. Its revised corner, roof and trim stand out across the square. The mesh has visual relief beyond the old footprint. In the [contact tests](walls.json), the camera stopped in front of the two Anderson entrances. At the stopped XZ, three horizontal [mesh ray probes](relief.json) per entrance hit glass about 0.256 m ahead. The Washburn west approach stopped 0.36–0.50 m from trim and stone. No building collision shape was changed. The Washburn approach does not certify every side of the eastern tower or every projecting jamb.
- Older Hamlin and Washburn photo-stone used white material factors, leaving the photographed albedo and cool sky contribution dominant in shade. The earlier passage test found almost no improvement from changing glass strength or a reflection probe. A restrained warm adjustment now scales indirect diffuse for those legacy masonry names only in Production daylight. Direct sun, global exposure, leaf color, the new 20A stone, reference and baked lighting retain their calibration. The new sunlit trim can still look too pale. The shaded Hamlin approach needs a physically matched sky and albedo reference for a definitive correction.

## Evening experiment

Nine warm spots stand about seven metres out from the principal front, aimed up and inward. Short-range point lights illuminate the two flights and a sequence of path lights. The north lamp is cooler. The app lowers the sun and environment, uses a dark blue sky and retains subdued reflections. A window shader adds interior light in two localized bands, leaving most of the glass dark. The resulting warm façade and black vegetation match the broad light separation of the owner's photograph. The path is darker, the sky lacks cloud structure and the light pools are estimates. The local lights do not cast independent shadows. Switching modes can incur shader compilation, especially on first entry. The experiment is separate from the daytime indirect bakes.

## Capture limitations

Each comparison is from the running WebGL2 app. Fixed viewpoints use a held camera. The movement footage uses keyboard and mouse input. The original legacy, current and finish drivers requested an extra portrait Washburn frame that encoded white. All three are retained as failed evidence. The gallery instead uses the verified 1600 × 900 square frames from review and final with identical camera transforms and 62° FOV. Intermediate baked screens captured during streaming are not counted as settled bake audits. The final stationary audit checked pending work and exclusions separately.

