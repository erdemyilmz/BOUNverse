# Iteration 07 — pedestrian infrastructure, representations and inspection

Updated 2026-12-13. **36/36 continuous route traversals passed on the current campus export.**
The isolated infrastructure fixtures passed 18/18 checks.
The current passage collision overlay reports **0 missing supports out of 490 nearby probes**.

## What was already complete when work resumed

Optional campus v1 infrastructure fields and a frontend-owned adapter were in place:
six active polygon surfaces, 37 connection supports (28 stair proxies, eight mapped
walkways and the recorded photographic route), plus 79 boundary barriers. Earlier
tests had reproduced a reverse-direction passage blockage at an approximately
38 cm riser, then verified the smooth replacement support. A small priority seam
near [173.89,70.64] was found with the collision overlay and fixed by checking
terrain triangle edges and centres before removing source terrain beneath supports.
The updated Gates geometry already passed the baseline QA-03 route; the frontend
does not claim credit for Claude's geographic correction.

## Implemented behavior

- Polygon courts, terraces, courtyards and paved areas, including holes and
  terrain-draped or explicit level heights. The known basketball court uses the
  supplied estimated -17.22 m level and batched markings/materials.
- Separate smooth collision ramps under existing stair visuals; detailed generated
  steps and landing intervals for future explicit exports. Existing visible stair
  assets are retained, and redundant flat step ribbons are omitted.
- Continuous physical support under the verified camera walk and enabled mapped
  pedestrian paths. Higher-priority photographic support avoids stacked collision
  risers while the original terrain remains across uncovered seams.
- Solid retaining walls, walls, fences and railings, with physical thickness and
  exact opening intervals, when dimensions are supplied. Unknown dimensions are
  deferred rather than invented. Runtime filtering never rewrites original assets.
- Independent building/terrain/support collision throughout visual representation
  switches. Sea surfaces do not receive walking colliders. Polygon/water movement
  guards and perimeter barriers prevent normal exit; diagonal sliding cannot
  combine two safe axes into an unsafe move.
- Correct minimap backing size and equal X/Z scale. Tests measured 218×151,
  166×105 and 156×95 CSS/backing pixels at DPR 1; 312×190 backing at DPR 2 for
  156×95 CSS, preserving the same world scale in both axes.

## Architectural representation and developer tools

Albert Long, Anderson and Gates use Claude's published detailed architectural
assets and separate colliders. Their transforms and source files are unchanged.
Hamlin/Washburn standalone models were not present in the inspected export.
Normal mode now uses architectural geometry/clean cores; entering a distance
radius does not automatically select the photographic reconstruction.

The optional `representations` contract requires a complete loaded asset group
and explicit validation before replacing the clean fallback. Gaussian and legacy
captured mesh modes remain available for comparison. Hybrid requires separate
alignment validation and complementary regional visual clipping. A synthetic
registration fixture exercises all modes and shader compilation using existing
models; this is not validation of the pending Hamlin/Washburn models.

Open `/?dev=1` and Settings for collisions, wireframe, fly, registered-building
exterior destinations, coordinates/elevation and representation comparisons.
Space/C controls vertical fly movement; leaving fly restores the last walking
pose. The normal interface hides these tools. Developer browser checks:

- Normal interface hides developer tools; architecture is the default; no automatic SPZ activation.
- Settings toggles work; continuous W + Space flies; disabling fly safely restores walking position.
- Registered building destinations reach grounded, playable exterior paths for all three new architectural models.
- Validated complete-group fixture selects architectural visuals; all four modes preserve identical collision counts; hybrid shader compiles.

Developer screenshots: [settings](developer/developer-settings.png),
[Anderson](developer/anderson-architectural-model.png),
[Gates](developer/gates-architectural-model.png),
[Albert Long](developer/albert-long-architectural-model.png),
[normal passage fallback](developer/normal-passage-clean-fallback.png).

## Continuous movement evidence

