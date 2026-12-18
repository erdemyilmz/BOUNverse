# BOUNverse · Step 22C deployment readiness

18 December 2026 · [Deployment procedure](../../DEPLOYMENT.md) · [Browser gallery](index.html) · [Original build inventory](private-inventory.json) · [Candidate audit](site-root-final.audit.json)

**Pre-release record, superseded by the [verified live deployment](LIVE.md).** At the time of this audit, authorization was pending. The development tree and Git remote were retained. No remote writes, account setup, paid services or DNS changes took place.

## Hosting decision

The preferred site is https://bounverse.github.io/ using a separate public organization repository `bounverse/bounverse.github.io`. Public GET checks on 17 and 18 December returned HTTP 404 at the [profile](https://github.com/bounverse), [user endpoint](https://api.github.com/users/bounverse) and [organization endpoint](https://api.github.com/orgs/bounverse). The name looks unclaimed. A reservation or other naming restriction can still prevent registration. The [existing repository](https://github.com/erdemyilmz/BOUNverse) returned HTTP 200, public, default branch codex/initial-import and Pages disabled. Its fallback address would be https://erdemyilmz.github.io/BOUNverse/. Both URLs remain prospective.

| Platform | Published constraints | Conclusion |
|---|---|---|
| [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) | 1 GB site limit, 1 GB recommended source repository size, 100 GB/month soft bandwidth | Recommended for the standalone 63.82 MB candidate. The development build exceeds the site cap. A separate source repository avoids importing historical assets. |
| [Vercel](https://vercel.com/docs/limits) | Hobby CLI source upload limit 100 MB and up to 15,000 files | The static candidate fits the upload sizes. The full build exceeds that CLI budget. This comparison is not a Git integration limit or a hosted test. |
| [Cloudflare Pages](https://developers.cloudflare.com/pages/platform/limits/) | 25 MiB per file and 20,000 files on Free | The candidate fits. Ten full-build files exceed the individual cap. |
| [Cloudflare R2](https://developers.cloudflare.com/r2/buckets/cors/) | Separate object hosting and CORS configuration | Future option for approved heavy payloads. Local two-origin test passed. Nothing was provisioned. |

At roughly 63 MB per cold visit, 100 GB covers around 1,580 cold sessions before headroom, later exploration, browser variation or bot traffic. Monitor usage early. GitHub controls edge caching and compression. A versioned prefix protects freshness independently of cache lifetime.

## Build and rights audit

| Artifact | Files | Bytes | Largest |
|---|---:|---:|---|
| Regular Vite dist, private | 3,548 | 2,738,039,190 | 61,800,792 |
| [Organization site](site-root-final.audit.json) | 342 | 63,822,409 | 5,819,296 |
| [Project site](site-project-final.audit.json) | 342 | 63,822,499 | 5,819,296 |
| [CDN object set](site-root.objects.json) | 334 | 60,340,059 | 5,819,296 |

The simulated CDN project shell contained 3,482,354 bytes after separating assets. The largest private assets were compressed v20 BSC-050 LOD0 (61.80 MB), local compact SPZ (55.32 MB in two locations), multiview SPZ (54.89 MB in two locations) and BSC-050 LOD1 (50.77 MB). The public leaders are geometry-only BSC-021 (5.82 MB), terrain (5.11 MB), BSC-050 (5.08 MB) and BSC-018 (4.08 MB).

[Every original output](private-inventory.json) was inventoried by size and hash. Pattern screening marked 54 research or tool paths and three binary or text strings for review. The latter were an old HDR, a Blender source file and an atlas job source list. None is shipped. A string match does not establish credential exposure. No footage file matched the checked video suffixes. The regular output includes reconstructions, historical variants and comparison tools. Do not deploy it.

The release disables Vite public-directory copying. [Curated inputs](../../frontend/deploy/review.json) are individually pinned. Only the declared app outputs and approved content shape can pass the packaging checks. Static output was screened for common credential and machine-path patterns, inspected for external GLB references, and checked against the asset manifest. An upstream Rapier build path was replaced with an equal-length neutral prefix in the public WASM diagnostics. Embedded WASM is validated and scanned after decoding. The first credential scan produced a base64 false positive, preserved in the earlier build logs. These checks cannot certify an entire repository history or prove legal ownership.

| Component | Evidence and treatment |
|---|---|
| Campus data, steps, terrain and basic buildings | Project metadata identifies OSM and resampled GEDTM30. [OSM attribution and ODbL](https://www.openstreetmap.org/copyright) and [Ho & Hengl GEDTM30](https://doi.org/10.5069/G9BV7DT1) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) are credited. Public map data and inventory are linked. |
| Five landmark buildings | The ordinary architectural models embedded imagery. The [curator](../../frontend/deploy/curate.mjs) writes new GLB buffers from positions, normals where present and indices, with replacement solid materials. It discards old image data, UVs and metadata. The architecture is an estimated model informed by observations. Confirm rights to distribute the project geometry and measurements, including collaborator contributions. |
| Güney Meydan props | Project-generated meshes and [procedural textures](../../pipeline/guney/textures.py). No captured scene or video assets. |
| Vegetation, sky, surfaces and audio | [Poly Haven](https://polyhaven.com/license) and [ambientCG](https://docs.ambientcg.com/license/) CC0, [EZ-Tree](https://github.com/dgreenheck/ez-tree) MIT notice, and the [audio source ledger](../../frontend/public/environment/audio/SOURCES.md). The public [attribution file](../../frontend/pages-input/campus/ATTRIBUTION.txt) accompanies the assets. |
| Engine and libraries | Separate licence bundle for Three.js, Rapier, Spark and validation dependencies. No paid service, API key or user authentication. |
| Excluded | Production photography, raw video, SPZ, photographic registry and capture meshes, texture source archives, publication jobs, tests, development tools as separate files, QA screenshots, environment files and the unpublished rights-sensitive data tree. The public mode uses the architectural renderer. It does not include the 22A distant package or full Production materials. |

Approval remains necessary for actual release rights and scope. Keep the photo-derived builds private unless explicit redistribution clearance is documented. The local remote-tracking tree of the existing public default branch contains 27 SPZ paths. That is an independent historical review concern. A separate organization repository avoids copying that history. No historical asset was deleted or rewritten.

## Browser validation

Static HTTP servers served the built outputs with no Vite middleware. Fresh browser contexts, 1440 × 900, headless desktop. Time starts at navigation. Resource Timing transferSize uses decimal MB, including response overhead recorded up to the sample. The local server has no transport compression and sends immutable headers on versioned files. Real hosting, asset eviction, hardware and cache policy will differ. A repeat is a reload within the same context.

| Run | Cold seconds / MB | Repeat seconds / MB | Peak sampled JS heap MB |
|---|---:|---:|---:|
| [Full 22B private, Chromium](full/report.json) | 26.89 / 224.30 | 14.13 / 171.51 | 598 |
| [Root, Chromium 160](root/report.json) | 12.73 / 62.54 | 6.00 / 11.53 | 464 |
| [Project path, Chromium 160, 20 Mbps down, 5 Mbps up, 80 ms latency](release-final/report.json) | 27.18 / 62.54 | 5.21 / 7.10 | 270 |
| [Project path, Edge 159](edge/report.json) | 11.52 / 62.54 | Not sampled | 202 |
| [Project path, Firefox 162](firefox/report.json) | 12.83 / 62.54 | 11.55 / 0 reported | Unavailable |
| [Project path and separate asset origin](cdn/report.json) | 12.37 / 62.54 | Not sampled | 200 |

Firefox's zero is the Resource Timing reading at repeat readiness. It does not imply all future visits are free. Public startup streamed about 0.73 MB more through the first walking sample in the throttled reload. Memory values exclude most native, GPU and browser overhead and are not minimum RAM guarantees. Earlier sustained full Ultra QA reached 1,166 MB JS heap. Public mode suggests Low at ≤4 GB reported memory, ≤4 logical cores or texture limits under 8192, High only at ≥8 GB, ≥12 cores and 16384 texture support, otherwise Balanced. Users can override it. Desktop mouse and keyboard are recommended. Safari and physical mobile devices were not tested.

All three tested browser families or products completed start, forward and reverse keyboard motion, evening, Low graphics and return to day. Edge shares Chromium's engine. Short root walking samples had p50/p95/p99/worst of 8.2/11.0/11.2/13.9 ms and the throttled case 5.7/11.1/11.2/13.9 ms. The private run had a 336.1 ms spike. The sample spans the two 2.3 s key holds and screenshot overhead. This is smoke coverage, not a sustained campus benchmark. In the throttled preview, evening took 5.34 s, Low 5.29 s and restored day 2.98 s. The startup screen does not eliminate shader waits. The [503 test](recovery/report.json) revealed the synthetic demo, then recovered the mapped campus on reload. [Simulated WebGL loss at startup](device-final/report.json) reached guidance without entering gameplay.

[84 unit tests](unit.log), [production build](full-build.log), [clean isolated install](ci-online.log), [six isolated tests](ci-tests.log), [clean root build](ci-root.log) and the subdirectory build passed. The root digest matched across isolated and regular workspaces. The workflow YAML parsed locally. The hosted Actions runner, actual CDN, public Pages DNS and live deployment remain untested. The offline npm cache lacked EZ-Tree. The clean lockfile install succeeded using the registry. The ordinary Vite build still reports a large bundle warning.

The final CSS change improves contrast when WebGL is unavailable. Chromium repeated the unsupported-device and throttled project tests after that change. The other browser, root and CDN timings are from the preceding build. An [earlier throttled run](throttle/report.json) took 27.69 s cold and 8.51 s warm, transferring 13.42 MB on reload. Cache residency and shader preparation vary between sessions.

## Release gate

Use [the deployment guide](../../DEPLOYMENT.md) and only the [clean source export](organization-review/), checked against its [416-file ledger](organization-review-sha256.json). Its SHA list covers inputs, while the build audit digest covers generated files. The manual deployment job requires the default branch, a matching digest and an enabled repository variable. Do not enable the variable before approval. For large downloads, move reviewed content to object storage after verifying CORS, MIME, cache headers and rollback.

