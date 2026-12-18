# Step 22D · Public Production audit

## Live verification · 18 December 2026

[Public release](https://bounverse.github.io/) · [Commit 2388a83](https://github.com/bounverse/bounverse.github.io/commit/2388a83a99da6cbf3d76821b45b1c849b31f0830) · [Deployment](https://github.com/bounverse/bounverse.github.io/actions/runs/50277875023) · [Screenshot gallery](index.html) · [Per-view diagnostics](liveFinal-metrics.json) · [HTTP integrity](live-integrity.json)

Visual parity was observed in seven settled Chromium comparisons. No failed requests, compression fallback or procedural substitution was observed in the final route. Both sides rendered the same 14 building states at every campus capture. In the east-facing elevated strait view eight buildings west of the camera had unloaded on the public client while the local build still held them. Both loaded the identical geographic pack with 94,752 structures, 54,811 crowns and eight landmarks. The public overlay differs and wind and waves were not synchronized. The comparison establishes visual agreement at these views, not identical rendering times or universal coverage.

| Original screenshots displayed side by side | Mean absolute channel difference out of 255 |
|---|---:|
| [anderson](liveFinal-anderson.png) | 6.26 |
| [garden](liveFinal-garden.png) | 6.36 |
| [hamlin](liveFinal-hamlin.png) | 6.06 |
| [washburn](liveFinal-washburn.png) | 1.11 |
| [passage](liveFinal-passage.png) | 2.91 |
| [strait](liveFinal-strait.png) | 3.03 |
| [bake](liveFinal-bake.png) | 2.91 |

The public root launched daylight on recommended High. Its transition took 60.7 seconds on this connection. Both captures used Balanced, 62° FOV and 1280 × 800. The optional baked pass applied 68 material bindings on both sides. The public script was index-mkk0FGUt.js. Content version 2f6b852292ebb30b2700. SHA-256 release digest 4c88934257921edab3113fa31d561720606d4becba50fd97fe95060317c06ec2. The release variable was closed and read back as false.

The first online release, 5828c6e, returned 801 matching HTTP 200 responses. An initial 30-second camera settle budget was insufficient when entering the passage and turning to the strait. Captures in live/ and liveextra/ record this earlier run. One low-priority chain-link texture timed out during concurrent bulk downloading. The follow-up release raised the public timeout for that material and shared trees to 180 seconds, preserving local defaults. The controlled [40-second delayed request](congestion.json) succeeded. The only new bytes were the HTML and JS. Eight shell and inventory responses were checked again, and the 793 identical immutable content URLs and digests were reconciled with the first full download. The final liveFinal/ and localFinal/ sessions used settled.mjs with the same route, checked streaming completion and used the court-ready state. No visual fidelity was traded for hosting capacity. Long waits for first entry and model upgrades remain the main public experience limitation.

## Cause

[Original Pages commit](https://github.com/bounverse/bounverse.github.io/commit/a4c296c2b67886b9924d96c98e3d497efd871df1) explicitly selected Architectural, disabled ProductionWorld and exposed a simplified evening mode. Its 333-input release stripped textures from five base buildings and omitted the entire Production dependency set. The prior live screenshots and network traces in before/ show the resulting flat façades, uniform paving and different trees. The old app requested no Production manifest. Changing the browser cache could not supply it.

The lockfile is byte-identical, including Three.js, Rapier and Spark. The Pages bundle omits inactive photographic tools and removes a build-machine prefix from Rapier panic diagnostics. The public start screen still recommends a graphics preset according to device resources. For visual comparison we explicitly select Balanced after startup. The initial mode remains Production daylight with optional reference, evening, baked and architectural choices. A synthetic demonstration remains a data-failure path.

## Inventory

[Complete local inventory](inventory.json) lists 3,548 built files by path, SHA-256, request evidence and public treatment. [Release delta](delta.json) lists each of the 793 reviewed inputs against the old site. 460 were missing, 11 changed including five architectural models, their five original collider files and attribution, and 322 are unchanged. After lossless expansion 791 inputs match local bytes exactly. The other two are campus.json with reconstruction and source metadata filtered, and public attribution. The six extra requests from local are three reconstruction registries, a colour atlas, a reconstruction mesh and its GIS collision file. They remain private. The other 2,741 files outside the published set were never requested in these local tests. They include old generations, tools, alternate exports and reconstruction datasets. No conclusion about their licensing follows from their absence.

All 14 building entries and both LODs come from the local Step 22A manifest, including Hamlin v22, Washburn and Anderson v20. This includes v21 garden, banks, climbers, planters and placements, shared wind and KTX2 resources, original materials, decals, lawn, terrain support and stairs. Production uses v18 supported paving just like local. The v22 paving candidate is not active. The original 124-entry indirect bake index is retained. Geometry checks continue to exclude the height-adjusted ground. The support validator reports valid coverage with alignmentComplete false. This release does not certify every landing.

[Collision audit](collision-audit.json) compares the excluded reconstruction's two additional colliders with the shipped Hamlin and Washburn architectural colliders. The architectural volumes extend above and below the two reconstruction volumes. Maximum bidirectional nearest footprint vertex differences are 0.273 and 0.321 mm. Both original architectural collider files match local hashes.

## Distribution

The payload is 988,823,738 bytes including the build marker. The local 1,000,000,000-byte guard leaves 11,176,262 bytes. Additional large publications should use the existing VITE_ASSET_BASE and versioned content prefix with CORS and immutable cache policy on object storage such as R2. Keep the HTML and versioned JS on Pages. No external storage service was activated. The owners confirmed public rights for processed video-derived façade materials. The credit file also covers the adapted Jwslubbock CC BY-SA 3.0 masonry and the map, elevation, vegetation, sound and decoder sources. Raw footage, reconstruction exports and reference images stay out.

The static release is generated from an explicit review list. In the development frontend run node deploy/curate.mjs, node deploy/production.mjs, review hashes and permissions, then npm run build:pages. Never publish private-dist or frontend/public wholesale. Only copy reviewed changes to the separate site repository. The two curation commands are local review steps. CI consumes exact pinned files. Future geometry, texture or licence changes need a new review.

## Verification method

The Chromium harness in settled.mjs uses a debugger breakpoint on the existing comparison hold to place the player and set its camera without replacing application code or responses. It reads back the resulting position, pitch, yaw, quality and FOV. The Bosphorus camera is an elevated inspection point. Ground views use the application's walking height. Browser screenshots are unedited. compare.mjs displays the original pairs and measures mean absolute 8-bit channel differences across full frames including overlays. Water, wind, the minimap and streaming are live. No image registration, crop, exposure change or postprocessing was applied.

The first candidate found missing grass landcover, sky context and material dependencies. A hosted software-renderer test then timed out while preparing a covered scene. The public app now keeps physics, streaming and uploads running during preparation, draws the target scene and waits for the GPU before releasing the cover. The low-core CI test checks actual forward and reverse movement and day/evening transitions. The separate local static test on the first deployment changed High to Low and returned to daylight. It took 17.7 seconds and about 218 MB through first readiness on loopback. These are not Internet speed estimates. All 84 unit tests passed.