Only each route's initial test pose is set directly. Every subsequent route sample
comes from actual W input and mouse steering; tight turns may stop to rotate.
There are no destination teleports, fly movement or jumps in these route runs.
Both directions are tested, with three Gates ascents and three descents.
Unexpected position jumps detected in the recorded traces: **0**.
Raw states and contact evidence: [current run](resumed-live-walks.json),
[all reconstructed-zone stair branches](zone-stairs-walks.json),
[earlier expanded run](final-live-walks.json), [original blocked route](before-walks.json).
Grounded snapshots are in [resumed-live/](resumed-live/) and [zone-stairs/](zone-stairs/).
The earlier expanded run exercised the Gaussian mode; the resumed run exercises
the new normal architectural/clean-fallback mode with the same independent physics.

| Route | Direction | Trial | Result | End distance |
|---|---|---|---|---|
| recorded-passage | forward | 1 | PASS | 0.16 m |
| recorded-passage | reverse | 1 | PASS | 0.40 m |
| osm-way-162767847 | forward | 1 | PASS | 0.17 m |
| osm-way-162767847 | reverse | 1 | PASS | 0.25 m |
| osm-way-162767847 | forward | 2 | PASS | 0.36 m |
| osm-way-162767847 | reverse | 2 | PASS | 0.33 m |
| osm-way-162767847 | forward | 3 | PASS | 0.07 m |
| osm-way-162767847 | reverse | 3 | PASS | 0.40 m |
| osm-way-162852665 | forward | 1 | PASS | 0.16 m |
| osm-way-162852665 | reverse | 1 | PASS | 0.16 m |
| osm-way-162852674 | forward | 1 | PASS | 0.25 m |
| osm-way-162852674 | reverse | 1 | PASS | 0.55 m |
| osm-way-162767832 | forward | 1 | PASS | 0.20 m |
| osm-way-162767832 | reverse | 1 | PASS | 0.33 m |
| osm-way-167449875 | forward | 1 | PASS | 0.15 m |
| osm-way-167449875 | reverse | 1 | PASS | 0.13 m |
| osm-way-744178319 | forward | 1 | PASS | 0.24 m |
| osm-way-744178319 | reverse | 1 | PASS | 0.17 m |
| osm-way-162852652 | forward | 1 | PASS | 0.52 m |
| osm-way-162852652 | reverse | 1 | PASS | 0.07 m |
| osm-way-162852667 | forward | 1 | PASS | 0.17 m |
| osm-way-162852667 | reverse | 1 | PASS | 0.11 m |
| osm-way-215083939 | forward | 1 | PASS | 0.15 m |
| osm-way-215083939 | reverse | 1 | PASS | 0.03 m |
| osm-way-710082947 | forward | 1 | PASS | 0.13 m |
| osm-way-710082947 | reverse | 1 | PASS | 0.22 m |
| osm-way-167447111 | forward | 1 | PASS | 0.30 m |
| osm-way-167447111 | reverse | 1 | PASS | 0.44 m |
| osm-way-162852654 | forward | 1 | PASS | 0.31 m |
| osm-way-162852654 | reverse | 1 | PASS | 0.09 m |
| osm-way-162852684 | forward | 1 | PASS | 0.40 m |
| osm-way-162852684 | reverse | 1 | PASS | 0.30 m |
| osm-way-167449858 | forward | 1 | PASS | 0.06 m |
| osm-way-167449858 | reverse | 1 | PASS | 0.36 m |
| osm-way-710082946 | forward | 1 | PASS | 0.54 m |
| osm-way-710082946 | reverse | 1 | PASS | 0.18 m |

The first perimeter driver overshot a tight waypoint and circled without a collision.
Corrected steering passed both ways on the frozen dataset and the current export.
One fence fixture initially began inside another building; its corrected exterior
approach passed. These harness failures remain documented, not counted as fixes.

## Collision and navigation QA

The isolated fixture repeatedly ascends/descends visible stairs with a landing and
an invisible ramp, and a separate ramp. It verifies retaining wall blocking,
an actual opening, building collision, fence blocking/gate clearance and world
boundary containment. [Fixture traces](fixtures-walks.json).
An intentionally removed stair collider produces magenta missing-ground probes;
the intact fixture reports zero. [Overlay](fixtures/collision-overlay.png),
[intentional missing support](fixtures/missing-ground-diagnostic.png).

