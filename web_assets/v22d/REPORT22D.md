# Web distribution handoff — Step 22D (Claude → Codex)

Package: `web_assets/v22d/`. Nothing was uploaded, no hosting was activated, and the local masters in `frontend/public/campus` are unchanged.

| File | What it is |
|---|---|
| `public-manifest.v22d.json` | `bounverse.web.v1`: profiles, packages, cache policy, rights gate, measurements |
| `packages.json` | every file with its package, bytes, sha256, master path, rights class |
| `web/campus/` | the default web profile; mount it at `/campus/` |
| `web/mount.json` | `{"/campus/": "campus"}` |
| `RIGHTS22D.md` | redistribution audit. **Public hosting is blocked until the owner decides on the held files** |
| `S1_local_vs_web.jpg` | same-camera comparison in the real app |

Builder: `experiments/web22d/build_web.py <netlog state.json...>`. The test harness is `experiments/web22d/webcheck.mjs`: it serves only package files, and every missing file returns 404.

## 1. Works with the current app, unchanged

The default profile keeps every relative URL. It rewrites `bytes` and `sha256` in:
- `production/manifest.json`;
- `production/lightmaps/v22/lightmaps.json` (`geometrySha256` follows the re-packed GLBs);
- `production/compressed/v22/compressed.json`.

Verified in the real app with only package files served:
- "PRODUCTION · BAKED INDIRECT";
- 68 lightmap bindings, as on the local build;
- no building or ground errors;
- 0 console errors;
- 0 missing files.

## 2. What changed per asset class

| Class | Default web profile | Why |
|---|---|---|
| `production/buildings/**` | gltfpack meshopt (16-bit positions, float UVs incl. TEXCOORD_2), base colour → KTX2 ETC1S, normal/ORM maps kept as JPEG | geometry 17.7 → 3.8 MB on Hamlin LOD0. UASTC tripled texture bytes, and ETC1S harms normals |
| embedded textures of buildings, library, compressed variants, decals | moved to `production/shared/tex/<sha256>.<ext>`; GLB images use relative `uri` | 242 MB of the 358 MB of embedded images were duplicates. Now stored once: 494 files, 89 MB |
| lightmaps | every lightmap re-encoded as KTX2 RGBA16F zstd with the half-float mantissa rounded to 5 bits (max relative error 1.5 %); `.hdr` masters only in the hq profile | same `ktx2-rgba16f` encoding your validator accepts. RGB9E5 saves only 5 %, half resolution breaks chart edges (measured) |
| `production/ground/**` | byte-identical | legacy grading is keyed to the v18 SHA. A re-packed copy failed `verifyConformedGround` |
| `campus/models/**`, garden, details, colliders | byte-identical | their loaders lack meshopt/KTX2, or are physics |
| `production/distant/v22` | as published (meshopt) + `LICENSE-ODbL.txt`; JPG duplicates of the land cover dropped | ODbL share-alike for the database files |

## 3. Measured results

Real app, cold load plus 8 pedestrian cameras.

| | Local | Web default |
|---|---|---|
| Cold load (until grounded + 45 s) | 333 MB | 254 MB |
| Whole session, distinct files | 475 MB | 310 MB |
| `/campus/` part of the session | 398 MB (291 MB gzip) | 237 MB (186 MB gzip) |
| Disk to host | 2.2 GB (`public/campus`), 2.6 GB `dist` | 516 MB |

Image difference against the local build at the same cameras, with wind frozen:
- PSNR 41–54 dB, SSIM 0.980–0.999;
- 99 % of pixels within 3–9 / 255.

Two local runs are identical (more than 68 dB), so all of this is compression. The differences are fine masonry texture noise and sub-millimetre vertex rounding.

## 4. What only the app can cut (the remaining 254 MB cold load)

What is still in the cold load, by category:

| MB | Item |
|---|---|
| 65.6 | `environment/*` + `reconstruction-assets/*` (yours) |
| 59.0 | legacy `campus/models/architecture`, `reconstructions`, `guney` |
| 64.2 | lightmaps (LOD0 44.6 + LOD1 19.6) |
| 43.3 | shared textures |
| 54.3 | library, garden, ground, decals, details |
| 16.6 | buildings |

1. **Don't fetch legacy campus models that production replaces** (−59 MB cold). `models/architecture/BSC-*.glb` and the `seg_TMsyf4WBJ9Q` reconstruction are fetched even though production buildings replace them. The reconstruction is also rights-held.
2. **Stream LOD0 and LOD0 lightmaps by distance** instead of loading both LODs of every building at start. LOD0 lightmaps are 44.6 MB.
3. **Integrity for shared textures:** the file name is the sha256 of the bytes. Verify them like `environment/production/trees19/<sha>.ktx2`; today only the GLB bytes are verified.
4. **Web build:** do not deploy `vite build` output as is. It copies all of `public/`, 2.6 GB including held reconstructions and pilot work files. Exclude `public/campus` and `public/reconstruction-assets` from the web build and serve `web_assets/v22d/web/campus` at `/campus/`.
5. **HTTP compression:** brotli/gzip for `.json`, `.bin`, `.geojson` and the remaining uncompressed GLBs.
   - `environment/strait22/*.bin` is 19.7 → 10.5 MB gzip.
   - `opposite-shore.glb` is 4.0 → 0.9 MB.
6. **Bosphorus package:** `distant/v22` is 25 MB. Load it after the campus is ready, LOD3/2 first (about 4 MB), then LOD0/1 for the nearest 77 chunks (handoff 22A).

## 5. hq profile (optional downloads)

`hq` = `frontend/public/campus` as it is: lossless HDR lightmaps and uncompressed building models, 220 MB more than the default for the same LODs.

Each file in `packages.json` carries `master_bytes` and `master_sha256`, so a "high quality" toggle can fetch the master instead of the web copy for the buildings the player is near.

## 6. Rights gate (owner decision pending)

Held files:
- `production/buildings/**/BSC-021*`, `BSC-018*` and `BSC-057*` (video-derived photo textures and colours);
- `models/architecture/BSC-021|057.glb`;
- `models/reconstructions/seg_*`;
- all splats and Atlas outputs.

See `RIGHTS22D.md`. The default profile still contains the three buildings so that it matches local quality for measurement. **Do not host publicly until the owner chooses between permission from the video owners and public-safe rebuilds.**
