# Güney Meydan reconstruction (2026-12-14)

## Result
Güney Meydan now has 78 evidence-placed trees, shrubs and objects instead of empty lawns, plus reconstructed paving, the stepped seating below Anderson, the roundabout island, the basketball court surroundings and the café terrace along Hamlin. The five historic buildings received a material pass. Export validation passes (0 errors, 0 warnings). An in-game walkability check casts physics rays at 9,771 points on every route in and around the square and finds no obstruction added by this work.

Matched captures for 8 pedestrian viewpoints are in `data/guney_meydan/compare/`. Each sheet has three panels: before at the start of the task, before rendered with the current renderer, and after. Codex changed the lighting and lawn shading during the session, which made the lawns paler and hazier, so compare the middle and right panels. Material close-ups (`m1`–`m3`) compare the buildings before and after the material pass.

## Evidence and placement
- **Calibration.** The spring walk (TMsyf4WBJ9Q 385–500 s, 310 calibrated frames) was registered to the mapped footways by a 2D ICP fit. The median residual is 0.76 m.
- **Positioning methods.** Objects were positioned by two methods:
  - multi-view bearing intersection, recorded as *measured*;
  - single-view ground intersection of the trunk base or foot, recorded as *observed*, accurate to about ±1–3 m within 25 m.
- **Other sources.**
  - Uncalibrated frames from the snow and summer walks, and Commons photos (licences recorded in each item's `source`), are recorded as *estimated*, accurate to about ±5 m.
  - The far trees in front of the Rectorate are placed by bearing to the mapped lawn edge.
- **Status counts.** 5 measured, 45 observed, 9 bearing, 19 estimated.
- **Where it is recorded.** Every item, with its evidence frame, is in `data/guney_meydan/placements.json`. Final positions are in `placements_final.json`.
- **Route moves.** 28 items overlapped a walking route or a building footprint. Each was moved by 0.25 to 3 m and is logged in `route_check.json`, with the original position kept as `xz_evidence`.
- **Contents.**
  - Plants: 5 weeping trees, a row of stone pines, cedars, plane trees, cypresses, clipped box balls, privet hedges, junipers, and a spruce at Albert Long.
  - Furniture and fixtures: slat benches, green post bins, path lights, the blue-banner lamp, white globe lamps, the flagpole at the Rectorate, picnic tables at the head of the passage stairs, 5 café sets along Hamlin, and 2 containers and a floodlight by the court.

## Infrastructure
These are published in campus.json root under Codex's pedestrian contract. Codex's adapter content is copied in unchanged after its terrain binding is checked.
- Quad footways widened to 3.6 m (central axis) and 2.8 m as concrete surfaces. A 0.6 m granite-sett centre strip and cobble edge bands run along the central axis.
- Two cobblestone plazas: the central junction and the fan-cobble terrace at the head of the Hamlin–Washburn passage.
- The roundabout island with a white curb and painted ring.
- "Stepler": 8 stone-and-grass tiers between the two Anderson stairs, with a hedge on top.
- A 4 m fence around the basketball court, 1 m outside the mapped court. The gate position is estimated.
- A railing on one side of the passage stairs. Three planned railings were dropped automatically because they would cross Codex's recorded passage route.

## Building materials
`pipeline/architecture/material_pass.py` changes materials only. It adds no windows, doors or ornaments and does not change geometry or alignment.
- Stone colour variation is taken from each building's own photo texture (k-means block colours), with rising damp at the base and faint streaks under the eaves.
- Roofs get tone variation and lichen/soot darkening towards the eaves.
- Window frames get per-frame tone variation.
- Glass is replaced with old-glass material: dark tint, low roughness and slight waviness.

Originals are kept in `data/architecture/material_pass/originals/`. Copying them back restores the previous look.

## Known limits
- Dodge, the Library/Rectorate and other non-priority buildings are still white placeholder boxes. They are the main remaining obstacle to instant recognition from some viewpoints.
- Tree species on Codex's EZ-Tree models are approximate: plane, cedar and pine map to its broadleaf, conifer and umbrella styles.
- One collision gap about 0.2 m wide remains where the central path meets the passage terrace, at (169.9, 66.4). It is smaller than the player capsule.
- Paid APIs were not used ($0). Image-to-3D was not worth it for objects the frames show only at low resolution.

## Rebuild
From `pipeline/`:
```
.venv/Scripts/python.exe -m guney.textures
.venv/Scripts/python.exe -m guney.build
.venv/Scripts/python.exe -m architecture.material_pass
.venv/Scripts/python.exe main.py run --stages export,validate
node pipeline/guney/qa/capture.mjs after     # run from the project root
```