The actual passage overlay initially found six diagnostic height-estimate false
positives and one genuine seam gap. The height interval check and source terrain
retention resolve them. [Passage overlay](diagnostics/passage-collision-overlay.png).
A continuous coastal approach stays inside the real campus boundary;
sampled Bosphorus locations are rejected. [Coastal boundary](diagnostics/coastal-boundary-collision.png),
[diagnostic states](diagnostics-walks.json).

## Matched screenshots and performance

Both screenshot phases replay the exact archived campus bytes and the camera poses
in `inputs/qa_views.json`; this isolates frontend changes from Claude's concurrent
exports. Current-export route/building screenshots are reported separately above.
QHD 2560×1440, DPR 1, Balanced preset, Chromium 160, RTX 4080 Laptop via ANGLE.
Gaussian comparison is explicitly selected for the paired captures. Measurements
use four seconds of requestAnimationFrame samples after four seconds of settling.
These are short local samples, not a universal benchmark; GPU timing varies.

| View | Before FPS | After FPS | After p95 frame ms |
|---|---:|---:|---:|
| 03-guney-meydan-native-ground.png | 68.4 | 77.5 | 19.5 |
| 05-anderson-hall-ground.png | 38.6 | 27.7 | 44.5 |
| 07-hamlin-washburn-native-ground.png | 120.2 | 102.5 | 13.9 |
| 11-staircase-lower-ground.png | 58.2 | 50.4 | 27.9 |
| court-terrace-oblique.png | 28.2 | 26.2 | 55.7 |
| court-terrace-above.png | 103.3 | 146.4 | 11.1 |

Initial grounded time: 5.73 s before,
6.61 s after. Court markings were consolidated into one
mesh to remove avoidable draw calls. The oblique court view remains expensive due
to the existing campus rendering load. Raw measurements: [before](before.json),
[after](after.json). [Matched screenshot gallery](index.html).

## Regression checks

Passed: 25 unit tests; TypeScript/Vite production build; existing Playwright smoke,
movement/streaming, live campus/fallback and native Gaussian comparison/failure tests.
The comparison tests now opt into developer settings and explicitly request SPZ
loading, reflecting the architectural default. They still verify unchanged collider
counts, original reconstruction hashes and missing-SPZ clean fallback. The current
native mesh/SPZ comparison is also archived in [gaussian/](gaussian/).

## Remaining source requirements, by severity

| Severity | Category | Remaining requirement |
|---|---|---|
| High | Geographic/elevation | Footways 746783188 and 746783190 contain unresolved steep grades. Export verified flights/landings or mark inaccessible; no invented ramps were added. |
| Medium | Geographic | Full café terrace accessible polygon and edge levels are not supplied; supported mapped approaches and recorded walk do not certify every photographic surface. |
| Medium | Geographic | Five wall lines lack heights; four level-change bands may be banks or walls. Fences/railings lack aligned dimensions/openings. Renderer support is tested, but uncertain campus structures are not fabricated. |
| Medium | Reconstruction | Pending Hamlin/Washburn standalone meshes need completeness and alignment validation before normal/hybrid activation. Existing SPZ still contains incomplete photographic detail and ground blending seams. |
| Medium | Elevation | Northern pitch levels and surveyed Anderson entrance/landing profiles remain uncertain. Current working routes use supplied estimates. |

No inaccessible roof, garden, drop or courtyard is made walkable merely because
it appears in the photograph. Precise export requests are in
[TOPOGRAPHY_HANDOFF.md](../../contracts/TOPOGRAPHY_HANDOFF.md).
This is a documented shared contract handoff, not a claim of direct dialogue with Claude.

## Ownership and reproduction

No campus.json, pipeline, geographic or Claude-owned asset was edited by this work.
Concurrent exports changed 6 baseline files; their list and
hashes are in [source-audit.json](source-audit.json). Original reconstruction SPZ,
GLB, collider and sampled ground are unchanged: **True**.
The re-exported terrain's vertex/face geometry matches the archived terrain:
**True**, despite a different file hash. The current
frontend-owned adapter is bound to the current terrain SHA-256.

Contracts: [pedestrian infrastructure](../../contracts/PEDESTRIAN_INFRASTRUCTURE.md),
[representations/developer tools](../../contracts/BUILDING_REPRESENTATIONS.md).
The adapter generator reads sources and writes only rendering-owned infrastructure.
No paid API or new reconstruction was requested.
