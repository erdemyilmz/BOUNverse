# Photographic reconstruction zone contract v1

Renderer-owned registry: `frontend/public/reconstruction-zones.json`. Runtime contract: `frontend/src/photographic-contract.ts`. No changes to campus.json are required. Load the registry at startup and deliberately reload after publishing a candidate. Registry-only changes are excluded from the geographical poll signature, so they cannot reset the player during exploration.

## Handoff to Claude

Export an immutable SPZ and a separate metadata proposal. Preserve original reconstructions. An Atlas job completing does not validate geographic alignment. Initially register new candidates as experimental comparison-only; promote them after matched visual and continuous traversal verification. The original capture has a documented scale mismatch and remains comparison-only.

Registry: `{version:1, origin:{lat,lon,elevation}, zones:[...]}`. Origin must match campus exactly, within 1e-7. Coordinates: local metres, right-handed Y-up Three.js axes, XYZ Euler radians. Asset URLs default to `/campus/`. Optional `assetRoot:'rendering'` resolves relative to `/reconstruction-assets/`, reserved for immutable frontend-owned copies. No network URLs or parent traversal. The published draft32 and refined144 C1 clean variant are copied unchanged under hash-named rendering assets. Both remain experimental because coverage/alignment/visual validation failed.

Zone fields: `id`, `label`, `priority` (higher wins), `architecturalAssetIds`, `preferredCandidateId`, `candidates`. Prefer disjoint bounds. Overlapping zones are conservatively arbitrated; only one candidate per zone is rendered. The renderer owns visual assets only and never receives the physics world.

Candidate fields:

- `id`, `label`, `splatUrl`, `validated`, `comparisonEnabled`.
- `anchor:{position,rotation,scale}` places the reconstruction in campus space. `rawToAsset:{position,rotation,scale}` places decoded SPZ coordinates into that anchor. Neither transform changes physics. Positive uniform scale is required for the Gaussian filtering metric.
- `region`: existing reconstruction-region v1 metadata. Supply `referenceTransform`, bounds, include/exclude box or ellipsoid clipping volumes, a recorded camera/view path, horizontal/vertical validity radii, transition seconds, prefetch/release distances, axis/needle outlier thresholds, ground density-mask settings and clean mesh prefixes. Positions use the reference coordinate system. Source cleanup and replacement coverage are intersected, never unioned.
- `replacementVolumes`: explicit include/exclude boxes/ellipsoids defining *complete* photographic coverage, used to suppress local architectural surfaces. Partial captures must not suppress an entire building. Ground suppression additionally requires density and height agreement and an explicit ground validation flag.
- `alignment:{blendValidated,notes,controlPoints:[{id,raw:[x,y,z],world:[x,y,z]}]}`. Provide at least three well-separated non-collinear independently verified points, including vertical evidence. Include residuals, provenance and review outcome in notes or a companion report. Runtime validation requires points and include coverage for `validated:true`; that flag represents human review, not automatically proven accuracy. `blendValidated` separately permits aligned complementary fades. Otherwise switching is exclusive. Never set these flags for known scale/alignment mismatches.
- `groundCoverageValidated`: only true after comparing captured ground with real collision support and walking routes in both directions. False preserves procedural ground visuals. Gaussian imagery never creates physical support.
- Optional `replaceProceduralVisuals:true` additionally clips overlapping props, fences and instanced vegetation inside complete replacement volumes. This requires `validated:true`; leave it absent for partial captures whose prop/vegetation coverage is insufficient. Instanced and billboard positions participate in the same world-space clipping.
- Optional `legacyAssetId`, `meshUrl`, `colliderUrl` refer to an existing comparison mesh. These fields do not load or create colliders.

Use the checked-in registry as a complete example. Start with `validated:false`, `comparisonEnabled:true`, `alignment.blendValidated:false`, `groundCoverageValidated:false`. Architectural is default. Photorealistic chooses only validated candidates and retains clean architecture elsewhere. Comparison allows experimental captures inside their viewing regions. No unvalidated hybrid blending is exposed.

## Developer tools

Open `/?dev=1`, Settings → Developer inspection → Reconstruction zones. Choose the representation and candidate; preload then switch A/B at a held camera. Named cameras persist in browser local storage. Restore holds the camera; ordinary movement releases it. Existing collision, wireframe and fly controls remain.

Bounds are green for validated or orange for experimental regions, with a blue viewing path. Alignment targets are green, transformed capture points pink, connected by residual lines. Zero points means no published alignment evidence, not zero alignment error.

Diagnostics expose mean/p50/p95/p99 frame times, texture and geometry object counts, optional Chromium JS heap and resident compressed SPZ bytes. These are not actual VRAM measurements. All zones share one Spark renderer. Assets prefetch near valid paths or on explicit request and unload beyond release distance. Architecture stays visible during loading/failure. Original full-detail SPZ data is preserved.

