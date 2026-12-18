# Support review • Step 21B

## Candidate paving

[Two-LOD live export](support21.json) · [Probe](probe.mjs) · [Manifest](manifest21.json) · [20B support](../iteration_20b/support20.json) · [Landing scans](scan.json)

The renderer keeps the adapted ground on the two reviewed master hashes. The 21A candidate descriptors carry URLs alone. The diagnostic used the on-disk SHA-256 and byte length to check the served copies, without activating the files in gameplay. The first URL-only attempt is retained in grade21.json. Neither the old adapter nor closePassageEdge moved any diagnostic vertices. In the runtime the former is hash restricted, and the latter runs **after** verification.

We reproduced the runtime upward-face check on unmodified masters, including repeated indexed corners. Each probe samples 0.1% toward its own triangle centroid. Curbs, detail, vertical faces and unrelated geometry are excluded. The comparison is against live support plus 15 mm. The probe also queried exact vertex support, priority owner at the inset point and the highest walkable Rapier ray hit. The publisher's test on vertices inside support regions covers a different sample set.

| LOD | Probes | p99 mm | Max mm | Over 20 mm | Setts / concrete | Also over 20 mm against ray |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 95,490 | 1.08 | 607.28 | 647 | 430 / 217 | 522 |
| 1 | 30,393 | 20.05 | 526.90 | 394 | 242 / 152 | 316 |

Both exceed the 0.5% coverage limit. The second also exceeds the p99 limit. No alignment or bake approval. Each rows array in support21.json contains, in order, mesh, vertex X/Y/Z, inset X/Z, support Y, signed vertex minus support minus lift, owner or null, exact-vertex support Y, Rapier Y. Only failing samples are listed. 49 and 41 of these would pass on the exact vertex alone.

* At (186.8651, 62.9307) LOD0 concrete is -13.598 m. No priority floor owns that inset point. Terrain is -14.2203 m and physical support is -13.6130 m. Moving the paving down by the full error would put it below the collider.
* At (247.4459, 72.6936) LOD1 changes owner at a boundary. The exact vertex and ray are near -21.971 m, the inset support is -21.444 m on walk-osm-way-744178319. Keep the two sides separate during simplification.
* Reconcile the exact inset ownership with collision extents before changing the grade. Split shared corners at transitions. Check both triangle interiors and walkable ray heights. Republish the master lengths and hashes with both exact lightmap bindings after regeneration. Preserve real walls and tread edges.

## Landing investigation

The 20B coarse survey flagged changes of owner with a slope-corrected difference over 5 cm. We sampled the flagged half-metre segments at 2 cm intervals in Chromium with the unchanged physical world. Each point in scan.json gives X, Z, owner, support height and physical ray height. These targeted maxima measure adjacent hits and cannot establish the frequency of gameplay stumbles.

* West approach near (185.65, 64) drops 26.6 cm leaving walk-osm-way-167447111 for terrain.
* Near (197.99, 79) the recorded passage edge drops 43.8 cm toward the bank.
* Near (163.69, 67.5) physical support jumps 46.9 cm while the priority function returns terrain on both sides. A blanket smoothing pass would miss this overlap.

## Anderson

The two external flights retain their original ramps. The new seating edges sit on the existing eight tiers. The new bank skins, cheek walls, handrail and plantings are visual. There is no new independent walking surface or surveyed collision profile. The two legacy primitives were identified by runtime mesh names turf_3 and stone_steps_4 (material names turf and stone_steps). The export shows these hidden after the replacement loaded and all three other hardscape meshes visible. No horizontal changes to stair spacing or court position were inferred from the photos. Low walls and rails can still be crossed where the physical world lacks a barrier.
