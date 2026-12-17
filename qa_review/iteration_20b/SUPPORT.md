# Step 20B · Physical support and paving

[Photo evidence from 19A](../../experiments/nextgen/eval19/final_b.jpg) · [Original discontinuity inventory](../../experiments/nextgen/work/v19/square_steps.json) · [Updated grades](../../frontend/src/square-grade.ts) · [Publisher reference](support20.json) · [Every edited vertex](final-colliders.json)

## Evidence and scope

The reference shows continuous cobbles at r06. At the west approach it also shows a real change of elevation, steps and a retained edge. The 19A inventory describes a network of short faces within a bounding box. Its 360.5 m aggregate length is not a single step running straight across the square. The app layered corridor meshes with different priorities and vertical offsets on top of terrain-following areas. The exported paving followed these functions. A discontinuity between two owners became a visible curb. The opening at the upper rail was a separate defect addressed in 19B.

The runtime uses the embedded campus topography bound to terrain f04abf23. The [standalone fallback](snapshot/topography.json) has a different terrain binding. It has been preserved as historical evidence and did not drive the repair. The renderer adjusts Y before Rapier builds the walkable triangle meshes. Geographic coordinates, priority, floor outlines, triangle selection, original terrain, retaining walls, railings, court, real stairs and independent ramps are preserved. The same adjusted height functions feed visual support queries. The runtime seam at 169.9,66.4 continues to derive its four corners from loaded colliders. The original source files remain intact in the publisher tree.

The core grade follows the sampled terrain with a 15 mm support offset. A second 15 mm lift belongs to the visual paving contract. The first transition fades into the unedited floors at the review boundary. A separate transition at the lower landing stops before the middle of the staircase. A local blend toward the original ramp heights is clamped so a ramp does not pull the adjacent slope onto the treads. These are engineering estimates of a continuous walking surface. No survey establishes a precise elevation for each sett.

## Change record

[Before](before/floors.json) and [after](final/floors.json) contain the actual Rapier floor vertices and indices. The [audit](audit.mjs) checks every index and horizontal coordinate and rejects any change to a staircase. The [ledger](final-colliders.json) lists before and after digests and each changed vertex as index, X, Z, original Y and revised Y. The other 44 of the 53 walkable and stair collider records were unchanged.

| Collider | Vertices changed | Largest vertical edit |
|---|---:|---:|
| recorded-passage | 581 | 0.248 m |
| walk-osm-way-162852652 | 104 | 0.241 m |
| walk-osm-way-162852667 | 608 | 0.251 m |
| walk-osm-way-215083939 | 197 | 0.075 m |
| walk-osm-way-167447111 | 350 | 0.416 m |
| gm-footways-0 | 3,247 | 0.020 m |
| gm-footways-1 | 1,156 | 0.020 m |
| gm-plaza-terrace | 4,370 | 0.095 m |
| runtime-passage-terrace-seam | 4 | 0.057 m |

## Independent half-metre ray grid

[Seam results](seams-final.json) compare adjacent 0.5 m grid points with different support owners. Subtract local terrain elevation from each downward walkable ray hit before differencing. This makes a natural slope less likely to register as a step. Exclude genuine stair owners and any pair missing a hit. The statistic measures the change over half a metre and cannot establish that a vertical face exists between the samples.

| Region | Pairs | Mean residual before → final | Pairs above 5 cm before → final |
|---|---:|---:|---:|
| Square | 442 | 43.8 → 13.4 mm | 129 → 2 |
| West approach | 81 | 92.7 → 41.8 mm | 40 → 21 |
| Passage stair foot | 24 | 140.0 → 59.3 mm | 22 → 10 |

The largest remaining residuals are 0.471, 0.203 and 0.264 m respectively. Eight square grid points had no walkable ray hit both before and after. The sampled route traversed the area in both directions. A ray can hit overlapping geometry, and these tests do not certify every point. No additional physical holes were detected on the grid. The upper folded paving, isolated lips and angular banks still need source-level work. Full physical alignment has not been established.

The intermediate [review](review-audit.json) reduced the square residual but extended a ramp plateau beyond the final tread and increased the mean foot residual to 178.3 mm. The final transition is shorter. An even earlier trial pulled a bank down by over one metre. It was rejected. The initial visual adaptation also failed the existing alignment gate. Sampling inside each owning triangle resolved the boundary ambiguity without loosening the gate.

## Visual adapter and rebake

The temporary adapter is restricted to the original two ground hashes and reviewed terrain. It adapts renderer-side geometry for concrete, setts and corresponding curb pieces. The published GLBs are untouched. The final check found 4 cobblestone samples over 2 cm versus 60 before, and 112 concrete samples versus 120 before. The worst remaining concrete deviation is 0.6073 m. The coverage gate passes with review still required. The lightmap loader excludes the modified ground. At the settled check it reported 62 active bindings, zero pending work and a single exclusion for ground. Active material counts are not counts of unique files.

Use [support20.json](support20.json) for coordination, and query the live support function for exact sub-metre exporter samples. The 1 m grid contains 43,621 heights plus 53 floor records. The intermediate physical-support-reference.json predates the final landing adjustment. Re-export both paving LODs and matching indirect maps, keeping genuine curb ownership and tread geometry. New master hashes bypass the temporary adapter. Inspect the grades again after any ground replacement.

## Rollback

[Load the original floors](http://127.0.0.1:5173/?production=1&support=legacy) in a fresh navigation to bypass both physical grading and the matched paving adaptation. Omit the query parameter to restore Step 20B. The [original infrastructure module](snapshot/infrastructure.ts), native floor arrays, manifest and working-tree inventory are retained. A rollback does not require restoring over another contributor's files.