## Promotion checks

1. Archive immutable assets and metadata. Verify origin, both transform stages, control points and measured residuals.
2. Inspect spawn, quad, aerial/peripheral views for sky shells, floaters and oversized fragments. Tune runtime clipping/filtering without removing legitimate facade detail.
3. Match camera pose, FOV, preset and resolution for architectural/candidate comparisons. Review complete replacement coverage and boundaries.
4. Traverse verified paths, terraces and stairs in both directions with normal WASD. Visual switches must preserve collider identities/counts, support and controls.
5. Verify photographic ground depth before enabling ground suppression. Physical ground must always remain.
6. Measure QHD FPS/frame times, loading and resources; name actual browser/GPU. Test failed fetch, unloading and repeated switching.

The small terrace seam repair is a separate frontend-owned runtime collider, sampled from surrounding physical surfaces and guarded by the verified path identity and consistent elevations. It never edits source terrain or opens access outside the existing path junction.

Vite ignores pipeline-owned `public/campus/**`, immutable `public/reconstruction-assets/**` and `public/reconstruction-zones.json` for hot reload. Publishing a SPZ must not crash the watcher or reload gameplay. Campus data refresh remains owned by existing runtime polling; renderer registry activation is a deliberate reload.

## Final photographic hybrid preview (iteration 10)

The final author package is C2 in Güney Meydan plus the cleaned original reconstruction in the passage and court. Neither final hybrid contains C1. Registered candidates are `atlas-final-hybrid_conformed` and `atlas-final-hybrid`. Hash-named, byte-identical frontend-owned copies and a hash-named copy of the published candidate manifest pin this export independently of ongoing publishing. Runtime SHA-256 verification rejects an incorrect payload and retains architecture. Both candidates remain `validated:false`, `blendValidated:false`, `groundCoverageValidated:false`.

Optional zone `previewCandidateId` identifies a deliberately enabled experiment. Optional candidate `experimentalPreview` contains `enabled:true`, `terrainConformed`, `sha256`, `manifestUrl`, `publishedTerrainSha256`, the original eye-height `photographicPath`, `observedHeadings`, `sourceGroundCameraHeight`, and optional `hideAssetIds`. URLs obey the same relative-path restrictions. `hideAssetIds` is an explicit list of architectural visuals covered by the experiment, independent of colliders. It is restored after each rendering pass and does not affect any other representation. Do not automatically expand that list to every building intersecting an approximate ROI.

Architectural remains the normal default. Production Photorealistic still selects only validated coverage. The separate **experimental Preview** is available on the welcome screen and top bar, with P as an immediate A/B shortcut. `/?preview=1` labels the primary entry action “Start photographic walk”. The visit action explicitly places the player on existing physical support near the recorded path; toggling representation alone never moves the player. Ordinary Settings selects auto / conformed / true photographic geometry without developer menus.

Auto selects conformed when the installed terrain SHA matches its published physics reference, otherwise raw; a read-only walkable-height probe independently rejects preview if the photographic ground differs by 1.75 m or support is absent. This is a conservative preview guard, not geographical certification. Author ground corrections are bilinearly sampled using the published grid convention to derive the conformed viewing path. Physics always comes from the existing terrain, ramps, infrastructure and building colliders.

Preview uses an isolated, premultiplied photographic RGBA pass over a procedural background, avoiding captured-ground/procedural-ground depth competition. Known covered architectural models are omitted from the background during that pass. Procedural vegetation and props are masked locally; an entire tree instance is suppressed by its centre, preserving its silhouette. No overlapping architecture/photography hybrid is enabled. Low-alpha photographic pixels retain the background; the explicit covered building list cannot recover missing facade detail. Incomplete rear/oblique photographic views remain experimental and may require architectural comparison. Do not claim this compositor fills missing reconstruction information.

The valid camera corridor has a 3 m core and fades to architecture by 8 m. Spatial include boxes reject sky and remote fragments; reversible size/needle filters preserve planar facade surfels. Boundary transition includes a separate full architectural pass so omitted buildings return continuously. Source RGB is composited in linear space and tone mapped once. One shared Spark renderer is retained. The preview adds two scene passes at full coverage and three during fades; measure its cost separately from recording overhead.

Before publishing another export, supply matching candidate hashes, transform, viewing regions, bounds, ground field and physics references as one coherent package. `candidate.json` v2 pins terrain `f04abf…` and the regenerated conformed SPZ `bad4f4…`; the earlier `6c64fd…` conformed export targets the old terrain and must not be substituted. Raw geometry `12d486…` is unchanged and can now be compared with the corrected physics. Frontend promotion still requires independent coverage review, continuous walking and control-point review. Plan-only controls must not be assigned invented vertical measurements.

## Step 13B: local Brush and directional coverage

`brush-local-compact` pins the 55,317,002-byte local export, SHA-256 `2bd3e37f13a3f0d78f41d1b3804cc889881b020071cd56963b1ad4e22691bf5d`. It is SPZ v2, 2,475,014 Gaussians, SH1, metric Y-up W coordinates. The anchor is `[168,-13,75]`, with identity `rawToAsset`; applying the translation again would be wrong. The published manifest is copied unchanged alongside the immutable frontend-owned SPZ. The 116 MB offline asset is not loaded.

`experimentalPreview.preferred:true` makes a candidate the deliberate preview recommendation, independently of production validation. Brush is preferred. The top-bar visual selector exposes Architectural / Photorealistic Preview / Reconstruction Comparison; comparison has a direct Brush / Atlas variant selector. Architectural remains the initial normal-gameplay mode. Preview and comparison are visibly experimental. Existing older Atlas entries remain available in developer inspection.

Optional `region.validViews.direction` supplies reference-space `{position:[x,y,z],yaw:radians}` headings and `enterDegrees`, `exitDegrees`, `settleSeconds`. The camera's forward vector is transformed into the region's reference frame before comparing with the nearest observed heading. Brush enters below 65°, exits above 85°, after 0.5 s sustained eligibility change. The interval provides hysteresis; confidence is a heuristic angular score, not a photographic validation result. Camera rotation is never constrained. Comparison bypasses angular selection so unsupported views remain inspectable.

**This supersedes the earlier experimental dissolve policy:** when `alignment.blendValidated` is false, preview changes representations exclusively. Positional hysteresis enters at spatial confidence ≥0.75 and leaves at ≤0.25, both within the existing 3–8 m corridor. There is no simultaneous Brush/Atlas rendering or unreviewed model/photo dissolve. Abrupt changes in appearance are a documented limitation. The compositor retains fade support for future compatible, reviewed representations. Do not enable blending to conceal missing coverage.

The reverse Atlas comparison is less damaged than Brush in the inspected passage view, but still blurred and misregistered in places. No reverse coverage has been promoted or automatically substituted. Clean architecture is the automatic unsupported-direction fallback; fixed comparison is the stable inspection option. Additional reverse video coverage is the appropriate source improvement.

Brush uses gentler runtime outlier limits (axis fade 2.5–4 m, needle ratio 80–120 above 2 m) instead of indiscriminately applying the Atlas cleaner. Original data is never edited. Sparse diagnostics compare upward-facing, near-path photographic surfels against existing physical support and report residual percentiles with `certified:false`. They do not create terrain or authorize coverage. Physical support always remains active.

Load diagnostics separate fetch/hash time, decoding time and total readiness. `decodedPackedBytes` measures decoded source arrays, not VRAM. Inactive candidates dispose after 60 s or explicitly through `releaseUnusedPhotography`; distant candidates retain the existing release-distance rule. One shared Spark renderer is used. Preloading is nonblocking. Invalid hashes preserve architecture.

Optional `rendering:{lod:'off'|'quality',targetSplats:250000..4000000}` enables Spark's runtime quality hierarchy and a shared active-candidate budget. Default is full detail, with no Gaussian reduction. A monolithic gzip SPZ must be fetched/decoded before that hierarchy exists: clipping is not network streaming. True spatial paging requires a separately published supported hierarchical asset, with its own hash and metadata. Do not claim chunk streaming for the current compact file.

During an active real-campus walking session, a newly published campus bundle is queued until reload rather than resetting the player mid-route. Initial synthetic-to-real connection remains automatic. Vite's explicit read-only asset middleware serves newly published files even though watcher events are ignored; missing assets return a real 404 instead of the SPA's HTML shell.

The browser-only 1.5 M quality-LOD trial did not reach readiness within 120 s on this export (the app remained in architectural fallback, without a renderer error). This option is experimental and is not enabled by any published candidate. Do not promise immediate runtime hierarchy construction. Prefer the measured full-detail compact asset; a practical paging/LOD handoff should supply precomputed hierarchy data separately.

Heading comparison uses a full 3D forward-vector cone, including unrestricted camera pitch. Optional observed `pitch` defaults to horizontal when the publisher supplies yaw only; this is a conservative heuristic, not measured vertical coverage. Normal comparison/variant controls populate from registered experimental entries, so the next candidate requires metadata rather than hard-coded UI changes.

Preview CPU filter diagnostics sample about 10,000 decoded Gaussians and explicitly expose `filterStatsEstimated` and `filterStatsSamples`. This removes a full multi-million-item synchronous diagnostic scan during loading. Actual GPU clipping/filtering still evaluates every Gaussian; no source detail is decimated. Reviewed ground-mask construction retains the full scan when required.
